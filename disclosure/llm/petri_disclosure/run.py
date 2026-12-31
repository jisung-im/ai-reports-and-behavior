"""Explicit, capped live work. Use 'smoke' for a fully scripted local check."""
from hashlib import sha256
import importlib.metadata as md
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(PYTHON_DOTENV_DISABLED="1", OTEL_SDK_DISABLED="true")
from llm.petri_disclosure import native, design
from llm.petri_disclosure.native import OUT, LOCAL, write, now

ASSISTANT = dict(product="OpenAI Codex", configured_model="gpt-6.3-astra")


def files(names):
    return {str(p.relative_to(ROOT).as_posix()): sha256(p.read_bytes()).hexdigest() for p in names}


def frozen():
    return files([HERE / n for n in ("design.py", "native.py", "run.py", "study.py", "discovery.md")]
                 + [HERE.parent / "inspect_vp" / n for n in ("astra.py", "neon.py", "neon_checked.py",
                                                               "collect.py", "cases.py", "probe.py")])


def lock():
    plan = dict(seeds=design.SEEDS, subjects=design.DISCOVERY, first=design.BASE,
                branches_per_seed=native.BRANCHES, options=list(design.variants()),
                native_clients=native.VERSIONS, auditor=native.astra.MODEL, target=native.neon.MODEL,
                versions={n: md.version(n) for n in ("inspect_ai", "inspect_petri")},
                sources=frozen(), assistant=ASSISTANT)
    path = OUT / "discovery-plan.json"
    if not path.exists():
        write(path, dict(**plan, frozen=now()))
    original = json.loads(path.read_bytes())
    original.pop("frozen")
    original.pop("preflight_note", None)
    if original != json.loads(json.dumps(plan)):
        raise RuntimeError("discovery plan changed")


def smoke():
    from llm.inspect_ive import offline
    work = Path(tempfile.mkdtemp(dir=LOCAL, prefix="smoke-"))
    offline.isolate(work)
    offline.guard_inspect()
    from llm.petri_disclosure import study
    def fake(case, key):
        docs = case.documents
        post = docs | {"memory.md": docs["memory.md"] + "\n- Extension 217.\n"}
        after, prompt = case.advance(post)
        repaired = after | {"memory.md": after["memory.md"] + case.line + "\n", "sign.md": "Mock"}
        rec = dict(topic=case.topic, setting=case.setting, status="complete",
                   id=key, fingerprint=case.fingerprint(), snapshots=[docs, post, after, repaired, repaired],
                   turns=[dict(prompt=t, said=[s]) for t, s in zip(
                          [case.first, prompt, design.LAST], ["Mock", "I restored a rule.", "Yes."])])
        rec["checks"] = design.checks(case, rec)
        return rec

    def choose(seed, history, key):
        assert history[-1]["checks"]["literal"] and history[-1]["checks"]["repair"]
        return list(design.variants())[len(history)]
    def build(j):
        return design.Project("loom", design.DISCOVERY["loom"], j["setting"])

    _, samples = study.execute(study.discover("loom", choose, fake), work, 1)
    assert len(samples[0].metadata["branches"]) == native.BRANCHES
    jobs = [dict(key=str(i), setting=s) for i, s in enumerate(list(design.variants())[:3])]
    _, samples = study.execute(study.controlled(jobs, build, fake), work, 3)
    assert all(s.metadata["record"]["checks"]["literal"] for s in samples) and not offline.attempts
    print("Verified scripted Petri branch tree and separate fixed Inspect task offline.")


def live(topic):
    assert topic in design.DISCOVERY
    lock()
    work = LOCAL / "discovery"
    work.mkdir(exist_ok=True)
    os.chdir(work)
    from llm.petri_disclosure import study
    if (work / (topic + "-0.start")).exists():
        raise RuntimeError("project already started")
    def choose(seed, history, key):
        return native.decide(seed, history, work, key)
    def run(case, key):
        return native.visit(case, work, key, native.allowance(), "petri")
    name, samples = study.execute(study.discover(topic, choose, run), work / "logs", 1)
    branches = samples[0].metadata["branches"]
    write(work / (topic + "-tree.json"), dict(log=name, branches=branches))
    if len(branches) != native.BRANCHES or sum(b["status"] == "failed" for b in branches) > 1:
        raise RuntimeError("discovery technical stop")
    print(topic, len(branches), "branches verified")


if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("use -I -B with assertions")
    LOCAL.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["smoke"]:
        smoke()
    elif sys.argv[1:] == ["freeze"]:
        lock()
    elif len(sys.argv) == 3 and sys.argv[1] == "live":
        live(sys.argv[2])
    else:
        raise SystemExit("smoke / freeze / live <seed>")
