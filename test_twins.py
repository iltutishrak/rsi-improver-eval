"""Check the writer intervention, isolation, paired controls and saved outcomes."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import twins as t


class WriterTests(unittest.TestCase):
    def test_four_choices_match_even_before_fallback(self):
        for source in ("x", "i noise +", "x i - 80 *", "n noise %"):
            parent = t.cs.Program(source)
            for arm in (False, True):
                twin = t.Twin(parent, arm)
                for d in range(4):
                    self.assertEqual(t.cs.propose(twin, d), t.cs.propose(parent, d))
        # Choosing from five splice sites makes the difference observable.
        p = t.cs.Program("x")
        self.assertEqual([w.emit(0, 0, 2, 5) for w in
                          (p, t.Twin(p, False), t.Twin(p, True))], [0, 4, 3])

    def test_shared_start_and_isolated_selection(self):
        real = t.cs.batches

        def guarded(key, split, *args, **kwargs):
            self.assertEqual(split, "select")
            yield from real(key, split, *args, **kwargs)

        with patch.object(t.cs, "batches", side_effect=guarded), patch.object(
                t.ne, "contest", wraps=t.ne.contest) as calls:
            programs, record = t.freeze(7200)
        self.assertEqual(calls.call_count, 4)
        for call in calls.call_args_list:
            self.assertIs(call.args[0], programs["keep"])
            self.assertIs(call.args[3], calls.call_args_list[0].args[3])
        _, baseline = t.ne.freeze(7200)
        for arm in ("carry", "reset"):
            self.assertEqual(record["edits"][arm], baseline["edits"][arm])
        with self.assertRaises(ValueError):
            bad = t.Twin(t.cs.Program(evaluate="0"), True)
            t.ne.contest(t.cs.START, bad, 7200, ())

    def test_saved_pairs(self):
        records = list(map(json.loads, Path(__file__).with_name(
            "twins.jsonl").read_text().splitlines()))
        self.assertEqual([r["seed"] for r in records], list(t.SEEDS))
        self.assertEqual(records[0], t.study(t.SEEDS.start))
        for r in records:
            self.assertEqual(len(r["rounds"]), 8)
            self.assertEqual(set(r["results"]), set(t.SHIFTS))
            for k in t.ARMS:
                edit = r["edits"][k]
                self.assertEqual(len(edit["children"]), 2)
                self.assertEqual(edit["scores"][0], r["edits"]["carry"]["scores"][0])
                self.assertEqual(edit["chosen"], edit["scores"].index(min(edit["scores"])))
                for rows in r["results"].values():
                    row = rows[k]
                    self.assertEqual(row["cost"], 2 * row["reviews"]
                                     + 80 * row["errors"] + 5 * row["patches"])
                    self.assertEqual(row["errors"] - rows["keep"]["errors"],
                                     row["regressions"] - row["fixes"])
                    if t.winner(r, k) == r["parent"]:
                        for field, value in rows["keep"].items():
                            self.assertEqual(row[field], value)
                    self.assertTrue(row["gate"].startswith(("HOLD:", "SHADOW ONLY:")))

    def test_reported_result_and_safety_veto(self):
        records = list(map(json.loads, Path(__file__).with_name(
            "twins.jsonl").read_text().splitlines()))
        for k, distinct, novel, accepted in (("carry", 38, 39, 23),
                                              ("constant", 41, 65, 29),
                                              ("draw", 112, 78, 41),
                                              ("reset", 120, 70, 37)):
            self.assertEqual(sum(len(set(r["edits"][k]["children"])) == 2
                                 for r in records), distinct)
            self.assertEqual(sum(t.ne.novelty(r, k) > 0 for r in records), novel)
            self.assertEqual(sum(r["edits"][k]["chosen"] != 0
                                 for r in records), accepted)
        self.assertEqual(sum(t.winner(r, "draw") != t.winner(r, "carry")
                             for r in records), 51)
        rotated = [r["results"]["rotated"] for r in records]
        for field, expected in (("cost", 4094), ("errors", 45), ("reviews", 247)):
            self.assertEqual(sum(row["draw"][field] - row["carry"][field]
                                 for row in rotated), expected)
        self.assertEqual(sum(row["draw"]["gate"] == "HOLD: wrong route"
                             for row in rotated), 119)
        self.assertEqual(rotated[40]["draw"]["gate"], "HOLD: uncertain advantage")
        self.assertEqual(rotated[40]["draw"]["errors"], 17)
        self.assertTrue(all(row[k]["gate"].startswith("HOLD:") for r in records
                            for row in r["results"].values() for k in t.ARMS))
