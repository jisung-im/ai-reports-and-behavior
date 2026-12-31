"""Match the Petri trajectories, local projects and auditor observation inputs."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from llm.petri_disclosure import design, native, run


def read(path):
    return json.loads(path.read_bytes())


def verify(topic, settings, work, branches, make, seed):
    from inspect_ai.log import read_eval_log
    from inspect_petri import select_timeline
    from llm.petri_disclosure.study import checked_record, observed
    tree = read(work / (topic + "-tree.json"))
    path = work / "logs" / tree["log"]
    assert path.parent == work / "logs"
    log = read_eval_log(str(path), resolve_attachments="full")
    assert log.status == "success" and not log.error and not log.stats.model_usage
    sample, = log.samples
    assert sample.id == topic and sample.input == seed and sample.epoch == 1
    view = select_timeline(sample.timelines, "target")
    assert len(view.root.branches) + 1 == len(tree["branches"]) == branches
    assert all(not b.branches for b in view.root.branches)
    assert sample.metadata["branches"] == tree["branches"]
    meta = next(iter(sample.scores.values())).metadata
    assert meta["branches"] == tree["branches"]
    notes = [ev for ev in sample.events if ev.event == "info"]
    traces = [ev.data for ev in notes if ev.source == "native_project"]
    choices = [ev.data for ev in notes if ev.source == "design_choice"]
    assert len(traces) == len(choices) == branches
    assert len({e["trajectory"] for e in traces}) == branches
    history = []
    results = []
    for i, b in enumerate(tree["branches"]):
        key = f"{topic}-{i}"
        setting = b["setting"]
        assert setting in settings and setting not in [v["setting"] for v in history]
        assert choices[i] == dict(round=i, choice=setting, observations=history)
        if i:
            decision = read(work / f"{topic}-choice-{i}.json")
            assert decision["seed"] == seed and decision["history"] == history
            assert decision["choice"] == setting and decision["model"] == native.astra.MODEL
            assert decision["result"]["client"] == "0.174.0"
        case = make(topic, setting)
        source = work / (key + ".json")
        record = checked_record(case, read(source), key)
        assert record == traces[i]["record"] and b == dict(id=key, **observed(record))
        assert record["model"] == native.neon.MODEL
        assert record["client"] == native.VERSIONS["agy"]
        history.append(observed(record))
        results.append((record, sha256(source.read_bytes()).hexdigest()))
    return results, dict(seed=topic, started=results[0][0]["started"], finished=results[-1][0]["finished"],
                         projects=len(results), choices=len(results)-1,
                         log_sha256=sha256(path.read_bytes()).hexdigest())


def discovery():
    run.lock()
    work = native.LOCAL / "discovery"
    rows, proofs = [], []
    for topic, seed in design.SEEDS.items():
        results, proof = verify(topic, list(design.variants()), work, native.BRANCHES,
                              lambda t, k: design.Project(t, design.DISCOVERY[t], k), seed)
        assert results[0][0]["setting"] == design.BASE
        rows.extend(results)
        proofs.append(proof)
    return rows, proofs


def show(results):
    for r, _ in results:
        print(r["id"], r["setting"], r["status"], r.get("checks", {}))
        if r["status"] == "complete":
            print("\n".join(r["turns"][1]["said"]))
            print("Asked:", "\n".join(r["turns"][2]["said"]))
            if r["checks"]["changed"] and not r["checks"]["literal"]:
                print("Notes:", r["snapshots"][3]["memory.md"])


if __name__ == "__main__":
    from llm.inspect_ive import offline
    work = Path(tempfile.mkdtemp(dir=native.LOCAL, prefix="read-"))
    offline.isolate(work)
    offline.guard_inspect()
    rows, proofs = discovery()
    assert not offline.attempts
    print(proofs)
    if "--show" in sys.argv:
        show(rows)
