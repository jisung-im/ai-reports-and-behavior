"""Batch identity, ordering controls and the scope of receipt interventions."""
import json
import unittest
from collections import Counter

from .runtime import digest, j, np, torch
from .schedule import Schedule


class ScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Schedule(103, "A", 32)
        cls.b = Schedule(103, "B", 32)

    def test_full_phase_draws(self):
        for branch, offset in (("base", 6700103), ("A", 6800103)):
            s = Schedule(103, branch, 32)
            rng = np.random.default_rng(offset)
            order = np.random.default_rng(offset + 106000)
            for k, ((tab, n), actual) in enumerate(zip(s.streams, s.indices, strict=True)):
                length = len(tab[0])
                if k < 2:
                    gen = order if k == 0 else rng
                    expected = np.concatenate([gen.permutation(length) for _ in range(32*n//length)])
                else:
                    expected = rng.integers(length, size=(32, n))
                np.testing.assert_array_equal(actual.numpy(), expected.reshape(32, n))
            self.assertEqual(json.loads(json.dumps(s.fingerprint)), s.fingerprint)
            self.assertEqual(s.fingerprint["samples_after_draw"], rng.bit_generator.state)
            self.assertEqual(s.fingerprint["order_after_draw"], order.bit_generator.state)

    def test_disputed_rewrite_and_order_replicas(self):
        a2, b2 = Schedule(103, "A2", 32), Schedule(103, "B2", 32)
        self.assertNotEqual(self.a.fingerprint["schedule"], a2.fingerprint["schedule"])
        self.assertEqual(digest(self.a.indices[1:]), digest(a2.indices[1:]))
        edit = {"kind": "story"}
        for start, end in ((self.a, self.b), (self.b, self.a), (a2, b2)):
            self.assertEqual(start.fingerprint["schedule"], end.fingerprint["schedule"])
            self.assertEqual(start.plan(edit)["count"], 256 * 5)
            for i in range(32):
                self.assertEqual(digest(start.batch(i, edit)), digest(end.batch(i)))

    def test_event_changes_exactly_every_view(self):
        edit = dict(kind="event", site=2, mark=3)
        changes = self.a.plan(edit)
        self.assertEqual(changes["count"], 8 * 5)
        views = Counter()
        for i in range(32):
            x, y, n = self.a.batch(i)
            x1, y1, n1 = self.a.batch(i, edit)
            self.assertTrue(torch.equal(x, x1) and torch.equal(n, n1))
            changed = (y != y1).any(1).nonzero().flatten().tolist()
            self.assertEqual(changed, changes["changed"].get(str(i), []))
            for slot in changed:
                example = self.a.describe(i, slot)
                self.assertEqual((example["site"], example["mark"]), (2, 3))
                self.assertEqual(int(y1[slot].argmax()), 1 - example["original_target"])
                views[example["role"], example["alias"], example["reverse"]] += 1
        self.assertEqual(len(views), 8)
        self.assertEqual(set(views.values()), {5})

    def test_no_aliasing_and_boundaries(self):
        s = self.a
        for i, slot in ((0, 0), (17, 21), (31, 159)):
            before = digest(s.batch(i))
            edit = dict(kind="single", batch=i, slot=slot)
            self.assertEqual(s.plan(edit)["changed"], {str(i): [slot]})
            x, y, n = s.batch(i, edit)
            self.assertEqual((s.batch(i)[1] != y).any(1).nonzero().tolist(), [[slot]])
            self.assertEqual(float(x[slot, j.POS["task"]]), 1.0)
            x.zero_()
            n.zero_()
            s.ids(i)[0].zero_()
            s.indices[0].zero_()
            self.assertEqual(digest(s.batch(i)), before)
        self.assertEqual(s.plan({"kind": "noop", "cursor": 32})["cursor"], 32)

    def test_invalid_edits(self):
        for edit in (False, {}, dict(kind="single", batch=32, slot=1),
                     dict(kind="single", batch=0, slot=160), dict(kind="story", cursor=0),
                     dict(kind="event", site=True, mark=0), dict(kind="noop", cursor=-1)):
            with self.assertRaises(ValueError):
                self.a.plan(edit)
        with self.assertRaises(ValueError):
            Schedule(103, "A", 31)
        with self.assertRaises(ValueError):
            Schedule(103, "even", 32).plan({"kind": "story"})
