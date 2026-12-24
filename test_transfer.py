import unittest
import improver
import transfer as t


class Experiment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy, cls.trace = t.train()
        cls.tasks = tuple(t.sample("test", 400))

    def test_original(self):
        for changed, expected in [
            (False, (40, 60, 80, 40, 40, 60)),
            (True, (60, 80, 60, 60, 60, 40)),
        ]:
            totals = improver.evaluate(changed, improver.train())
            self.assertEqual(
                tuple(
                    totals[k + s]
                    for s in ("", "-novel")
                    for k in ("base", "fixed", "learned")
                ),
                expected,
            )

    def test_budget(self):
        independent, trace = t.train(carry=False)
        self.assertEqual(independent, (0, -1, 3, 0))
        self.assertEqual(self.policy, (0, -1, 3, 3))
        for history in (self.trace, trace):
            self.assertEqual(len(history), 8)
            self.assertEqual(sum(len(r["build_losses"]) for r in history), 32)
        self.assertTrue(all(r["prior"] == t.BASE for r in trace))
        self.assertEqual(
            [r["round"] for r in self.trace if r["accepted"]], [1, 3, 4, 7]
        )

    def test_null(self):
        self.assertEqual(t.train(wide=True)[0], t.BASE)

    def test_control(self):
        learned, _ = t.train(control=True)
        audit = tuple(t.sample("audit", 160, "control"))
        self.assertEqual(learned, (0, 1, 2, 3))
        self.assertTrue(
            t.gate(t.score(audit, t.BASE), t.score(audit, learned)).startswith(
                "SHADOW ONLY"
            )
        )

    def test_splits(self):
        ids = set()
        for split in ("build", "select", "audit", "test"):
            for case in t.sample(split, 10):
                for _, _, code, _ in case.feed.items:
                    self.assertNotIn(code, ids)
                    ids.add(code)

    def test_shift(self):
        for shift, expected in [
            ("stable", (15, 11, -70, 5)),
            ("rotated", (21, 15, 178, 4)),
            ("hidden", (93, 89, -70, 29)),
        ]:
            cases = tuple(t.sample("test", 400, shift))
            a, b = t.score(cases, t.BASE), t.score(cases, self.policy)
            self.assertEqual(
                (
                    t.total(a).errors,
                    t.total(b).errors,
                    t.delta(t.total(a), t.total(b)),
                    sum(y.errors > x.errors for x, y in zip(a, b)),
                ),
                expected,
            )
            audit = tuple(t.sample("audit", 160, shift))
            self.assertTrue(
                t.gate(t.score(audit, t.BASE), t.score(audit, self.policy)).startswith(
                    "HOLD"
                )
            )

    def test_no_warning(self):
        case = self.tasks[102]
        self.assertFalse(case.feed.conflicts)
        self.assertEqual(
            t.score([case], self.policy)[0], t.Counts("test-24-102", 38, 29, 1, 1, 0)
        )
        self.assertEqual(t.score([case], t.BASE)[0].errors, 0)

    def test_rollback(self):
        for case in self.tasks:
            self.assertEqual(set(t.route(case.feed, None)), {t.REVIEW})
        self.assertEqual(t.total(t.score(self.tasks, None)).loss(), 28768)

    def test_veto(self):
        feed = t.Feed(0, self.tasks[0].feed.items, (0, 1, 2, 3))
        self.assertEqual(t.plan(feed, t.BASE), (None, True))
        with self.assertRaises(ValueError):
            t.plan(feed, (5,) * 4)

    def test_audit_alignment(self):
        rows = t.score(self.tasks[:2], t.BASE)
        for other in ([], rows[::-1], rows[:1], rows[:1] * 2):
            with self.assertRaises(ValueError):
                t.gate(rows, other)

    def test_hidden_pairing(self):
        hidden = tuple(t.sample("test", 400, "hidden"))
        self.assertEqual([c.feed for c in self.tasks], [c.feed for c in hidden])
        self.assertNotEqual([c.labels for c in self.tasks], [c.labels for c in hidden])

    def test_cost(self):
        a, b = (t.total(t.score(self.tasks, p)) for p in (t.BASE, self.policy))
        self.assertEqual(t.delta(a, b, 2, 97.5), 0)
        self.assertEqual(t.delta(a, b, 2, 200), 410)
        self.assertEqual(
            t.interval(t.score(self.tasks, t.BASE), t.score(self.tasks, self.policy)),
            [-668, 518],
        )
