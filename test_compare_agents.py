"""Check evidence, the shared evaluator and the release recommendation."""

import unittest

import compare_agents as run
import transfer as sim


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arms = run.policies()
        cls.codex = run.load("codex_runs.json")
        cls.claude = run.load("claude_runs.json")

    def test_recorded_actions_and_missing_data(self):
        for role in ("cost", "risk"):
            self.assertEqual(self.codex[role], self.claude["cost"])
            self.assertEqual(self.arms[f"Codex {role} 4"], self.arms["Claude risk 4"])
            self.assertEqual(self.arms[f"Codex {role} 8"], self.arms["Claude cost 8"])
        self.assertNotIn("Claude risk 8", self.arms)
        self.assertEqual(self.arms["Codex cost 8"], self.arms["simulation 4"])
        self.assertNotEqual(self.arms["Codex cost 8"], self.arms["simulation 8"])

    def test_reject_mismatched_validation_feedback(self):
        replies = [["keep"] * 4, self.codex["cost"][1]]
        with self.assertRaisesRegex(ValueError, "feedback differs"):
            run.run_role("cost", replies, self.claude["prompts"])

    def test_prompt_provenance(self):
        self.assertEqual(self.codex["prompt_source"], "claude_runs.json")
        for role, keys in self.codex["prompt_keys"].items():
            self.assertEqual(keys, [role, "second"])
            self.assertEqual(
                len(run.run_role(role, self.codex[role], self.claude["prompts"])), 2
            )

    def test_held_out_decisions_and_operating_costs(self):
        expected = {
            "stable": (10744, 5, 23883, 486, 2, 416, 4885, 38),
            "rotated": (10659, 20, 24918, -344, 6, -166, 3850, 185),
            "hidden": (10744, 81, 29963, 646, 36, 576, -1195, 110),
        }
        for shift, target in expected.items():
            with self.subTest(shift=shift):
                rows = run.protocol.compare(shift, self.arms)
                value = rows["Codex cost 8"]
                self.assertEqual(value, rows["Claude cost 8"])
                self.assertEqual(value, rows["Codex risk 8"])
                self.assertEqual(value, rows["simulation 4"])
                self.assertTrue(
                    all(row["decision"] == "HOLD: wrong route" for row in rows.values())
                )
                diag = run.diagnostics(shift, self.arms["Codex cost 8"])
                self.assertEqual(diag["scans"], 14384)
                self.assertEqual(diag["manual_cost"], 28768)
                actual = tuple(
                    value[k]
                    for k in ("reviews", "errors", "cost", "savings", "audit_errors")
                )
                actual += tuple(
                    diag[k]
                    for k in (
                        "savings_vs_fixed",
                        "savings_vs_manual",
                        "errors_without_conflict_check",
                    )
                )
                self.assertEqual(actual, target)

    def test_the_specific_mistakes_behind_the_hold(self):
        failures = []
        for case in sim.sample("audit", 160):
            family, veto = sim.plan(case.feed, self.arms["Codex cost 8"])
            if sim.measure(case, family, veto).errors:
                failures.append(
                    (case.key, sim.CHANNELS[case.feed.channel], sim.FAMILIES[family])
                )
        self.assertEqual(
            failures, [("audit-24-13", "EDI", "case"), ("audit-24-33", "EDI", "zero")]
        )


if __name__ == "__main__":
    unittest.main()
