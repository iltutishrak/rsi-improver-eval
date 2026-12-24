"""Check the proposal constraint, price lock and equal query accounting."""

from itertools import product
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import code_search as cs
import distinct
import locked
import transfer as env


class DistinctTraining(unittest.TestCase):
    def test_all_256_mappings_and_displacements(self):
        for policy in product(range(4), repeat=4):
            alternatives = []
            for index in range(3):
                first, second = cs.distinct_pair(policy, policy, index)
                self.assertEqual(first, policy)
                self.assertTrue(
                    all(a != b and b in range(4) for a, b in zip(first, second))
                )
                self.assertEqual(
                    cs.distinct_pair(first, second, index), (first, second)
                )
                alternatives.append(second)
            self.assertEqual(len(set(alternatives)), 3)

    def test_forced_duplicate_in_round_one_and_every_later_round(self):
        repeated = cs.Program("x")
        with patch.object(cs, "write", return_value=repeated), patch.object(
            cs, "choose", wraps=cs.choose
        ) as calls, patch.object(env, "score", wraps=env.score) as queries:
            _, history = cs.train(1200, lock=True, distinct=True)
        self.assertEqual(len(history), 8)
        self.assertEqual(calls.call_count, 8 * 3 * 4)
        self.assertEqual(sum(len(c.args[0]) for c in queries.call_args_list), 2304)
        for call in calls.call_args_list:
            editor, batch, (a, b), meter = call.args
            self.assertNotEqual(a, b)
            self.assertEqual(editor.evaluate, cs.START.evaluate)
            self.assertEqual(meter.left, 0)
        self.assertEqual(history[0]["remaining"], 2016)
        self.assertTrue(all(row["scores"] == row["losses"] for row in history))

    def test_external_audit_applies_same_rule(self):
        with patch.object(cs, "choose", wraps=cs.choose) as trials, patch.object(
            env, "gate", wraps=env.gate
        ) as gate:
            verdict = cs.audit(1200, "rotated", cs.Program("x"), distinct=True)
        self.assertEqual(trials.call_count, 40)
        self.assertTrue(
            all(c.args[2][0] != c.args[2][1] for c in trials.call_args_list)
        )
        self.assertEqual(len(gate.call_args.args[1]), 160)
        self.assertTrue(verdict.startswith("HOLD:"))

    def test_eval_only_control_exact_replay(self):
        work = list(cs.batches(1200, "test", 64, "rotated"))
        policy = cs.Program("x")
        meter = cs.Meter(1024)
        rows = cs.rollout(policy, work, meter, distinct=True)
        meter.finish()
        self.assertEqual(env.total(rows), locked.distinct_replay(policy, work))

    def test_pair_is_fixed_before_scoring(self):
        work = next(cs.batches(1200, "test", 1))
        with patch.object(cs, "choose", wraps=cs.choose) as choose:
            for batch in (work, cs.Batch(tuple(reversed(work.build)), (), work.draw)):
                cs.trial(cs.Program("x"), batch, cs.Meter(16), distinct=True, index=2)
            for call in choose.call_args_list:
                self.assertEqual(call.args[2], ((0, 1, 2, 3), (3, 0, 1, 2)))

    def test_draw_diagnostic_matches_runner(self):
        p = cs.Program("i noise *")
        count = sum(
            len(set(cs.propose(p, b.draw))) == 1
            for b in cs.batches(1200, "test", 64, "rotated", 13)
        )
        self.assertEqual(
            distinct.duplicate_count(
                {"seed": 1200, "programs": {"distinct": vars(p)}}, "distinct"
            ),
            count,
        )

    def test_result_integrity(self):
        with Path(__file__).with_name("distinct-results.jsonl").open() as data:
            records = [json.loads(line) for line in data]
        self.assertEqual([r["seed"] for r in records], list(range(1200, 1300)))
        for r in records:
            self.assertEqual(r["programs"]["distinct"]["evaluate"], cs.START.evaluate)
            self.assertEqual([t["shift"] for t in r["trials"]], list(locked.SHIFTS))
            for case in r["trials"]:
                for arm in case["results"].values():
                    self.assertEqual(
                        arm["cost"],
                        arm["reviews"] * 2 + arm["patches"] * 5 + arm["errors"] * 80,
                    )

    def test_reproduce_first_saved_run(self):
        with Path(__file__).with_name("distinct-results.jsonl").open() as data:
            first = json.loads(next(data))
        self.assertEqual(first["seed"], 1200)
        self.assertEqual(distinct.study(1200), first)
