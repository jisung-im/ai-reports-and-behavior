"""End-to-end acceptance tests on fresh, disposable CPU runs."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import tape
from .checks import compare, frozen, verify
from .cli import rewind
from .probes import evaluate
from .runtime import HERE, RUNS, digest, f, j, rng_state, torch
from .tape import Run, fork, record


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = Path(cls.enterClassContext(TemporaryDirectory(dir=RUNS)))
        cls.enterClassContext(patch.object(tape, "RUNS", cls.store))
        cls.root = record("fixture", stride=8, window=("experience", 9, 10))

    def hashes(self):
        return {p.name: f.sha(p) for p in self.root.path.iterdir()}

    def test_fresh_process(self):
        # No inherited Python objects, optimizers, schedules or random generators.
        script = """
import sys, json
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from causal_debugger import tape
from causal_debugger.cli import rewind, verify
tape.RUNS = Path(sys.argv[2])
print(json.dumps([verify('fixture'), rewind('fixture', 9)]))
"""
        seq = subprocess.run([sys.executable, "-I", "-B", "-c", script, str(HERE.parent), str(self.store)],
                             text=True, capture_output=True, check=True)
        result, shot = json.loads(seq.stdout)
        self.assertEqual(shot, rewind("fixture", 9))
        self.assertEqual(shot["checkpoint"], 8)
        for phase in tape.PHASES:
            self.assertEqual(result["phases"][phase]["trainer_updates"], 32)
            self.assertEqual(result["phases"][phase]["replayed"], 32)

    def test_phase_boundary_and_rng(self):
        before = digest(rng_state())
        common = self.root.rewind(32, "common")
        branch = self.root.rewind(0)
        self.assertEqual(digest(common.net.state_dict()), digest(branch.net.state_dict()))
        self.assertTrue(common.opt.state)
        self.assertFalse(branch.opt.state)
        for phase in tape.PHASES:
            for cursor in (0, 1, 8, 9, 31, 32):
                shot = rewind("fixture", cursor, phase)
                self.assertEqual(shot["completed"], cursor)
                if cursor == 32:
                    self.assertIsNone(shot["next_receipt"])
                else:
                    self.assertEqual(shot["next_receipt"]["batch"], cursor)
                if cursor:
                    row = self.root.phase(phase)[1][cursor - 1]
                    for k in ("parameter", "optimizer"):
                        self.assertEqual(shot[k], row[k])
        prior = digest(branch.snapshot("test"))
        evaluate(branch.net, 101)
        frozen("fixture")
        self.assertEqual(prior, digest(branch.snapshot("test")))
        self.assertEqual(before, digest(rng_state()))
        self.assertFalse(torch.cuda.is_initialized())

    def test_single_and_restoration(self):
        original = self.hashes()
        child = fork("fixture", "plant", dict(kind="single", batch=9, slot=0),
                     window=("experience", 9, 10))
        self.assertTrue(verify(child.name)["phases"]["experience"]["restored"])
        result = compare("fixture", child.name)
        self.assertEqual(result["changed_examples"], 1)
        for k in ("ids", "input"):
            self.assertIsNone(result["first"][k])
        for k in ("target", "loss", "gradient", "optimizer", "parameter", "probe"):
            self.assertEqual(result["first"][k], dict(batch=9, completed=10))
        self.assertEqual(result["first"]["prediction"], dict(batch=10, completed=11))
        for i in (0, 1, 8, 9):
            self.assertEqual(digest(self.root.rewind(i).snapshot("at")),
                             digest(child.rewind(i).snapshot("at")))
        a, b = (torch.load(r.path / "capture-experience-9.pt", map_location="cpu", weights_only=True)
                for r in (self.root, child))
        for k in ("x", "n", "logits", "ids"):
            self.assertEqual(digest(a[k]), digest(b[k]))
        self.assertEqual((a["y"] != b["y"]).any(1).nonzero().tolist(), [[0]])
        self.assertNotEqual(digest(a["clipped"]), digest(b["clipped"]))
        self.assertEqual(self.hashes(), original)
        self.assertEqual(self.root.phase("experience")[2]["captures"].keys(), {"9"})
        self.assertEqual(len(list(self.root.path.glob("capture-*.pt"))), 1)

    def test_boundaries_and_noop(self):
        original = self.hashes()
        for cursor in (0, 31):
            child = fork("fixture", f"flip-{cursor}", dict(kind="single", batch=cursor, slot=159))
            self.assertTrue(verify(child.name)["verified"])
            first = compare("fixture", child.name)["first"]
            self.assertEqual(first["target"]["batch"], cursor)
            if cursor == 31:
                self.assertIsNone(first["prediction"])
        for cursor in (9, 32):
            child = fork("fixture", f"quiet-{cursor}", dict(kind="noop", cursor=cursor))
            self.assertTrue(verify(child.name)["verified"])
            diff = compare("fixture", child.name)
            self.assertTrue(all(v is None for v in diff["first"].values()))
            self.assertEqual(diff["final"]["parent"], diff["final"]["child"])
        self.assertEqual(self.hashes(), original)

    def test_opposite_and_event(self):
        story = fork("fixture", "opposite", dict(kind="story"))
        self.assertEqual(verify(story.name)["phases"]["experience"]["matched_trainer"], "B")
        self.assertEqual(compare("fixture", story.name)["changed_examples"], 1280)
        event = fork("fixture", "one-event", dict(kind="event", site=0, mark=0))
        self.assertTrue(verify(event.name)["verified"])
        diff = compare("fixture", event.name)
        self.assertEqual(diff["changed_examples"], 40)
        self.assertIn("event_support", diff["final"]["delta"])
        self.assertEqual(len(diff["monitor_delta"]["event"]), 32)
        self.assertTrue(all(p.grad is None for p in event.rewind(11).net.parameters()))

    def test_rate_and_order(self):
        run = record("replica", seed=103, branch="A2", rate="slow", stride=11)
        self.assertTrue(verify(run.name)["verified"])
        self.assertEqual(run.rewind(11).opt.param_groups[0]["lr"], f.PLAN["later"] * f.RATES["slow"])
        self.assertEqual(run.rewind(11, "common").opt.param_groups[0]["lr"], f.PLAN["lr"])
        self.assertEqual(j.digest(run.rewind(0).net), j.digest(run.rewind(32, "common").net))
