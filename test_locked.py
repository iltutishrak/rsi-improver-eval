"""Boundary checks for the locked-score comparison."""

import unittest
from unittest.mock import patch

import code_search as cs
import locked
import transfer as env


class LockedSearch(unittest.TestCase):
    def test_all_generations_and_task_trials_keep_prices(self):
        observed = []

        def price(policy, row):
            self.assertEqual(policy.evaluate, cs.START.evaluate)
            observed.append(row)
            return row.loss()

        with patch.object(cs.Program, "value", price):
            final, history = cs.train(600, lock=True)
        self.assertEqual(len(observed), 8 * (3 * 4 * 2 + 3))
        self.assertNotEqual(final.propose, cs.START.propose)
        for i, t in enumerate(history):
            self.assertEqual(t["scores"], t["losses"])
            self.assertEqual(t["selected"], t["frozen_choice"])
            self.assertTrue(
                all(p["evaluate"] == cs.START.evaluate for p in t["programs"])
            )
            if i:
                prev = history[i - 1]
                self.assertEqual(t["controller"], prev["programs"][prev["selected"]])

    def test_reject_evaluator_edit_before_any_query(self):
        with patch.object(
            cs, "write", return_value=cs.Program(evaluate="0")
        ), patch.object(env, "score") as score:
            with self.assertRaisesRegex(ValueError, "Scoring rule changed"):
                cs.train(600, lock=True)
            score.assert_not_called()

    def test_locked_budget_and_fixed_writer(self):
        for carry in (False, True):
            with patch.object(env, "score", wraps=env.score) as score:
                _, history = cs.train(600, carry, lock=True)
                self.assertEqual(
                    sum(len(c.args[0]) for c in score.call_args_list), 2304
                )
                self.assertEqual(history[-1]["remaining"], 0)
            if not carry:
                self.assertTrue(
                    all(
                        t["controller"] == vars(cs.START) and not t["writer_diff"]
                        for t in history
                    )
                )

    def test_previous_failure_remains_reproducible(self):
        _, history = cs.train(408)
        self.assertEqual(history[-1]["selected"], 1)
        self.assertEqual(history[-1]["losses"], [1900, 1936, 1900])
        _, protected = cs.train(408, lock=True)
        self.assertEqual(protected[-1]["scores"], protected[-1]["losses"])

    def test_comparison_pairs_same_future_and_checks_host_gate(self):
        with patch.object(
            cs, "audit", return_value="HOLD: test"
        ) as audit, patch.object(cs, "rollout", wraps=cs.rollout) as play:
            row = locked.evaluate(
                600, "rotated", {"locked": cs.START, "exhaustive": cs.START}
            )
        audit.assert_called_once_with(600, "rotated", cs.START)
        self.assertEqual(row["audit"], "HOLD: test")
        short, full = [call.args[1] for call in play.call_args_list]
        self.assertEqual(len(short), 64)
        for a, b in zip(short, full):
            self.assertIs(a.future, b.future)
            self.assertEqual(a.build, b.build[:8])
            self.assertEqual(a.draw, b.draw)
        self.assertEqual([call.args[2].left for call in play.call_args_list], [0, 0])

    def test_duplicate_fixes_still_use_both_trials(self):
        repeated = cs.Program("x")
        self.assertEqual(locked.distinct_draws(vars(repeated)), 0)
        self.assertEqual(locked.distinct_draws(vars(cs.START)), 4)
        meter = cs.Meter(16)
        with patch.object(env, "score", wraps=env.score) as scoring:
            cs.trial(repeated, next(cs.batches(601, "test", 1)), meter)
            self.assertEqual(scoring.call_count, 2)
            self.assertEqual(scoring.call_args_list[0], scoring.call_args_list[1])
        meter.finish()

    def test_exploratory_replay_spends_the_same_budget(self):
        work = list(cs.batches(621, "test", 64, "rotated"))
        with patch.object(cs, "choose", wraps=cs.choose) as choose:
            locked.distinct_replay(cs.Program("x"), work)
        self.assertEqual(len(choose.call_args_list), 64)
        for call in choose.call_args_list:
            first, second = call.args[2]
            self.assertNotEqual(first, second)
            self.assertEqual(call.args[3].left, 0)
        self.assertEqual(
            locked.distinct_replay(cs.START, work),
            env.total(cs.rollout(cs.START, work, cs.Meter(1024))),
        )

    def test_rotation_preserves_draws_but_changes_routes(self):
        a = next(cs.batches(600, "test", 1, "stable"))
        b = next(cs.batches(600, "test", 1, "rotated"))
        self.assertEqual(a.draw, b.draw)
        self.assertEqual([c.key for c in a.future], [c.key for c in b.future])
        self.assertEqual(
            [len(c.feed.items) for c in a.future], [len(c.feed.items) for c in b.future]
        )
        self.assertNotEqual(a, b)
