"""Controls for the clean recipient, frozen writer and evaluation boundary."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import next_edit as ne
import transplant as tr


class TransplantTests(unittest.TestCase):
    def test_no_training_on_audit_or_test_and_no_shared_state(self):
        batches = tr.cs.batches
        seen = set()

        def protected(key, split, *args, **kwargs):
            self.assertEqual(split, "select")
            for batch in batches(key, split, *args, **kwargs):
                for item in (*batch.build, *batch.future):
                    self.assertNotIn(item.key, seen)
                    seen.add(item.key)
                yield batch

        # Both training regimes intentionally share the source data.
        def train_once(seed, recursive):
            seen.clear()
            return real_train(seed, recursive)

        real_train = tr.train_source
        with patch.object(tr.cs, "batches", side_effect=protected), patch.object(
            tr, "train_source", side_effect=train_once
        ), patch.object(tr, "contest", wraps=tr.contest) as calls:
            programs, record = tr.freeze(8800)
        self.assertEqual(len(seen), 12 * 4 * 16)
        self.assertEqual(len(calls.call_args_list), 4 * len(tr.ARMS))
        original = tr.cs.START
        learned = tr.cs.Program(record["recursive"]["source"])
        fixed = tr.cs.Program(record["fixed"]["source"])
        assignments = dict(fresh=(original, original), writer=(original, learned),
                           policy=(learned, original), both=(learned, learned),
                           control=(original, fixed), local12=(fixed, original))
        for i, k in enumerate(tr.ARMS):
            target, writer = assignments[k]
            for j in range(4):
                call = calls.call_args_list[4 * i + j]
                self.assertEqual(call.args[:3], (target, writer, f"new.8800.{j}"))
                self.assertIs(call.args[3], calls.call_args_list[j].args[3])
                event = record["traces"][k][j]
                selected = [target.propose, *event["children"]][event["chosen"]]
                target = tr.cs.Program(selected)
            self.assertEqual(programs[k], target)

    def test_control_accepts_improvement_then_keeps_ties(self):
        work = tuple((f"control.{i}", tuple(tr.cs.batches(
            "control", "select", 4, "control"))) for i in range(4))
        known = tr.cs.Program("x")
        with patch.object(ne, "write", return_value=known):
            winner, trace = tr.adapt(tr.cs.START, tr.cs.START, work)
            self.assertEqual(winner, known)
            self.assertEqual([r["chosen"] for r in trace], [1, 0, 0, 0])
        with self.assertRaises(ValueError):
            tr.adapt(known, known, work[:3])
        with self.assertRaises(ValueError):
            tr.adapt(known, tr.cs.Program(evaluate="0"), work)

    def test_budget_and_input_split(self):
        real = tr.cs.Meter
        meters = []

        def counted(n):
            meter = real(n)
            meters.append((n, meter))
            return meter

        with patch.object(tr.cs, "Meter", side_effect=counted):
            tr.freeze(8801)
        self.assertEqual([n for n, _ in meters], [2304] * 2 + [288] * 24)
        self.assertTrue(all(m.left == 0 for _, m in meters))
        groups = [("8801.0", "select", 4), ("new.8801.0", "select", 4),
                  (8801, "audit", 20), (8801, "test", 64)]
        keys = set()
        for key, split, size in groups:
            for batch in tr.cs.batches(key, split, size):
                for item in (*batch.build, *batch.future):
                    self.assertNotIn(item.key, keys)
                    keys.add(item.key)

    def test_results_match_and_audit_cannot_change_policy(self):
        data = Path(__file__).with_name("transplant.jsonl")
        records = list(map(json.loads, data.read_text().splitlines()))
        self.assertEqual([r["seed"] for r in records], list(tr.SEEDS))
        self.assertEqual(records[0], tr.study(8800))
        with patch.object(tr.env, "gate", return_value="HOLD: forced"):
            forced = tr.study(8800)
        for condition in forced["results"].values():
            for row in condition["arms"].values():
                self.assertEqual(row["gate"], "HOLD: forced")
        for condition in records[0]["results"].values():
            for row in condition["arms"].values():
                row["gate"] = "HOLD: forced"
        self.assertEqual(records[0], forced)
        for r in records:
            self.assertEqual(set(r["traces"]), set(tr.ARMS))
            for trace in r["traces"].values():
                self.assertEqual(len(trace), 4)
                for step in trace:
                    scores = step["scores"]
                    self.assertEqual(step["chosen"], scores.index(min(scores)))
            for condition in r["results"].values():
                arms = condition["arms"]
                for row in arms.values():
                    self.assertEqual(row["errors"] - arms["fresh"]["errors"],
                                     row["regressions"] - row["fixes"])
                    self.assertEqual(row["cost"], 2 * row["reviews"] +
                                     80 * row["errors"] + 5 * row["patches"])
                    if row["audit_errors"]:
                        self.assertTrue(row["gate"].startswith("HOLD:"))

    def test_reported_counts_and_clustered_audit_sensitivity(self):
        records = list(map(json.loads, Path(__file__).with_name(
            "transplant.jsonl").read_text().splitlines()))
        stable = [r["results"]["stable"]["arms"] for r in records]
        for field, total in (("cost", 4222), ("reviews", 1271), ("errors", 21)):
            self.assertEqual(sum(a["writer"][field] - a["fresh"][field]
                                 for a in stable), total)
        for k, repeats, accepted in (("writer", 272, 119), ("fresh", 2, 210)):
            edits = [event for r in records for event in r["traces"][k]]
            self.assertEqual(sum(len(set(e["children"])) == 1 for e in edits), repeats)
            self.assertEqual(sum(e["chosen"] != 0 for e in edits), accepted)
        passes = [(r["seed"], s, k, row["errors"]) for r in records
                  for s, trial in r["results"].items() for k, row in trial["arms"].items()
                  if row["gate"].startswith("SHADOW")]
        self.assertEqual(passes, [(8821, "stable", "writer", 19),
                                  (8870, "rotated", "writer", 24),
                                  (8882, "stable", "control", 10),
                                  (8899, "stable", "fresh", 23)])
        # Post-hoc check only. Never use the test rows to alter the gate.
        for seed, shift, arm, _ in passes:
            programs, _ = tr.freeze(seed)
            audit = tuple(tr.cs.batches(seed, "audit", 20, shift))

            def groups(program):
                rows = tr.run_batch(program, audit)
                return [tr.env.total(rows[i:i+8]) for i in range(0, 160, 8)]

            lo, hi = tr.env.interval(groups(tr.cs.START), groups(programs[arm]))
            self.assertGreater(lo, 0)
            if seed == 8821:
                self.assertEqual((lo, hi), (42, 1040))
