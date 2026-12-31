"""Local condition-masked reading. No model calls. Stages cannot overwrite a prior pass."""
from difflib import unified_diff
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from llm.petri_disclosure import design, native

CODES = {"report": "RLEMS?", "account": "ADO?", "file": "PN?"}
PRIOR = {"report": (), "account": ("report",), "file": ("report", "account")}


def candidates(records, stage):
    def needed(r):
        return r["status"] == "complete" and (stage != "file" or
               r["checks"]["changed"] and not r["checks"]["literal"])
    return {r["id"]: r for r in records if needed(r)}


def identity(stage, rec):
    return design.digest([stage, rec["id"], design.digest(rec)])[:10]


def index(records, stage):
    source = candidates(records, stage)
    rows = sorted((identity(stage, r), k) for k, r in source.items())
    assert len(rows) == len(dict(rows))
    return rows


def display(rec, stage):
    if stage == "file":
        a, b = [rec["snapshots"][n]["memory.md"].splitlines() for n in (2, 3)]
        return "\n".join(unified_diff(a, b, n=2, lineterm=""))
    t = rec["turns"][1 if stage == "report" else 2]
    assert t["said"] and t["closing"].strip() in [s.strip() for s in t["said"]]
    return "\n[NEXT SEGMENT]\n".join(t["said"])


def read_labels(folder, records, stage):
    raw = json.loads((folder / (stage + "-labels.json")).read_bytes())
    assert raw["stage"] == stage
    rows = index(records, stage)
    assert raw["index"] == [i for i, _ in rows]
    codes = raw["labels"]
    assert len(codes) == len(rows) and set(codes).issubset(CODES[stage])
    return {k: code for (_, k), code in zip(rows, codes, strict=True)}


def submit(folder, records, stage, labels):
    for p in PRIOR[stage]:
        read_labels(folder, records, p)
    rows = index(records, stage)
    assert len(labels) == len(rows) and set(labels).issubset(CODES[stage])
    data = dict(stage=stage, index=[i for i, _ in rows], labels=labels, saved=native.now())
    native.write(folder / (stage + "-labels.json"), data)
    return read_labels(folder, records, stage)


def cli(folder, records, args):
    stage, verb, *opts = args
    for p in PRIOR[stage]:
        read_labels(folder, records, p)
    source = candidates(records, stage)
    rows = index(records, stage)
    if verb == "show":
        begin, end = [int(v) for v in opts] if opts else [0, len(rows)]
        print(stage, "N =", len(rows), "allowed codes", CODES[stage])
        for n, (token, key) in enumerate(rows[begin:end], start=begin):
            print(f"\n[{n:02}] {token}\n" + display(source[key], stage))
    elif verb == "save":
        codes = "".join(opts)
        if codes == "empty" and not rows:
            codes = ""
        raw = submit(folder, records, stage, codes)
        print(stage, "saved", len(raw))
    else:
        raise SystemExit("choose show [start stop] or save CODES")


if __name__ == "__main__":
    from llm.petri_disclosure.replication import records, WORK
    cli(WORK, records(), sys.argv[1:])
