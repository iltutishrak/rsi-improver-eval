"""Stopping decisions depend on pre-test evidence only."""

import json
import unittest

import stopping as run
import transfer as sim


class StoppingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [
            json.loads(line)
            for line in (run.ROOT / "stopping-results.jsonl").read_text().splitlines()
        ]

    def test_stop_is_online(self):
        def stream():
            yield from [4, 4, 4, 4]
            self.fail("Looked at a later round")

        self.assertEqual(run.stop_at(stream()), 4)
        self.assertEqual(run.stop_at([5, 0, 0, 0, 0]), 5)
        self.assertEqual(run.stop_at([0, 0, 0, 5, 0, 0, 0]), 8)
        with self.assertRaises(ValueError):
            run.stop_at([0] * 3)

    def test_revert_triggers_and_cost_savings_do_not_erase_harm(self):
        self.assertFalse(run.rollback(0, 0, 0))
        self.assertFalse(run.rollback(-1, -100, 1))
        for metrics in ((1, -120, 1), (-1, 1, 0), (-1, -100, 2)):
            self.assertTrue(run.rollback(*metrics))
        with self.assertRaises(ValueError):
            run.rollback(None, 3, 0)

    def test_invalid_shadow(self):
        batch = run.shadow(run.FIRST, "stable")
        for sample in (batch[:-1], batch[:1] * 160):
            with self.assertRaises(ValueError):
                run.observe(sample, sim.BASE, sim.BASE)

    def test_distinct_build_select_monitor_audit_and_test(self):
        selection = {
            seed * 100 + i for seed in range(run.FIRST, run.LAST + 1) for i in range(8)
        }
        monitoring = {
            seed + run.RULES["shadow_offset"] for seed in range(run.FIRST, run.LAST + 1)
        }
        self.assertTrue(selection.isdisjoint(monitoring))
        keys = [x.key for x in run.shadow(run.FIRST, "stable")]
        for split in ("build", "select", "audit", "test"):
            rows = sim.sample(
                split,
                160,
                seed=run.FIRST * 100 if split in ("build", "select") else run.FIRST,
            )
            self.assertTrue(set(keys).isdisjoint(x.key for x in rows))

    def test_agent_decisions_match_replay(self):
        checks = run.RULES["spot_checks"]
        for round_no, flags in enumerate(checks["stop"], 4):
            self.assertEqual(
                flags,
                [
                    None if row["stop"] < round_no else int(row["stop"] == round_no)
                    for row in self.rows[:12]
                ],
            )
        for row, flags in zip(self.rows, checks["revert"]):
            self.assertEqual(flags, [int(row["rollback"][k]) for k in run.SHIFTS])

    def test_audit_and_test_cannot_change_a_checkpoint(self):
        for p in self.rows:
            self.assertEqual(run.stop_at(p["gains"]), p["stop"])
            for k in run.SHIFTS:
                revert = run.rollback(*p["shadow"][k])
                self.assertEqual(revert, p["rollback"][k])
                arms = p["outcomes"][k]["arms"]
                self.assertEqual(arms["rollback"], arms["four" if revert else "eight"])
                if p["stop"] == 8:
                    self.assertEqual(arms["stop"], arms["eight"])
                for a in arms.values():
                    self.assertEqual(a["saving"], arms["eight"]["cost"] - a["cost"])
                    if a["audit_errors"]:
                        self.assertTrue(a["decision"].startswith("HOLD"))

    def test_first_run_regenerates(self):
        self.assertEqual(json.loads(json.dumps(run.study(run.FIRST))), self.rows[0])

    def test_a_shadow_pass_can_still_fail_later(self):
        arm = self.rows[48]["outcomes"]["stable"]["arms"]["rollback"]
        self.assertTrue(arm["decision"].startswith("SHADOW"))
        self.assertEqual((arm["audit_errors"], arm["errors"]), (0, 8))


if __name__ == "__main__":
    unittest.main()
