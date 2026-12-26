"""Same-parent checks for the ninth round."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import code_search as cs
import next_edit as ne
import transfer as env


class NextEditTest(unittest.TestCase):
    def test_same_parent_locked_budget_and_ninth_round_replay(self):
        with patch.object(cs, "rollout", wraps=cs.rollout) as calls:
            programs, record = ne.freeze(4800)
        edits = calls.call_args_list[-6:]
        for call in edits:
            self.assertIs(call.args[1], edits[0].args[1])
            self.assertEqual(call.args[2].left, 0)
            self.assertTrue(call.kwargs["distinct"])
            self.assertEqual(call.args[0].evaluate, cs.START.evaluate)
        self.assertIs(edits[0].args[0], edits[3].args[0])
        self.assertEqual(edits[0].args[0], programs["keep"])
        with patch.object(cs, "ROUNDS", 9), patch.object(
            cs, "Meter", side_effect=lambda n, meter=cs.Meter: meter(n + 288)
        ):
            ninth, trace = cs.train(4800, lock=True, distinct=True)
        self.assertEqual(ninth, programs["carry"])
        self.assertEqual(trace[-1]["scores"], record["edits"]["carry"]["scores"])

    def test_no_audit_or_test_for_selection(self):
        real = cs.batches
        def protected(key, split, *args, **kwargs):
            self.assertEqual(split, "select")
            return real(key, split, *args, **kwargs)
        with patch.object(cs, "batches", side_effect=protected):
            ne.freeze(4801)
        bad = cs.Program(evaluate="0")
        for pair in ((bad, cs.START), (cs.START, bad)):
            with self.assertRaises(ValueError):
                ne.contest(*pair, 4801, ())

    def test_control_and_budget(self):
        selection = list(cs.batches("control", "select", 4, "control"))
        # One tie and one strict improvement with deterministic catalog lengths.
        with patch.object(ne, "write", return_value=cs.START):
            winner, trace = ne.contest(cs.START, cs.START, 1, selection)
            self.assertEqual(trace["chosen"], 0)
            self.assertIs(winner, cs.START)
            for size in (3, 5):
                with self.assertRaises(ValueError):
                    ne.contest(cs.START, cs.START, 1, (selection * 2)[:size])
        with patch.object(ne, "write", return_value=cs.Program("x")):
            _, trace = ne.contest(cs.START, cs.START, 1, selection)
            self.assertLess(trace["scores"][1], trace["scores"][0])
            self.assertEqual(trace["chosen"], 1)

    def test_net_zero_can_hide_a_regression(self):
        old = [env.Counts("A", 10, errors=1), env.Counts("B", 10)]
        new = [env.Counts("A", 10), env.Counts("B", 10, errors=1)]
        row = ne.compare(old, new)
        self.assertEqual((row["fixes"], row["regressions"]), (1, 1))
        self.assertEqual(env.gate(old, new), "HOLD: wrong route")
        with self.assertRaises(ValueError):
            ne.compare(old, new[::-1])

    def test_neutral_code_and_real_change(self):
        self.assertEqual(len(ne.signature("x")), 12)
        self.assertEqual(ne.signature("x"), ne.signature("x 4 +"))
        self.assertNotEqual(ne.signature("x"), ne.signature("x 1 +"))
        record = {"parent": "x", "edits": {"carry": {
            "children": ["x 1 +", "x 5 +"]}}}
        self.assertEqual(ne.novelty(record, "carry"), 1)

    def test_saved_runs(self):
        path = Path(__file__).with_name("next-edit.jsonl")
        records = [json.loads(line) for line in path.read_text().splitlines()]
        self.assertEqual([r["seed"] for r in records], list(ne.SEEDS))
        self.assertEqual(records[0], ne.study(ne.SEEDS.start))
        for record in records:
            for trial in record["results"].values():
                for arm in ne.ARMS:
                    counts = trial[arm]
                    self.assertEqual(counts["errors"] - trial["keep"]["errors"],
                                     counts["regressions"] - counts["fixes"])
                    self.assertEqual(counts["cost"], 2 * counts["reviews"]
                                     + 80 * counts["errors"] + 5 * counts["patches"])
