"""Rewind from disk and compare training clocks, restorations and frozen outputs."""
from .archive import Archive, same
from .engine import State
from .probes import evaluate, panel
from .reference import reference
from .runtime import digest, f, isolated_rng, j, rng_state
from .tape import PHASES, Run, _compare, start


def _endpoint(net, seed):
    before = digest(rng_state())
    scores, raw = evaluate(net, seed)
    same(before, digest(rng_state()), "evaluation RNG")
    return scores, raw


def _replay(run, phase, expected):
    schedule, rows, data = run.phase(phase)
    cursor = data["plan"]["cursor"]
    checkpoints = sorted(map(int, data["checkpoints"]))
    for i, sha in data["captures"].items():
        same(f.sha(run.path / f"capture-{phase}-{i}.pt"), sha, "window capture")
    # Compare every boundary from the left, including the reset of AdamW at
    # experience zero. Resume *from disk* at each so we exercise every loader.
    for k, first in enumerate(checkpoints):
        state_hash = digest(expected.snapshot(data["context"]))
        same(data["checkpoints"][str(first)]["state"], state_hash, f"{phase} boundary {first}")
        expected = run._load(phase, first)
        stop = checkpoints[k + 1] if k + 1 < len(checkpoints) else schedule.steps
        for i in range(first, stop):
            _compare(expected.step(schedule, data["plan"]["edit"]), rows[i])
    return expected, dict(start=cursor, replayed=schedule.steps - cursor, checkpoints=checkpoints,
                          captures=len(data["captures"]), parameter=rows[-1]["parameter"],
                          optimizer=rows[-1]["optimizer"])


def _verify_intact(run):
    c = run.config
    seed, rate = c["seed"], c["rate"]
    archive = Archive(seed) if c["preset"] == "archive" else None
    if archive:
        same(archive.hashes, run.manifest["receipts"], "archive receipts")
    net = start(c)
    checks = {}
    for phase in PHASES:
        s, rows, _ = run.phase(phase)
        original = State(net, s.branch, rate, run.monitor)
        state, checks[phase] = _replay(run, phase, original)
        with isolated_rng():
            ref, stats, witness = reference(net, seed, s.branch, s.steps, rate, observe=True)
        for row, actual in zip(rows, witness, strict=True):
            _compare(row, actual)
        plain = run.manifest["reference"][phase]
        same(plain["loss"], stats["loss"], phase + " uninstrumented loss samples")
        for completed, loss in stats["loss"]:
            same(rows[completed - 1]["loss"], loss, f"{phase} loss at {completed}")
        net = state.net
        same(plain["parameter"], digest(net.state_dict()), phase + " uninstrumented weights")
        same(ref.state_dict(), net.state_dict(), phase + " trainer weights")
        _, raw = _endpoint(net, seed)
        same(plain["raw"], digest(raw), phase + " uninstrumented probabilities")
        same(_endpoint(ref, seed)[1], raw, phase + " trainer probabilities")
        checks[phase].update(trainer_updates=len(witness), raw=digest(raw))
        if archive:
            key = "base" if phase == "common" else rate + "_" + s.branch
            evidence = archive.match(net, key, raw)
            same(plain["archive"], evidence, phase + " archive comparison")
            checks[phase]["archive"] = evidence
    return checks


def _verify_child(child):
    parent = child.parent
    schedule, rows, data = child.phase("experience")
    baseline = parent.phase("experience")[1]
    plan = data["plan"]
    cursor, edit = plan["cursor"], plan["edit"]
    initial, checkpoint = parent._rewind("experience", cursor)
    altered, result = _replay(child, "experience", initial)
    # Re-run the same suffix with the original targets, including the edited batch.
    restored, _ = parent._rewind("experience", cursor)
    for i in range(cursor, schedule.steps):
        _compare(restored.step(schedule), baseline[i])
        _compare(rows[i], {key: baseline[i][key] for key in ("ids", "input")})
        if (rows[i]["target"] != baseline[i]["target"]) != (str(i) in plan["changed"]):
            raise ValueError(f"unexpected target change at batch {i}")
    saved = parent.rewind(schedule.steps)
    seed = schedule.seed
    same(saved.net.state_dict(), restored.net.state_dict(), "restored weights")
    same(saved.opt.state_dict(), restored.opt.state_dict(), "restored moments")
    same(_endpoint(saved.net, seed)[1], _endpoint(restored.net, seed)[1], "restored raw responses")
    _, raw = _endpoint(altered.net, seed)
    result.update(restored=True, restored_from=checkpoint, raw=digest(raw), count=plan["count"])
    if edit["kind"] == "noop":
        same(rows, baseline, "no-op continuation")
        same(_endpoint(saved.net, seed)[1], raw, "no-op endpoint")
    else:
        same(rows[cursor]["prediction"], baseline[cursor]["prediction"], "pre-edit logits")
    if edit["kind"] == "story":
        other = ("B" if schedule.branch.startswith("A") else "A") + schedule.branch[1:]
        base = parent.rewind(parent.config["plan"]["common"], "common")
        ref, _, _ = reference(base.net, seed, other, schedule.steps, child.config["rate"])
        same(ref.state_dict(), altered.net.state_dict(), "opposite history trainer weights")
        same(_endpoint(ref, seed)[1], raw, "opposite history trainer probabilities")
        result["matched_trainer"] = other
    same(parent.hash, Run(parent.name).hash, "parent after verification")
    return {"experience": result}


