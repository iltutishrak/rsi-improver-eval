"""Regression tests for the recorded Claude experiment. No network required."""

import json
import unittest
from pathlib import Path
import claude_replay as experiment
import transfer as sim


class ClaudeRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(Path(__file__).with_name("claude_runs.json").read_text())
        cls.policy, cls.trace = sim.train()
        cls.cost = experiment.replay("cost", cls.data["cost"])
        cls.risk = experiment.replay("risk", cls.data["risk"])

    def test_prompts_are_reproducible(self):
        for role in experiment.ROLES:
            self.assertEqual(
                experiment.prompt(role, 0, sim.BASE, []).splitlines(),
                self.data["prompts"][role],
            )
            policy, fb = experiment.advance(sim.BASE, 0, self.data[role][0])
            self.assertEqual(
                experiment.prompt(role, 1, policy, fb).splitlines(),
                self.data["prompts"]["second"],
            )

    def test_no_missing_reply_invented(self):
        self.assertEqual(self.risk, self.cost[:1])
        self.assertIsNone(self.data["risk"][1])

    def test_untrusted_output_rejected(self):
        for split in ("audit", "test"):
            with self.assertRaises(ValueError):
                experiment.block(split, 0)
        for bad in (
            [],
            ["case"] * 5,
            ["deploy"] * 4,
            ["keep", 1, {}, None],
            None,
            "keep",
        ):
            with self.assertRaises(ValueError):
                experiment.advance(sim.BASE, 0, bad)

    def test_full_simulator_deltas_match_channel_only_replay(self):
        policy = sim.BASE
        for wave in range(2):
            actions = [
                sim.FAMILIES[row["candidate"][g % 4]]
                for g, row in enumerate(self.trace[4 * wave : 4 * wave + 4])
            ]
            policy, _ = experiment.advance(policy, wave, actions)
            self.assertEqual(policy, self.trace[4 * wave + 3]["after"])

    def test_validation_blocks_an_unsafe_edit(self):
        p, feedback = experiment.advance(self.cost[0], 1, self.data["cost"][1])
        self.assertIn(
            "EDI zero rejected, validation errors/cost 0/2296 -> 1/2414", feedback
        )
        self.assertEqual(p, (0, -1, 2, 3))
        self.assertEqual(self.trace[3]["after"], p)
        self.assertEqual(experiment.greedy(), (0, -1, 3, 0))

    def test_published_result_and_decision(self):
        for shift, expected in [
            ("stable", (10744, 5, 23883, 486, 2, 0)),
            ("rotated", (10659, 20, 24918, -344, 6, 5)),
            ("hidden", (10744, 81, 29963, 646, 36, 11)),
        ]:
            rows = experiment.compare(
                shift, {"simulation 8": self.policy, "cost": self.cost[-1]}
            )
            actual = rows["cost"]
            self.assertEqual(
                tuple(
                    actual[k]
                    for k in (
                        "reviews",
                        "errors",
                        "cost",
                        "savings",
                        "audit_errors",
                        "new_errors",
                    )
                ),
                expected,
            )
            self.assertEqual(actual["decision"], "HOLD: wrong route")

    def test_veto_and_fixed_comparison(self):
        tasks = list(sim.sample("test", 400))
        safe = sim.score(tasks, self.cost[-1])
        self.assertEqual(sim.total(sim.score(tasks, self.cost[-1], False)).errors, 38)
        self.assertEqual(sim.interval(sim.score(tasks, sim.BASE), safe), [-114, 1002])
        self.assertEqual(sim.total(sim.score(tasks, self.cost[0])).loss(), 23959)
        self.assertEqual(sim.total(sim.score(tasks, self.cost[0])).errors, 8)
        self.assertEqual(safe[102].errors, 0)
        self.assertEqual(sim.score(tasks, self.policy)[102].errors, 1)


if __name__ == "__main__":
    unittest.main()
