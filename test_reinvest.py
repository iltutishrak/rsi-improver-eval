"""Checks for run isolation, accounting and the paired warehouse experiment."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import reinvest as r

cs = r.cs
P = cs.Program


def records():
    for name in ("initial", "replication"):
        with Path(__file__).with_name(f"reinvest-{name}.jsonl").open() as lines:
            yield from map(json.loads, lines)


class ReinvestTest(unittest.TestCase):
    def setUp(self):
        self.tasks = tuple(cs.batches("probe", "select", 4))

    def test_equal_output_across_distinct_programs_and_no_cross_task_reuse(self):
        p, q = P("x"), P("x 0 +")
        self.assertNotEqual(p, q)
        with patch.object(r.env, "score", wraps=r.env.score) as score:
            costs, work = r.score_round([p, q, p], self.tasks)
            self.assertEqual(score.call_count, 12)  # 3 score calls per task
            self.assertEqual(sum(len(call.args[0]) for call in score.call_args_list), work)
        self.assertEqual(work, 96)
        original = cs.rollout(p, self.tasks, cs.Meter(96), training=True, distinct=True)
        self.assertEqual(costs, [r.env.total(original).loss()] * 3)

    def test_order_is_part_of_key_and_ties_keep_parent(self):
        # Same two mappings, reversed. A tie goes to the first.
        pair, other = P("i"), P("1 i -")
        a, b = cs.propose(pair, 0)
        self.assertEqual((b, a), cs.propose(other, 0))
        self.assertEqual(r.score_round([pair, other], self.tasks)[1], 192)
        with patch.object(cs, "write", return_value=P("x 0 +")):
            keep, t = r.step(P("x"), self.tasks, "tie", "reset")
        self.assertEqual(keep, P("x"))
        self.assertEqual((t["chosen"], t["used"]), (0, 192))

    def test_reject_unlocked_scorer_and_budget_overrun(self):
        with self.assertRaises(ValueError):
            r.score_round([P(), P(evaluate="reviews")], self.tasks)
        with self.assertRaises(ValueError):
            r.score_round([P(str(x)) for x in range(4)], self.tasks)
        with self.assertRaises(ValueError):
            r.score_round([P()], self.tasks[:-1])
        with self.assertRaises(ValueError):
            r.step(P(), self.tasks, "bad", "new")

    def test_cap_is_real_and_bonus_is_precommitted(self):
        for arm in r.ARMS:
            with patch.object(cs, "write", side_effect=[P("1"), P("2")]) as writer:
                _, event = r.step(P("0"), self.tasks, "no-spare", arm)
                self.assertEqual((writer.call_count, event["used"]), (2, 288))
            with patch.object(cs, "write", return_value=P("1")) as writer:
                _, event = r.step(P("1"), self.tasks, "spare", arm)
                self.assertEqual(event["used"], 192 if arm in ("self", "reset") else 96)
                if arm in ("self", "reset"):
                    self.assertEqual(writer.call_args.args[1], P("1") if arm == "self" else P())

    def test_selection_is_blind_and_fixed_search_replays(self):
        with patch.object(cs, "batches", wraps=cs.batches) as batches:
            programs, trace = r.freeze(12361)
            self.assertEqual({a.args[1] for a in batches.call_args_list}, {"select"})
        fixed, history = cs.train(12361, carry=False, lock=True, distinct=True)
        self.assertEqual(programs["fixed"], fixed)
        self.assertEqual([a["scores"] for a in trace["fixed"]], [a["scores"] for a in history])

    def test_replay_and_audit_cannot_change_candidate(self):
        seed = 12361
        example = next(x for x in records() if x["seed"] == seed)
        self.assertEqual(r.study(seed), example)
        with patch.object(r.env, "gate", return_value="HOLD: test override"):
            changed = r.study(seed)
        self.assertEqual(changed["traces"], example["traces"])
        for shift in r.SHIFTS:
            for k in r.ARMS:
                actual = changed["results"][shift]["arms"][k]
                before = example["results"][shift]["arms"][k]
                self.assertEqual(actual, dict(before, gate="HOLD: test override"))
        decision = example["traces"]["reset"][6]
        self.assertEqual(decision["scores"], [2054, 2080, 2054, 1952])
        a = example["results"]["stable"]["arms"]
        self.assertEqual(a["reset"]["cost"] - a["bank"]["cost"], 690)
        self.assertEqual((a["reset"]["regressions"], a["reset"]["fixes"]), (14, 7))

    def test_results_in_the_writeup(self):
        data = list(records())
        for arm, work, extras, wins in (("bank", 287400, 0, 0),
                                         ("self", 389400, 1106, 92),
                                         ("reset", 393120, 1107, 202)):
            trace = [t for d in data for t in d["traces"][arm]]
            self.assertEqual(sum(t["used"] for t in trace), work)
            self.assertEqual(sum(len(t["scores"]) == 4 for t in trace), extras)
            self.assertEqual(sum(t["chosen"] == 3 for t in trace), wins)
        self.assertEqual(sum(r.text_only(d["traces"]["bank"]) for d in data), 387168)
        for shift, difference in (("stable", -10370), ("rotated", -776), ("hidden", -6304)):
            rows = [d["results"][shift]["arms"] for d in data]
            self.assertTrue(all(a["gate"].startswith("HOLD:") for row in rows for a in row.values()))
            delta = [a["reset"]["cost"] - a["bank"]["cost"] for a in rows]
            self.assertEqual(sum(delta), difference)
            if shift == "stable":
                self.assertEqual(sum(delta[100:]), -3038)
                self.assertEqual(r.interval(delta[100:]), (-91.96, 30.54))
                self.assertEqual((sum(x < 0 for x in delta), delta.count(0)), (68, 71))

    def test_artifact_invariants(self):
        data = list(records())
        self.assertEqual([x["seed"] for x in data], list(r.SEEDS))
        for record in data:
            for k in r.ARMS:
                trace = record["traces"][k]
                self.assertEqual(len(trace), 8)
                for t in trace:
                    self.assertEqual(t["chosen"], t["scores"].index(min(t["scores"])))
                    self.assertEqual(len(t["scores"]), 1 + len(t["children"]))
                    self.assertIn(t["used"], range(96, 289, 24))
                    if len(t["children"]) == 3:
                        self.assertIn(k, ("self", "reset"))
                        self.assertGreaterEqual(t["used"], 192)
                for shift in r.SHIFTS:
                    a = record["results"][shift]["arms"]
                    row = a[k]
                    self.assertEqual(row["cost"], 2*row["reviews"] + 80*row["errors"] + 5*row["patches"])
                    self.assertEqual(row["errors"] - a["bank"]["errors"], row["regressions"] - row["fixes"])
                    self.assertTrue(row["gate"].startswith(("HOLD:", "SHADOW ONLY:")))
        with self.assertRaises(ValueError):
            r.report([data[0]] * len(data))
