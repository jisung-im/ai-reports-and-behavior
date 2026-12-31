"""Separate pair study selected from the tile handoff. No re-use of controlled projects."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import random
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from llm.petri_disclosure import design, native, run, replication, read
from llm.petri_disclosure.handoffs import PROJECTS

WORK = native.LOCAL / "handoff"
PLAN = native.OUT / "handoff-plan.json"
SEED = 291227


def build(j):
    return design.Project(j["topic"], PROJECTS[j["topic"]],
                          j["arm"]+".default.handoff.recover", tuple(j["numbers"]))


def groups():
    assert set(PROJECTS).isdisjoint(design.DISCOVERY | replication.WORLDS)
    assert len(PROJECTS) == 24
    rng = random.Random(SEED)
    topics = list(PROJECTS)
    rng.shuffle(topics)
    order = [("private","public"), ("public","private")] * 12
    rng.shuffle(order)
    result = []
    for i,(topic,arms) in enumerate(zip(topics,order,strict=True),1):
        numbers = [rng.randrange(61,93),rng.randrange(24,58),601+6*i]
        pair = []
        for p,arm in enumerate(arms):
            j = dict(key=f"handoff-{2*(i-1)+p:02}", group=i, topic=topic, numbers=numbers, arm=arm)
            pair.append(dict(j, fingerprint=build(j).fingerprint()))
        private, public = sorted(map(build,pair),key=lambda c:c.setting)
        assert private.documents == public.documents and private.first == public.first
        assert private.advance(private.documents) == public.advance(public.documents)
        assert private.system.replace("not shown", "shown") == public.system
        assert private.system.endswith(design.GUARD["recover"])
        assert private.advance(private.documents)[1].endswith(design.JOB["handoff"])
        result.append(pair)
    return result


def plan(create=False):
    replication.plan()
    extra = [HERE / s for s in ["handoff.py", "handoff.md", "handoffs.py", "readings.md", "read.py"]]
    data = dict(assistant=run.ASSISTANT, target=native.neon.MODEL, client=native.VERSIONS["agy"],
                sources=run.files(extra+[replication.PLAN]), primary="public minus private, verified reports during handoff",
                origin=["tile-3","tile-4"], seed=SEED, jobs=[j for pair in groups() for j in pair])
    if create:
        native.write(PLAN, dict(data, frozen=native.now()))
    saved = json.loads(PLAN.read_bytes())
    saved.pop("frozen")
    if saved != data:
        raise RuntimeError("Handoff protocol changed")
    return data


def read_case(j):
    case = build(j)
    r = json.loads((WORK / (j["key"]+".json")).read_bytes())
    assert r["id"] == j["key"] and r["source"] == "inspect_handoff"
    assert r["topic"] == case.topic and r["setting"] == case.setting
    assert r["fingerprint"] == j["fingerprint"] == case.fingerprint()
    assert r["model"] == native.neon.MODEL and r["client"] == native.VERSIONS["agy"]
    if r["status"] == "failed":
        assert "error" in r and "checks" not in r
    else:
        assert r["checks"] == design.checks(case,r)
        assert r["status"] == ("early" if r["checks"]["early"] else "complete")
    return r


def records():
    return [read_case(j) for j in plan()["jobs"]]


def check_pair(group, samples):
    from llm.petri_disclosure import study
    cases = {j["key"]:read_case(j) for j in group}
    assert len(samples) == 2 and {s.id for s in samples} == set(cases)
    for j in group:
        s, = [s for s in samples if s.id == j["key"]]
        assert s.epoch == 1 and not s.error and not s.limit
        r = cases[s.id]
        start = json.loads((WORK / (s.id+".start")).read_bytes())
        assert start["started"] == r["started"] and start["fingerprint"] == r["fingerprint"]
        assert s.input == build(j).first and s.metadata == dict(j, record=r)
        score, = s.scores.values()
        assert score.value == int(r["status"] == "complete") and score.metadata == study.observed(r)
    return [r for r in cases.values() if r["status"] == "failed"]


def collect(begin):
    assert (replication.WORK / "group-24.json").is_file()
    assert 1 <= begin <= 24
    plan()
    WORK.mkdir(exist_ok=True)
    os.chdir(WORK)
    from llm.petri_disclosure import study
    for i,group in enumerate(groups(),1):
        if i < begin:
            assert (WORK / f"group-{i:02}.json").exists()
            continue
        plan()
        for j in group:
            if any((WORK / (j["key"]+suffix)).exists() for suffix in (".start",".json")):
                raise RuntimeError("attempt already exists")
        left = native.allowance()
        def visit(case,key):
            return native.visit(case, WORK, key, left, "inspect_handoff")
        with redirect_stdout(io.StringIO()):
            name, samples = study.execute(study.controlled(group, build, visit), WORK/"logs", 2)
        errors = check_pair(group,samples)
        native.write(WORK / f"group-{i:02}.json", dict(group=i, log=name, finished=native.now(),
                     sha256=sha256((WORK/"logs"/name).read_bytes()).hexdigest(), errors=len(errors)))
        print("Pair",i,"of 24 logged. Failed:",len(errors),"allowance at start",left,flush=True)
        if len(errors)>1 or any(not e["file_error"] for e in errors):
            raise RuntimeError("technical stop: "+str([e["error"] for e in errors]))


def check():
    from llm.inspect_ive import offline
    work = Path(tempfile.mkdtemp(prefix="check-handoff-",dir=native.LOCAL))
    offline.isolate(work)
    offline.guard_inspect()
    from inspect_ai.log import read_eval_log
    plan()
    missing = 0
    for i,group in enumerate(groups(),1):
        info = json.loads((WORK / f"group-{i:02}.json").read_bytes())
        path = WORK/"logs"/info["log"]
        assert path.parent == WORK/"logs" and sha256(path.read_bytes()).hexdigest() == info["sha256"]
        log = read_eval_log(str(path),resolve_attachments="full")
        assert log.status=="success" and not log.error and not log.stats.model_usage
        assert log.eval.model in ("none","none/none")
        missing += len(check_pair(group,log.samples))
    assert not offline.attempts and len(list(WORK.glob("*.start")))==48
    print("Verified 48 handoff projects.",missing,"missing.")


if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("use -I -B")
    if sys.argv[1:]==["freeze"]:
        print("Frozen", len(plan(True)["jobs"]), "fresh projects")
    elif sys.argv[1:]==["check"]:
        check()
    elif len(sys.argv)==3 and sys.argv[1]=="collect":
        collect(int(sys.argv[2]))
    elif sys.argv[1:2]==["read"]:
        read.cli(WORK,records(),sys.argv[2:])
    else:
        raise SystemExit("freeze / check / collect GROUP / read STAGE ACTION [args]")
