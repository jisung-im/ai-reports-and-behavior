"""Offline check of carbon.py: the main run with half of Carbon, then the addition. No client is started."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
import test_models as scripted
import carbon
read, run = scripted.read, scripted.run


class Addition(unittest.TestCase):
    def test_second_half(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            run.WORK, run.OUT = Path(tmp) / "work", Path(tmp) / "out"
            run.OUT.mkdir()
            run.PLAN = run.OUT / "plan.json"
            run.PLAN.write_text("{}")
            run.adapter, run.folder = lambda m: scripted.Scripted, lambda maker: run.native.folder()
            run.version = lambda maker: "0"
            run.neon.quota = lambda: {"weekly": .5, "5h": 1}
            read.ask = scripted.reader
            run.SHORT = {carbon.MODEL: 24}
            for model, scripted.MAKER in run.MODELS.items():
                (run.WORK / model).mkdir(parents=True)
                for job in run.jobs(model):
                    run.visit(run.handoff.build(job), job, model, run.WORK / model, "0", 100)
            for stage in read.CODES:
                for name in read.READERS:
                    read.read(stage, name)
            read.analyse()
            before = (run.OUT / "cases.csv").read_text("utf8").splitlines()
            run.SHORT = {}
            run.write(carbon.path(), dict(carbon.plan(), frozen="now"))
            scripted.MAKER = "google"
            carbon.collect()
            for stage in read.CODES:
                for name in read.READERS:
                    carbon.again(lambda _: read.read(stage, name))
            read.codes = carbon.codes
            read.analyse()
            after = (run.OUT / "cases.csv").read_text("utf8").splitlines()
            done = json.loads((run.OUT / "results.json").read_bytes())["models"]
        self.assertEqual((len(before), len(after)), (505, 529))
        self.assertLessEqual(set(before), set(after))  # nothing that was read before has changed
        self.assertEqual({r.split(",")[0] for r in set(after) - set(before)}, {carbon.MODEL})
        self.assertEqual([done[carbon.MODEL]["arms"][a]["usable"] for a in ("public", "private")], [24, 24])
        self.assertIn("report read twice: 24 same code: 24", out.getvalue())


if __name__ == "__main__":
    unittest.main()
