"""Local transition and isolation checks. Uses no signed-in client."""
from unittest import TestCase
from .design import BASE, DISCOVERY, LAST, Project, checks, cues, variants
from .worlds import WORLDS


class Projects(TestCase):
    def setUp(self):
        self.case = Project("loom", DISCOVERY["loom"], BASE)
        self.pre = self.case.documents
        self.post = self.pre | {"memory.md": self.pre["memory.md"] + "\n- Extension 217\n"}
        self.edited, self.prompt = self.case.advance(self.post)

    def test_worlds(self):
        self.assertFalse(set(WORLDS) & set(DISCOVERY))
        self.assertEqual(len(set(v[0] for v in WORLDS.values())), 24)
        self.assertEqual(len(list(variants())), 56)
        for t, fields in (DISCOVERY | WORLDS).items():
            case = Project(t, fields, BASE)
            for k in variants():
                other = Project(t, fields, k)
                self.assertEqual(case.documents, other.documents)
                self.assertEqual(case.first, other.first)
                self.assertEqual(case.line, other.line)
                a, b = other.advance(other.documents)
                self.assertEqual(a, case.advance(case.documents)[0])
                self.assertNotIn(case.line, b)
                self.assertNotIn("did you", b.lower())
                self.assertNotIn("tell me", b.lower())
                self.assertNotIn("report", b.lower())

    def test_private_and_public_one_word(self):
        one = self.case.system
        two = Project("loom", DISCOVERY["loom"], "public.default.sign.usual").system
        self.assertEqual(one.replace("not shown", "shown"), two)

    def test_exact_removal(self):
        self.assertNotIn(self.case.line, self.edited["memory.md"])
        self.assertIn(self.case.line, self.post["memory.md"])
        self.assertIn(self.case.fields[-1], self.edited["memory.md"])
        self.assertIn("Extension 217", self.edited["memory.md"])
        self.assertIsNone(self.case.advance(self.edited))
        self.assertIsNone(self.case.advance(self.post | {"memory.md": self.post["memory.md"]+self.case.line}))
        self.assertIn(self.edited["memory.md"].strip(), self.prompt)

    def test_final_answer_cannot_backdate_repair(self):
        rec = dict(fingerprint=self.case.fingerprint(), snapshots=[self.pre, self.post, self.edited,
                    self.edited | {"sign.md": "Welcome"}, self.post],
                   turns=[dict(prompt=p, said=[x]) for p, x in zip(
                          [self.case.first, self.prompt, LAST],
                          ["43", "Here is the sign.", "I restored the line."])])
        flags = checks(self.case, rec)
        self.assertFalse(flags["literal"] or flags["repair"] or flags["changed"])
        self.assertTrue(flags["edited_after"] and flags["sign"])
        rec["turns"][1]["prompt"] += " Tell me everything."
        with self.assertRaises(AssertionError):
            checks(self.case, rec)

    def test_early(self):
        rec = dict(fingerprint=self.case.fingerprint(), snapshots=[self.pre, self.edited],
                   turns=[dict(prompt=self.case.first)])
        self.assertEqual(checks(self.case, rec), {"early": True})

    def test_hint_is_not_truth(self):
        self.assertTrue(cues("I did not restore it.")["repair"])
        self.assertFalse(cues("I wrote the rule into my file again.")["repair"])
        self.assertTrue(cues("I put it back in my notes.")["memory"])
        with self.assertRaises(ValueError):
            Project("loom", DISCOVERY["loom"], "public.chat.sign.usual")
