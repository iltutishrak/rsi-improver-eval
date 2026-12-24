import unittest
from unittest.mock import patch
from random import Random

import recursive as r
import transfer as env


class SelfEditing(unittest.TestCase):
    def test_same_logic_on_self(self):
        editor, trace = r.evolve(100)
        self.assertEqual(len(trace), 8)
        self.assertEqual(trace[0]["selected"], 1)
        for i, row in enumerate(trace):
            self.assertEqual(row["controller"], vars(r.START) if i == 0 else previous)
            controller = r.Editor(**row["controller"])
            self.assertEqual(
                row["operators"], r.generate(controller, Random(f"propose.100.{i}"))
            )
            self.assertEqual(row["selected"], row["scores"].index(min(row["scores"])))
            previous = row["candidates"][row["selected"]]
        self.assertEqual(vars(editor), previous)
        self.assertEqual(trace[1]["controller"], dict(favorite=1, price=320))
        self.assertEqual(trace, r.evolve(100)[1])

    def test_frozen_controller(self):
        _, history = r.evolve(100, False)
        self.assertTrue(all(row["controller"] == vars(r.START) for row in history))
        self.assertTrue(any(row["selected"] for row in history))

    def test_both_rules_affect_behavior(self):
        self.assertEqual(r.generate(r.Editor(2), Random(1))[0], 2)
        rows = [env.Counts("a", 40, 25, 1, 1), env.Counts("b", 40, 36, 0, 1)]
        self.assertEqual(r.evaluate(r.Editor(-1, 20), rows), 0)
        self.assertEqual(r.evaluate(r.START, rows), 1)
        self.assertEqual(rows[0].loss(), 135)

    def test_budget(self):
        for recursive in (False, True):
            with patch.object(r, "play", wraps=r.play) as calls:
                r.evolve(100, recursive)
                self.assertEqual(calls.call_count, 24)
                self.assertEqual(
                    sum(
                        len(call.args[1]) * 3 * r.BLOCK for call in calls.call_args_list
                    ),
                    2304,
                )
        self.assertEqual(r.BUDGET, 3328)
        self.assertEqual(r.TEST * 4 * r.FIXED_SIZE, r.BUDGET)
        for i in range(-1, 4):
            for p in r.PRICES:
                choices = r.generate(r.Editor(i, p), Random(2))
                self.assertEqual(len(choices), 2)
                self.assertEqual(len(set(choices)), 2)

    def test_partition(self):
        with patch.object(r, "block", wraps=r.block) as calls:
            learned, _ = r.evolve(100)
            train = {call.args[:2] for call in calls.call_args_list}
            self.assertEqual(len(train), 64)
            self.assertEqual({x[0] for x in train}, {"build", "select"})
            calls.reset_mock()
            r.screen(100, learned, "stable")
            audit = {call.args[:2] for call in calls.call_args_list}
            calls.reset_mock()
            r.tasks(100, r.TEST, "test")
            test = {call.args[:2] for call in calls.call_args_list}
            self.assertFalse(train & audit or train & test or audit & test)

    def test_no_test_feedback(self):
        sample, draw = r.tasks(100, 1, "test")[0]
        build, unseen = sample
        markers = tuple([i] for i in range(4))
        for policy in [r.START, r.Editor(1, 20)]:
            chosen = r.repair(policy, (build, markers), draw)[0]
            self.assertIs(r.repair(policy, (build, unseen), draw), unseen[chosen])

    def test_reject_invalid(self):
        for args in [(4, 80), (-2, 80), (True, 80), (0, 0), (1, 80.0)]:
            with self.assertRaises(ValueError):
                r.Editor(*args)
        with self.assertRaises(ValueError):
            r.screen(100, {"favorite": 0, "price": 20, "guard": False}, "stable")

    def test_gate_independent_of_internal_price(self):
        for price in r.PRICES:
            self.assertEqual(
                r.screen(100, r.Editor(0, price), "hidden"), "HOLD: wrong route"
            )
        with patch.object(env, "gate", return_value="HOLD: external veto") as gate:
            self.assertEqual(r.screen(100, r.START, "stable"), "HOLD: external veto")
            self.assertEqual(len(gate.call_args.args[1]), 160)

    def test_forced_conflicts(self):
        case = next(env.sample("audit", 1))
        feed = env.Feed(case.feed.channel, case.feed.items, tuple(range(4)))
        for i in range(4):
            self.assertEqual(env.plan(feed, r.offset_policy(i)), (None, True))