@isolated_rng()
def verify(name):
    run = Run(name)
    phases = _verify_child(run) if run.parent else _verify_intact(run)
    return dict(name=name, verified=True, origin=run.manifest["origin"], hash=run.hash, phases=phases)


@isolated_rng()
def frozen(name, **query):
    run = Run(name)
    if run.parent:
        raise ValueError("choose the intact run for the matched sibling panel")
    c = run.config
    seed, rate, plan = c["seed"], c["rate"], c["plan"]
    archive = Archive(seed) if c["preset"] == "archive" else None
    if archive:
        same(archive.hashes, run.manifest["receipts"], "archive receipts")
        models = {k: archive.models[rate + "_" + k] for k in ("A", "B", "A2")}
    else:
        base = run.rewind(plan["common"], "common")
        models = {k: reference(base.net, seed, k, plan["experience"], rate)[0] for k in ("A", "B", "A2")}
    if c["branch"] in models:
        actual = run.rewind(plan["experience"]).net
        same(models[c["branch"]].state_dict(), actual.state_dict(), "matched sibling")
        models[c["branch"]] = actual
    result = panel(models, seed, **query)
    if archive:
        result["archive"] = archive.match_panel(rate, result)
    return result


FIELDS = ("ids", "input", "target", "prediction", "loss", "gradient", "optimizer", "parameter", "probe")


def _reversals(effects):
    changes = []
    last = 0
    for completed, delta in enumerate(effects, 1):
        sign = (delta > 0) - (delta < 0)
        if sign and last and sign != last:
            changes.append(completed)
        last = sign or last
    return changes


@isolated_rng()
def compare(parent, child):
    after = Run(child)
    before = after.parent
    if before is None or before.name != parent:
        raise ValueError("comparison requires the recorded parent")
    schedule, rows, data = after.phase("experience")
    original = before.phase("experience")[1]
    pairs = list(zip(original, rows, strict=True))
    first = {k: next((dict(batch=a["batch"], completed=a["completed"]) for a, b in pairs
                      if a[k] != b[k]), None) for k in FIELDS}
    plan = data["plan"]
    metrics = ("R", "agreement", "A", "B", "difference")
    timeline = {k: [b[k] - a[k] for a, b in pairs] for k in metrics}
    edit = plan["edit"]
    example = None
    if edit["kind"] == "single":
        example = schedule.describe(edit["batch"], edit["slot"])
    event = example or edit
    if "site" in event and event["site"] < j.FOCAL:
        ix = j.EVENTS * event["site"] + event["mark"]
        timeline["event"] = [b["receipts"][ix] - a["receipts"][ix] for a, b in pairs]
    a, raw_a = _endpoint(before.rewind(schedule.steps).net, schedule.seed)
    b, raw_b = _endpoint(after.rewind(schedule.steps).net, schedule.seed)
    if "event" in timeline:
        for metrics in (a, b):
            site = event["site"]
            metrics["event_support"] = metrics[f"support_site{site}_mark{event['mark']}"]
            metrics["site_A"] = metrics[f"A_site{site}"]
            metrics["site_B"] = metrics[f"B_site{site}"]
    return dict(parent=parent, child=child, first=first, edit=edit, example=example,
                cursor=plan["cursor"], changed_examples=plan["count"],
                monitor_delta=timeline, reversals={k: _reversals(v) for k, v in timeline.items()},
                final=dict(parent=a, child=b, delta={k: b[k] - a[k] for k in a},
                           raw_parent=digest(raw_a), raw_child=digest(raw_b)))
