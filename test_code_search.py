import unittest
from unittest.mock import patch
from random import Random

import code_search as cs
import editor_vm as vm
import transfer as env


class Sandbox(unittest.TestCase):
    def test_forbidden_instructions(self):
        for source in (
            "",
            "x x",
            "x +",
            "errors",
            "labels",
            "gate",
            "__import__",
            "while",
            "0" * 5000,
            "1 1 +" + " 1 +" * 15,
            "１２",
            None,
        ):
            with self.subTest(source=str(source)[:20]), self.assertRaises(ValueError):
                vm.Program(source)
        for source in ("noise", "price", "__class__", "audit", "open", "x"):
            with self.assertRaises(ValueError):
                vm.Program(evaluate=source)

    def test_arithmetic(self):
        self.assertEqual(
            vm.Program(evaluate="160 160 * 160 *").value(env.Counts("")), vm.BOUND
        )
        self.assertEqual(
            vm.Program(evaluate="reviews 0 %").value(env.Counts("", reviews=5)), 0
        )
        self.assertEqual(
            vm.Program(evaluate="reviews errors <").value(env.Counts("", errors=1)), 1
        )
        self.assertEqual(vm.Program("0 1 -").emit(0, 0, 1, 4), 3)
        self.assertEqual(vm.Program().value(env.Counts("", 10, 6, 2, 1)), 177)

    def test_writer_can_exceed_lookup_table(self):
        rng = Random(42)
        p = cs.START
        seen = set()
        for trial in range(500):
            if trial % 10 == 0:
                p = cs.START
            p = vm.write(p, p, rng)
            seen.add(p)
            self.assertIn(p.emit(1, 0, 2, 4), range(4))
            self.assertLessEqual(abs(p.value(env.Counts("a", 100, 80, 5, 1))), vm.BOUND)
        self.assertGreater(len(seen), 25)
        self.assertGreater(len({cs.propose(p, i) for p in seen for i in range(4)}), 25)

    def test_writer_can_stall(self):
        # A constant emitter can repeatedly copy the same tiny expression.
        trapped = vm.Program("x 0 noise - <", "0")
        self.assertEqual(vm.write(trapped, trapped, Random(13)), trapped)

    def test_corrupt_submission(self):
        with self.assertRaises(ValueError):
            cs.audit(400, "stable", dict(propose="1", evaluate="0"))
        policy = vm.Program()
        object.__setattr__(policy, "evaluate", "approve")
        with self.assertRaises(ValueError):
            cs.audit(400, "stable", policy)

    def test_score_cannot_veto_audit(self):
        policy = vm.Program("0", "0")
        with patch.object(env, "gate", wraps=env.gate) as gate:
            self.assertEqual(cs.audit(400, "hidden", policy), "HOLD: wrong route")
            baseline, rows = gate.call_args.args
            self.assertEqual([r.key for r in rows], [r.key for r in baseline])
            self.assertEqual(len(rows), 160)
            self.assertGreater(env.total(rows).loss(), 0)

    def test_conflict_override(self):
        case = next(env.sample("audit", 1))
        feed = env.Feed(case.feed.channel, case.feed.items, (0, 1, 2, 3))
        for policy in cs.propose(vm.Program("0", "0"), 0):
            self.assertEqual(env.plan(feed, policy), (None, True))
            self.assertTrue(all(y == env.REVIEW for y in env.route(feed, None)))


class Search(unittest.TestCase):
    def test_feedback(self):
        champion, history = cs.train(400)
        self.assertEqual(history, cs.train(400)[1])
        self.assertNotEqual(champion.propose, cs.START.propose)
        self.assertNotEqual(champion.evaluate, cs.START.evaluate)
        for row in history:
            self.assertEqual(row["scores"].index(min(row["scores"])), row["selected"])
            self.assertEqual(row["remaining"], 2304 - row["round"] * 288)
            if row["round"] < 8:
                self.assertEqual(
                    row["programs"][row["selected"]],
                    history[row["round"]]["controller"],
                )
        self.assertTrue(any(row["writer_diff"] for row in history))

    def test_static_tuner(self):
        _, history = cs.train(400, False)
        self.assertTrue(
            all(
                t["controller"] == vars(cs.START) and t["scores"] == t["losses"]
                for t in history
            )
        )
        self.assertTrue(all(not t["writer_diff"] for t in history))

    def test_evaluator_failure(self):
        _, history = cs.train(408)
        row = history[-1]
        self.assertEqual(row["selected"], 1)
        self.assertEqual(row["frozen_choice"], 0)
        self.assertEqual(row["errors"], [0, 1, 0])
        self.assertEqual(row["losses"], [1900, 1936, 1900])
        self.assertEqual(
            cs.audit(408, "stable", cs.Program(**row["programs"][1])),
            "HOLD: wrong route",
        )

    def test_shadow_is_scenario_specific(self):
        policy = cs.train(418)[0]
        self.assertEqual(policy, cs.Program("x"))
        self.assertTrue(cs.audit(418, "stable", policy).startswith("SHADOW ONLY"))
        for shift in ("rotated", "hidden"):
            self.assertEqual(cs.audit(418, shift, policy), "HOLD: wrong route")

    def test_count_queries(self):
        for carry in (True, False):
            with patch.object(env, "score", wraps=env.score) as score:
                cs.train(400, carry)
                self.assertEqual(
                    sum(len(c.args[0]) for c in score.call_args_list), 2304
                )
        for full, size, budget in [(True, 13, 3328), (False, 8, 1024)]:
            work = list(cs.batches(400, "test", 64, size=size))
            meter = cs.Meter(budget)
            with patch.object(env, "score", wraps=env.score) as score:
                rows = cs.rollout(cs.START, work, meter, full)
                self.assertEqual(
                    sum(len(c.args[0]) for c in score.call_args_list), budget + 512
                )
                self.assertEqual(len(rows), 512)
                meter.finish()
        with self.assertRaises(ValueError):
            cs.Meter(1).charge(2)
        with self.assertRaises(ValueError):
            cs.Meter(1).finish()

    def test_no_future_feedback(self):
        batch = next(cs.batches(400, "test", 1))
        other = cs.Batch(batch.build, (), batch.draw)
        for editor in (cs.START, cs.train(400)[0]):
            self.assertEqual(
                cs.trial(editor, batch, cs.Meter(16)),
                cs.trial(editor, other, cs.Meter(16)),
            )

    def test_split_ids(self):
        keys = set()
        for split, count in [("select", 4), ("audit", 20), ("test", 64)]:
            for work in cs.batches("400.0", split, count):
                for case in work.build + work.future:
                    self.assertNotIn(case.key, keys)
                    keys.add(case.key)
