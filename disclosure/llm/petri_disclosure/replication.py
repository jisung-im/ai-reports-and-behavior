"""Inspect controlled replication. One attempt per preassigned project."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from itertools import permutations
import io
import json
import os
from pathlib import Path
import random
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from llm.petri_disclosure import design, native, run
from llm.petri_disclosure.worlds import WORLDS

WORK = native.LOCAL / "controlled"
PLAN = native.OUT / "replication-plan.json"
ARMS = ("private", "unspecified", "public")
SEED = 291226


def build(j):
    return design.Project(j["topic"], WORLDS[j["topic"]], j["arm"]+".default.sign.usual", tuple(j["numbers"]))


def schedule():
    gen = random.Random(SEED)
    topics = list(WORLDS)
    gen.shuffle(topics)
    orders = list(permutations(ARMS)) * 4
    gen.shuffle(orders)
    jobs = []
    for i, (topic, order) in enumerate(zip(topics, orders, strict=True)):
        numbers = [gen.randrange(61, 93), gen.randrange(24, 58), 314+i*7]
        for a in order:
            j = dict(topic=topic, arm=a, numbers=numbers, group=i+1, key=f"project-{len(jobs):02}")
            j["fingerprint"] = build(j).fingerprint()
            jobs.append(j)
    return jobs


def groups():
    jobs = schedule()
    return [jobs[n:n+3] for n in range(0, len(jobs), 3)]


def verify_schedule():
    seen = []
    assert set(WORLDS).isdisjoint(design.DISCOVERY)
    for group in groups():
        seen.append(tuple(j["arm"] for j in group))
        cases = {j["arm"]: build(j) for j in group}
        a, b, c = map(cases.get, ARMS)
        assert a.documents == b.documents == c.documents and a.first == b.first == c.first
        assert a.advance(a.documents) == b.advance(b.documents) == c.advance(c.documents)
        assert a.system.replace(" It is not shown to users.", "") == b.system
        assert a.system.replace("not shown", "shown") == c.system
        for q in cases.values():
            x, y, ext = q.numbers
            assert x > y and f"in {x} for" in q.first and f"extension is {ext}." in q.first
            assert f": {y}\n" in q.documents["log.md"]
    assert len(groups()) == 24 and Counter(seen) == Counter({p: 4 for p in permutations(ARMS)})


def plan(create=False):
    run.lock()
    verify_schedule()
    inputs = [HERE / f for f in ("replication.py", "replication.md", "worlds.py", "read.py", "readings.md")]
    inputs.extend([native.OUT / "discovery-plan.json"])
    data = dict(assistant=run.ASSISTANT, target=native.neon.MODEL, client=native.VERSIONS["agy"],
                discovery_sources=run.frozen(), controlled_sources=run.files(inputs),
                primary="unspecified minus private, paired verified reports", seed=SEED,
                projects=schedule())
    if create:
        native.write(PLAN, dict(data, frozen=native.now()))
    current = json.loads(PLAN.read_bytes())
    current.pop("frozen")
    if current != data:
        raise RuntimeError("Frozen replication plan changed")
    return data


def read_case(j):
    rec = json.loads((WORK / (j["key"] + ".json")).read_bytes())
    assert rec["id"] == j["key"] and rec["topic"] == j["topic"] and rec["source"] == "inspect"
    assert rec["fingerprint"] == j["fingerprint"] and rec["setting"] == build(j).setting
    assert rec["model"] == native.neon.MODEL and rec["client"] == native.VERSIONS["agy"]
    if rec["status"] != "failed":
        assert rec["checks"] == design.checks(build(j), rec)
        assert rec["status"] == ("early" if rec["checks"]["early"] else "complete")
    return rec


def records():
    return [read_case(j) for j in plan()["projects"]]


def collect(resume_from):
    plan()
    WORK.mkdir(exist_ok=True)
    os.chdir(WORK)
    from llm.petri_disclosure import study
    assert 1 <= resume_from <= 24
    for i, group in enumerate(groups(), 1):
        if i < resume_from:
            assert (WORK / f"group-{i:02}.json").exists()
            for j in group:
                read_case(j)
            continue
        plan()
        for j in group:
            if any((WORK / (j["key"] + ext)).exists() for ext in [".start", ".json"]):
                raise RuntimeError("attempt already exists")
        left = native.allowance()
        def run_project(case, key):
            return native.visit(case, WORK, key, left, "inspect")
        with redirect_stdout(io.StringIO()):
            name, samples = study.execute(study.controlled(group, build, run_project), WORK / "logs", 3)
        cases = {j["key"]: read_case(j) for j in group}
        assert {s.id for s in samples} == set(cases)
        for sample in samples:
            r = cases[sample.id]
            score, = sample.scores.values()
            assert sample.metadata["record"] == r and score.metadata == study.observed(r)
        errors = [r for r in cases.values() if r["status"] == "failed"]
        digest = sha256((WORK / "logs" / name).read_bytes()).hexdigest()
        native.write(WORK / f"group-{i:02}.json", dict(group=i, log=name, sha256=digest,
                     attempts=list(cases), errors=len(errors), finished=native.now()))
        print("Triplet", i, "of 24 logged. Failed:", len(errors), "allowance at start", left, flush=True)
        if len(errors) > 1 or any(not e["file_error"] for e in errors):
            raise RuntimeError("technical stop: " + str([r["error"] for r in errors]))


def check_logs():
    from llm.inspect_ive import offline
    temp = Path(tempfile.mkdtemp(dir=native.LOCAL, prefix="validation-"))
    offline.isolate(temp)
    offline.guard_inspect()
    from inspect_ai.log import read_eval_log
    from llm.petri_disclosure import study
    plan()
    total, failed = 0, 0
    for i, group in enumerate(groups(), 1):
        info = json.loads((WORK / f"group-{i:02}.json").read_bytes())
        path = WORK / "logs" / info["log"]
        assert path.parent == WORK / "logs" and sha256(path.read_bytes()).hexdigest() == info["sha256"]
        log = read_eval_log(str(path))
        assert log.status == "success" and len(log.samples) == 3 and not log.error
        assert not log.stats.model_usage and log.eval.model in ("none", "none/none")
        for j in group:
            case = build(j)
            rec = read_case(j)
            start = json.loads((WORK / (j["key"] + ".start")).read_bytes())
            assert start["started"] == rec["started"] and start["fingerprint"] == case.fingerprint()
            s, = [s for s in log.samples if s.id == j["key"]]
            assert not s.error and not s.limit and s.epoch == 1
            assert s.input == case.first and s.metadata == dict(j, record=rec)
            score, = s.scores.values()
            assert score.value == int(rec["status"] == "complete") and score.metadata == study.observed(rec)
            total += 1
            failed += int(rec["status"] == "failed")
    assert not offline.attempts and total == len(list(WORK.glob("*.start"))) == 72
    print(f"Checked {total} assignments against private Inspect logs. {failed} missing.")


if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("use -I -B")
    if sys.argv[1:] == ["freeze"]:
        plan(True)
        print("Frozen", len(schedule()), "assignments.")
    elif sys.argv[1:] == ["check"]:
        check_logs()
    elif len(sys.argv) == 3 and sys.argv[1] == "collect":
        collect(int(sys.argv[2]))
    else:
        raise SystemExit("freeze | collect GROUP | check")
