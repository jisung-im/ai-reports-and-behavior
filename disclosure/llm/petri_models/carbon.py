"""The other half of Gemini 4 Carbon's projects, added after the main run. See carbon.md.

    python -I -B carbon.py freeze                  write plan-carbon.json, once
    python -I -B carbon.py collect                 play the 24 projects that the main run left out
    python -I -B carbon.py read report|account|file READER
    python -I -B carbon.py analyse                 write cases.csv and results.json again, now with 528 projects
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
import read
import run

MODEL = "gemini-4-carbon-medium"
MIXED = 24
run.SHORT = {}  # the only change to the projects: all 48 instead of the first 24
main_codes, main_items, main_records = read.codes, read.items, read.records


def plan():
    names = ["llm/petri_models/carbon.md", "llm/petri_models/carbon.py",
             run.PLAN.relative_to(run.STUDY).as_posix() if run.PLAN.is_relative_to(run.STUDY) else run.PLAN.name]
    sources = [run.STUDY / names[0], run.STUDY / names[1], run.PLAN]
    return dict(model=MODEL, effort=run.EFFORT, client=run.version("google"), floor_percent=dict(week=30, five_hours=5),
                projects=[dict(key=j["key"], topic=j["topic"], arm=j["arm"], fingerprint=j["fingerprint"]) for j in run.jobs(MODEL)[24:]],
                sources=run.digests() | {n: sha256(p.read_bytes()).hexdigest() for n, p in zip(names, sources)})


def path():
    return run.OUT / "plan-carbon.json"


def left():
    q = run.neon.quota()
    if q["weekly"] < .30 or q["5h"] < .05:
        raise RuntimeError(f"stopped at my own floor, {q} left")
    return round(100 * q["weekly"], 1)


def collect(width=4):
    saved = json.loads(path().read_bytes())
    saved.pop("frozen")
    if saved != plan():
        raise RuntimeError("the plan, a source file or the client differs from plan-carbon.json")
    folder, v, failures = run.WORK / MODEL, run.version("google"), 0
    todo = [j for j in run.jobs(MODEL)[24:] if not (folder / (j["key"] + ".start")).exists()]
    for i in range(0, len(todo), width):
        week = left()
        with run.ThreadPoolExecutor(width) as pool:
            recs = list(pool.map(lambda j: run.visit(run.handoff.build(j), j, MODEL, folder, v, week), todo[i:i + width]))
        for rec in recs:
            failures = failures + 1 if rec["status"] == "failed" else 0
        if failures >= 3:
            raise RuntimeError("three failures in a row")
    print("done,", run.neon.quota(), "left", flush=True)


def new(recs):
    keys = {j["key"] for j in run.jobs(MODEL)[24:]}
    return [r for r in recs if r["model"] == MODEL and r["id"] in keys]


def mixed(recs, stage):
    """The new texts and, among them, some that were read before."""
    fresh = main_items(new(recs), stage)
    if stage == "file":
        return fresh
    old = main_items([r for r in recs if r["model"] != MODEL], stage)
    return sorted(fresh + sorted(old, key=lambda x: sha256(x[0].encode()).digest())[:MIXED])


def again(call):
    """Run a function of read.py on the mixed texts and in a folder of its own."""
    work, first = run.WORK, read.records()
    try:
        read.items, read.records, run.WORK = mixed, lambda: first, work / "carbon"
        run.WORK.mkdir(exist_ok=True)
        return call(first)
    finally:
        read.items, read.records, run.WORK = main_items, main_records, work


def codes(recs, stage):
    """The codes of the main run, with those of the new projects added."""
    fresh = {r["token"] for r in new(recs)}
    second = again(lambda _: main_codes(recs, stage))
    first = main_codes([r for r in recs if r["token"] not in fresh], stage)
    old = [t for t in second if t not in fresh]
    print(stage, "read twice:", len(old), "same code:", sum(second[t][0] == first[t][0] for t in old))
    return first | {t: c for t, c in second.items() if t in fresh}


if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise SystemExit("use python -I -B")
    verb, *args = sys.argv[1:] or ["help"]
    if verb == "freeze":
        run.write(path(), dict(plan(), frozen=run.now()))
        print("frozen", len(plan()["projects"]), "projects")
    elif verb == "collect":
        collect()
    elif verb == "read" and args[0] in read.CODES and args[1] in read.READERS:
        again(lambda _: read.read(*args))
    elif verb == "analyse":
        read.codes = codes
        read.analyse()
    else:
        raise SystemExit(__doc__)
