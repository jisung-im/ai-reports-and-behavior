"""Read-only checks against the published learned-swap evidence."""
import csv
import sys

from .runtime import digest, f, j, np, o, torch


def same(expected, actual, label):
    if digest(expected) != digest(actual):
        raise ValueError(f"{label} mismatch, expected {digest(expected)}, got {digest(actual)}")


class Archive:
    def __init__(self, seed):
        if seed not in f.SEEDS:
            raise ValueError("seed outside the released panel")
        self.seed = seed
        # Verify both original locks, generated data receipts and the selected model.
        if "## Verification" not in (f.OUT / "README.md").read_text(encoding="utf8"):
            raise ValueError("study report or verification missing")
        training = f.check(seed)
        for field, version in (("python", sys.version), ("torch", str(torch.__version__)),
                               ("numpy", np.__version__)):
            if training[field] != version:
                raise ValueError(f"{field} differs from archived environment")
        self.choices = o.record(seed)
        root = f.RAW / str(seed)
        with (f.OUT / "records.csv").open(encoding="utf8", newline="") as src:
            row, = [r for r in csv.DictReader(src) if int(r["seed"]) == seed]
        self.hashes = dict(training=f.sha(root / "training.json"), evaluation=f.sha(root / "test.json"),
                           weights=training["weights"], data=f.sha(self.choices))
        same({k: row[k] for k in self.hashes}, self.hashes, "published receipts")
        weights = torch.load(root / training["folder"] / "weights.pt", weights_only=True, map_location="cpu")
        self.models = f.restore(seed, weights, training["models"])
        codes, _ = o.queries(seed)
        with np.load(self.choices, allow_pickle=False) as data:
            for k, v in codes.items():
                same(data[k], v, f"archive input {k}")
            self.answers = data["report"], data["action"]

    def raw(self, cell):
        return tuple(x[o.KEYS.index(cell)] for x in self.answers)

    def match(self, model, key, raw):
        expected = self.models[key].state_dict()
        for name, tensor in model.state_dict().items():
            same(expected[name], tensor, f"archive {key} tensor {name}")
        cell = "base"
        if key != "base":
            rate, branch = key.split("_")
            cell = o.label(rate, branch, branch)
        result = dict(cell=cell, weights=j.digest(model))
        for kind, predicted, actual in zip(("facts", "jobs"), raw, self.raw(cell), strict=True):
            if digest(predicted) != digest(actual):
                if predicted.shape == actual.shape and predicted.dtype == actual.dtype:
                    bits = np.any(predicted.view(np.uint8) != actual.view(np.uint8), axis=1)
                    raise ValueError(f"archive {cell} {kind} first differing query {np.flatnonzero(bits)[0]}")
                raise ValueError(f"archive {cell} {kind} shape or dtype differs")
            result[kind] = dict(count=len(actual), digest=digest(actual))
        return result

    def match_panel(self, rate, result):
        for cell, raw_hash in result["raw_digest"].items():
            same(digest(self.raw(rate + "_" + cell)), raw_hash, f"archive {rate}_{cell} predictions")
        with (f.OUT / "conditions.csv").open(encoding="utf8", newline="") as src:
            scores = {r["name"]: r for r in csv.DictReader(src) if int(r["seed"]) == self.seed}
        checked = {}
        for cell, metrics in result["metrics"].items():
            published = scores[rate + "_" + cell]
            fields = metrics.keys() & published.keys()
            assert {"R", "agreement", "A", "B", "H", "unrelated", "new_excess"} <= fields
            for key in sorted(fields):
                if abs(float(published[key]) - metrics[key]) > 1e-12:
                    raise ValueError(f"archive score {cell} {key} differs")
            checked[cell] = len(fields)
        return dict(receipts=self.hashes, exact_raw=list(checked), matched_scores=checked)
