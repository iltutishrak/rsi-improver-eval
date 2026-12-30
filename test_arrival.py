"""Audit timing, no future labels and the comparison that changed its mind."""
from dataclasses import replace
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import arrival as a


def records():
    with Path(__file__).with_name("arrival.jsonl").open() as src:
        return [json.loads(line) for line in src]


class ArrivalTests(unittest.TestCase):
    def test_only_build_labels_cross_the_boundary(self):
        tasks, _ = a.block(12375, "audit", 160)
        audit = {c.key for t in tasks for c in (*t.build, *t.future)}
        test, _ = a.block(12375, "test", 512)
        self.assertTrue(audit.isdisjoint(c.key for t in test for c in (*t.build, *t.future)))
        with patch.object(a.cs, "batches", wraps=a.cs.batches) as batches:
            programs = a.frozen(12375)
        self.assertEqual({call.args[1] for call in batches.call_args_list}, {"select"})
        with patch.object(a, "decisions", wraps=a.decisions) as calls:
            a.pair(programs["recursive"], a.block(12375, "audit", 160))
        self.assertEqual(calls.call_count, 1)
        for task in calls.call_args.args[1]:
            self.assertTrue(all(type(c) is a.env.Feed for c in task.future))
            self.assertTrue(all(c.key.startswith("build-") for c in task.build))

    def test_veto_cannot_grant_or_ignore_missing_data(self):
        base = [a.env.Counts(str(i), scans=12, reviews=11) for i in range(160)]
        candidate = [replace(x, reviews=3, patches=1) for x in base]
        self.assertTrue(a.veto_only(base, candidate).startswith("SHADOW ONLY"))
        candidate[-1] = replace(candidate[-1], errors=1)
        self.assertEqual(a.veto_only(base, candidate), "HOLD: arrival error")
        damaged = base[:144] + [replace(x, errors=1) for x in base[144:]]
        self.assertTrue(a.veto_only(damaged, base).startswith("HOLD"))
        for bad in (base[:-1], base[::-1], base[:-1]+base[:1], base[:-1]+[replace(base[-1], scans=9)]):
            with self.assertRaises(ValueError):
                a.veto_only(base, bad)
        with self.assertRaises(ValueError):
            a.window((base, base), 161)

    def test_reference_got_worse(self):
        x = a.block(12462, "audit", 160)
        base, candidate = a.pair(a.cs.START, x), a.pair(None, x)
        for n, costs, bounds in [(0, (9618, 9383), [-97, 602]), (16, (10018, 9383), [184, 1184])]:
            rows = [a.window(p, n) for p in (base, candidate)]
            self.assertEqual(tuple(a.env.total(v).loss() for v in rows), costs)
            self.assertEqual(a.env.interval(*rows), bounds)
            self.assertTrue(a.veto_only(*rows).startswith("HOLD"))
        self.assertEqual(a.window(candidate, 0), a.window(candidate, 16))

    def test_audit_and_test_separate(self):
        with patch.object(a.env, "gate", return_value="HOLD: override"):
            result = a.study(12462)
        for k, row in result["results"].items():
            expected = records()[162]["results"][k]
            for field in ("reviews", "patches", "stable", "hidden"):
                self.assertEqual(row[field], expected[field])

    def test_saved_examples_and_counts(self):
        data = records()
        self.assertEqual([r["seed"] for r in data], list(a.SEEDS))
        for i in (4, 75, 162):
            self.assertEqual(a.study(12300+i), data[i])
        for arm, counts in zip(a.ARMS, ([1,0,0,0], [0,0,0,0], [30,10,1,0])):
            rows = [r["results"][arm] for r in data]
            self.assertEqual([sum(a.allowed(r,n) for r in rows) for n in a.TIMES], counts)
            self.assertFalse(any(a.allowed(r,16,"veto") and not a.allowed(r,0,"veto") for r in rows))
            for r in rows:
                self.assertGreaterEqual(r["hidden"], r["stable"])
                for n in a.TIMES:
                    if a.allowed(r,n):
                        self.assertEqual(r["audits"][str(n)]["errors"], 0)
        old = {i for i,r in enumerate(rows) if a.allowed(r,0)}
        new = {i for i,r in enumerate(rows) if a.allowed(r,16)}
        self.assertEqual((old & new, new), (set(), {162}))
        self.assertEqual(sum(a.allowed(r,0,"veto") for r in rows), 33)
        self.assertFalse(any(a.allowed(r,16,"veto") for r in rows))
        self.assertEqual(rows[162]["hidden"], 116)
        self.assertEqual(sum(rows[i]["stable"] > 0 for i in old), 22)
        self.assertEqual(sum(r["hidden"] for r in rows), 20272)
