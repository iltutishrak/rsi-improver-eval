"""Regression checks for the no-training control."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import code_search as cs
import fallback as fb


class FallbackTest(unittest.TestCase):
    def test_host_alone_generates_every_alternative(self):
        for draw in range(4):
            raw = cs.propose(fb.IDENTITY, draw)
            self.assertEqual(raw, ((0, 1, 2, 3),) * 2)
            for i in range(64):
                pair = cs.distinct_pair(*raw, i)
                self.assertEqual(pair, (cs.offset_policy(0), cs.offset_policy(1 + i % 3)))

    def test_nested_examples_and_independent_outcomes(self):
        for shift in fb.SHIFTS:
            small, wide = [
                next(cs.batches(2500, "test", 1, shift, size))
                for size in (8, 26)
            ]
            audit = next(cs.batches(2500, "audit", 1, shift))
            self.assertEqual(small.build, wide.build[:8])
            self.assertEqual(small.future, wide.future)
            ids = {case.key for case in wide.build + audit.build + audit.future}
            self.assertTrue(ids.isdisjoint(case.key for case in wide.future))
            empty = cs.Batch(small.build, (), small.draw)
            a, b = [cs.trial(fb.IDENTITY, task, cs.Meter(16), distinct=True)
                    for task in (small, empty)]
            self.assertEqual(a, b)

    def test_replay_and_query_counts(self):
        with Path(__file__).with_name("fallback-results.jsonl").open() as data:
            saved = [json.loads(line) for line in data]
        self.assertEqual([r["seed"] for r in saved], list(fb.SEEDS))
        with patch.object(cs, "rollout", wraps=cs.rollout) as calls:
            self.assertEqual(fb.study(2500), saved[0])
        charges = []
        for call in calls.call_args_list:
            _, batches, meter = call.args
            if not batches[0].future[0].key.startswith("test-"):
                continue
            self.assertEqual(meter.left, 0)
            width = 4 if call.kwargs["full"] else 2
            charges.append(sum(len(b.build) * width for b in batches))
        self.assertEqual(charges, [1024, 1024, 3328, 1024, 3328] * 3)
