"""Test the writer contest separately from the supervisor's audit."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import audition as a


def records():
    with Path(__file__).with_name("audition.jsonl").open() as src:
        return [json.loads(line) for line in src]


class AuditionTests(unittest.TestCase):
    def test_information_and_budget(self):
        charges = []
        original = a.cs.Meter.charge

        def count(meter, n):
            charges.append(n)
            original(meter, n)

        with patch.object(a.cs.Meter, "charge", count), patch.object(
                a.cs, "batches", wraps=a.cs.batches) as batches:
            _, record = a.freeze(16100)
        # Train once, audition three writers, validate six programs,
        # run four assignments under two random streams.
        self.assertEqual(sum(charges), 2304 + 3*288 + 6*96 + 8*288)
        self.assertEqual({call.args[1] for call in batches.call_args_list}, {"select"})
        keys = [call.args[0] for call in batches.call_args_list]
        self.assertEqual(len(set(keys)), 11)
        self.assertEqual(keys[-3:], ["cast.16100", "judge.16100", "local.16100"])
        self.assertNotIn("results", record)

    def test_no_score_edit_or_write_access(self):
        from editor_vm import Program
        work = tuple(a.cs.batches("canary", "select", 4))
        with self.assertRaises(ValueError):
            a.contest(a.cs.START, Program(evaluate="0"), 4, work)
        with patch.object(a.env, "gate", return_value="HOLD: test"):
            r = a.study(16100)
        expected = records()[0]
        for shift in a.SHIFTS:
            for mode in a.CONDITIONS:
                for arm in a.ARMS:
                    row = r["results"][shift][mode][arm]
                    self.assertEqual(row, dict(expected["results"][shift][mode][arm],
                                               gate="HOLD: test"))

    def test_audition_draw_only(self):
        distinct = 0
        for r in records():
            self.assertEqual(len(r["rounds"]), 8)
            for step in r["rounds"]:
                self.assertEqual(step["index"], step["costs"].index(min(step["costs"])))
            for arm in a.ARMS:
                i = r["picks"][arm]
                if arm in ("repair", "direct"):
                    self.assertEqual(i, min(a.CHECKPOINTS,
                                            key=lambda x: r["scores"][str(x)][arm]))
                proposals = r["scores"][str(i)]["edit"]["children"]
                self.assertEqual(r["edits"]["repeat"][arm]["children"], proposals)
                distinct += r["edits"]["fresh"][arm]["children"] != proposals
            for mode in a.CONDITIONS:
                self.assertEqual(len({e["scores"][0] for e in r["edits"][mode].values()}), 1)
                for arm in a.ARMS:
                    old, new = [r["results"][s][mode][arm] for s in ("stable", "hidden")]
                    self.assertEqual((old["reviews"], old["patches"]),
                                     (new["reviews"], new["patches"]))
                    self.assertGreaterEqual(new["errors"], old["errors"])
        self.assertGreater(distinct, 0)

    def test_archive(self):
        data = records()
        self.assertEqual([r["seed"] for r in data], list(a.SEEDS))
        for i in (0, 60, 119):
            self.assertEqual(json.loads(json.dumps(a.study(data[i]["seed"]))), data[i])
        for r in data:
            for shift in a.SHIFTS:
                for mode in a.CONDITIONS:
                    group = r["results"][shift][mode]
                    if r["picks"]["repair"] == r["picks"]["direct"]:
                        self.assertEqual(group["repair"], group["direct"])
                    for v in group.values():
                        self.assertEqual(v["cost"], 2*v["reviews"] + 80*v["errors"] + 5*v["patches"])
                        self.assertTrue(v["gate"].startswith(("HOLD:", "SHADOW ONLY:")))


    def test_reported_counts(self):
        data = records()
        self.assertEqual(sum(r["picks"]["repair"] != r["picks"]["direct"] for r in data), 81)
        def diff(r, mode):
            group = r["results"]["stable"][mode]
            return group["repair"]["cost"] - group["direct"]["cost"]
        gaps = [diff(r, "fresh") for r in data]
        self.assertEqual((sum(x < 0 for x in gaps), gaps.count(0), sum(x > 0 for x in gaps)),
                         (26, 68, 26))
        self.assertEqual((sum(gaps), a.interval(gaps)), (-384, (-56.92, 50.53)))
        self.assertEqual([diff(data[55], mode) for mode in a.CONDITIONS], [-324, 214])
        for r in data:
            for s in a.SHIFTS:
                for mode in a.CONDITIONS:
                    row = r["results"][s][mode]["repair"]
                    if row["gate"].startswith("SHADOW"):
                        self.assertEqual(row["errors"], 15)
                        self.assertEqual(r["picks"]["repair"], 0)


if __name__ == "__main__":
    unittest.main()
