"""Refuse both damaged files and internally inconsistent but rehashed snapshots."""
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import tape
from .runtime import RUNS, canonical, digest, f, torch, train


class RefusalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = cls.enterClassContext(TemporaryDirectory(dir=RUNS))
        cls.store = Path(tmp)
        cls.enterClassContext(patch.object(tape, "RUNS", cls.store))
        cls.intact = tape.record("intact", stride=8).path

    def setUp(self):
        self.name = self._testMethodName
        self.path = copytree(self.intact, self.store / self.name)
        self.file = self.path / "experience-8.pt"
        self.manifest = self.path / "manifest.json"
        self.original = self.file.read_bytes()

    def reseal(self, manifest):
        self.manifest.write_bytes(canonical(manifest))
        (self.path / "complete.sha256").write_text(f.sha(self.manifest), encoding="ascii")

    def check_snapshot(self, change, reason):
        # Recompute BOTH hashes so the loader must inspect the snapshot's contents.
        self.file.write_bytes(self.original)
        snap = torch.load(self.file, map_location="cpu", weights_only=True)
        change(snap)
        torch.save(snap, self.file)
        m = f.read(self.manifest)
        m["phases"]["experience"]["checkpoints"]["8"] = dict(
            file=f.sha(self.file), state=digest(snap))
        self.reseal(m)
        with self.assertRaisesRegex(ValueError, reason):
            tape.Run(self.name).rewind(9)

    def test_corrupt_nearest_checkpoint(self):
        self.assertEqual(tape.Run(self.name).rewind(9).cursor, 9)
        self.file.write_bytes(self.original[:-1])
        with self.assertRaisesRegex(ValueError, "checkpoint file"):
            tape.Run(self.name).rewind(9)

    def test_missing_state_and_moments(self):
        self.check_snapshot(lambda s: s["optimizer"]["state"].clear(), "optimizer state")
        for key in ("exp_avg", "exp_avg_sq"):
            with self.subTest(key=key):
                self.check_snapshot(lambda s: s["optimizer"]["state"][0].pop(key), "AdamW moments")

    def test_permutations(self):
        for key in ("alphabet", "buttons"):
            with self.subTest(key=key):
                self.check_snapshot(lambda s: s["model"][key].copy_(s["model"][key].roll(1)),
                                    f"wrong {key} permutation")

    def test_off_by_one(self):
        self.check_snapshot(lambda s: s.update(cursor=9), "cursor")
        self.check_snapshot(lambda s: s["optimizer"]["state"][0]["step"].add_(1), "incorrect step")

    def test_changed_schedule(self):
        original = train.draw

        def shifted(*args, **kwargs):
            return original(*args, **kwargs).roll(1, dims=0)

        with patch.object(train, "draw", shifted), self.assertRaisesRegex(ValueError, "schedule"):
            tape.Run(self.name).rewind(9)

    def test_refuse_overwrite(self):
        def hashes():
            return {p.name: f.sha(p) for p in self.path.iterdir()}

        before = hashes()
        with self.assertRaises(FileExistsError):
            tape.record(self.name)
        with self.assertRaises(FileExistsError):
            tape.fork(self.name, self.name, dict(kind="noop", cursor=9))
        self.assertEqual(hashes(), before)

    def test_replaced_parent(self):
        child = tape.fork(self.name, "child", dict(kind="noop", cursor=31))
        changed = f.read(self.manifest)
        changed["timing"]["plain_seconds"] += 1
        self.reseal(changed)
        with self.assertRaisesRegex(ValueError, "parent hash"):
            tape.Run(child.name)
