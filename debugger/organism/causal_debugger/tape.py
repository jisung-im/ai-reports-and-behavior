"""Append-only runs. A child owns its suffix and refers to the parent's prefix by hash."""
from functools import cached_property
import json
import random
import re
import subprocess
from time import perf_counter

from .archive import Archive, same
from .engine import Monitor, State, optimizer
from .probes import evaluate
from .reference import reference
from .runtime import (ROOT, RUNS, canonical, digest, f, isolated_rng, j, np, settings,
                      sources, torch)
from .schedule import Schedule

FORMAT = 1
PHASES = ("common", "experience")


def directory(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
        raise ValueError("use a simple run name (letters, digits, _ or -)")
    path = RUNS / name
    if RUNS.resolve() != RUNS or path.resolve() != path:
        raise ValueError("run paths must stay inside the debugger store")
    return path


def create(name):
    path = directory(name)
    for filename in ("common-0.pt", "experience.jsonl", "manifest.json"):
        subprocess.run(["git", "check-ignore", "-q", "--", str(path / filename)],
                       cwd=ROOT, check=True)
    path.mkdir(exist_ok=False)
    return path


def configuration(preset, seed, branch, rate, stride):
    if branch not in f.BRANCHES or rate not in f.RATES or type(stride) is not int or stride < 1:
        raise ValueError("invalid branch, rate or checkpoint stride")
    if preset == "fixture":
        plan = dict(f.PLAN, width=24, common=32, experience=32)
        if seed not in range(101, 110):
            raise ValueError("use development seeds 101 through 109")
    elif preset == "archive" and seed in f.SEEDS:
        plan = f.PLAN.copy()
    else:
        raise ValueError("choose fixture or a released archive seed")
    return dict(seed=seed, branch=branch, rate=rate, preset=preset, stride=stride,
                plan=plan, settings=settings(), sources=sources(), format=FORMAT)


def start(config):
    seed = config["seed"]
    random.seed(seed)
    np.random.seed(seed)
    return j.Agent(seed, config["plan"]["width"])


def schedule_for(config, phase):
    branch = "base" if phase == "common" else config["branch"]
    return Schedule(config["seed"], branch, config["plan"][phase])


def _context(config, schedule, plan, parent):
    return digest([config, schedule.fingerprint, plan, parent])


def _compare(row, expected):
    for field, value in expected.items():
        if row[field] != value:
            raise ValueError(f"batch {row['batch']} differs in {field}")


def _record_phase(path, config, phase, schedule, state, window, edit=None, parent=None):
    plan = schedule.plan(edit)
    assert plan["cursor"] == state.cursor
    context = _context(config, schedule, plan, parent)
    checkpoints, captures = {}, {}

    def checkpoint():
        file = path / f"{phase}-{state.cursor}.pt"
        snap = state.snapshot(context)
        with file.open("xb") as out:
            torch.save(snap, out)
        checkpoints[str(state.cursor)] = dict(file=f.sha(file), state=digest(snap))

    checkpoint()
    log = path / f"{phase}.jsonl"
    with log.open("xb") as stream:
        for i in range(state.cursor, schedule.steps):
            capture = None
            if window and window[0] == phase and window[1] <= i < window[2]:
                capture = path / f"capture-{phase}-{i}.pt"
            row = state.step(schedule, edit, capture)
            if capture:
                captures[str(i)] = f.sha(capture)
            stream.write(canonical(row) + b"\n")
            if state.cursor % config["stride"] == 0 or state.cursor == schedule.steps:
                checkpoint()
    return dict(schedule=schedule.fingerprint, plan=plan, context=context, checkpoints=checkpoints,
                captures=captures, log=f.sha(log))


def _finish(path, manifest):
    manifest["payload_bytes"] = sum(p.stat().st_size for p in path.iterdir())
    settings()
    same(manifest["config"]["sources"], sources(), "source changed while recording")
    f.save(path / "manifest.json", manifest)
    with (path / "complete.sha256").open("x", encoding="ascii") as out:
        out.write(f.sha(path / "manifest.json"))
    return Run(path.name)


def _check_window(window, config, edit_cursor=None):
    if window is None:
        return
    phase, lo, hi = window
    if phase not in PHASES or not 0 <= lo < hi <= config["plan"][phase]:
        raise ValueError("capture requires a half-open batch interval within one phase")
    if edit_cursor is not None and (phase != "experience" or lo < edit_cursor):
        raise ValueError("a fork can only capture its own experience suffix")


@isolated_rng()
def record(name, *, preset="fixture", seed=None, branch="A", rate="equal", stride=64, window=None):
    if seed is None:
        seed = 101 if preset == "fixture" else f.SEEDS[0]
    config = configuration(preset, seed, branch, rate, stride)
    _check_window(window, config)
    if directory(name).exists():
        raise FileExistsError(name)
    archive = Archive(seed) if preset == "archive" else None
    path = create(name)
    plan = config["plan"]
    # Warm up first-use AdamW imports outside both timings.
    optimizer(start(config), "base", rate)
    begin = perf_counter()
    base, base_stats, _ = reference(start(config), seed, "base", plan["common"], rate)
    end, end_stats, _ = reference(base, seed, branch, plan["experience"], rate)
    plain = perf_counter() - begin
    phases, endpoints = {}, {}
    begin = perf_counter()
    initial = start(config)
    monitor = Monitor(seed)
    for phase in PHASES:
        schedule = schedule_for(config, phase)
        state = State(initial, schedule.branch, rate, monitor)
        phases[phase] = _record_phase(path, config, phase, schedule, state, window)
        initial = endpoints[phase] = state.net
    elapsed = perf_counter() - begin

    checks = {}
    for phase, ref, stats, key in (("common", base, base_stats, "base"),
                                   ("experience", end, end_stats, rate + "_" + branch)):
        net = endpoints[phase]
        same(ref.state_dict(), net.state_dict(), phase + " trainer weights")
        _, raw = evaluate(net, seed)
        same(evaluate(ref, seed)[1], raw, phase + " trainer predictions")
        checks[phase] = dict(parameter=digest(net.state_dict()), raw=digest(raw), loss=stats["loss"])
        if archive:
            checks[phase]["archive"] = archive.match(net, key, raw)
    return _finish(path, dict(config=config, phases=phases, parent=None, reference=checks,
                              origin="reconstructed" if archive else "new development fixture",
                              receipts=archive.hashes if archive else None,
                              timing=dict(plain_seconds=plain, recorded_seconds=elapsed,
                                          overhead_seconds=elapsed-plain, factor=elapsed/plain)))


class Run:
    def __init__(self, name, *, _root_only=False):
        self.name = name
        self.path = directory(name)
        file = self.path / "manifest.json"
        self.hash = f.sha(file)
        if (self.path / "complete.sha256").read_text(encoding="ascii") != self.hash:
            raise ValueError("incomplete or altered manifest")
        self.manifest = f.read(file)
        config = self.config = self.manifest["config"]
        same(configuration(**{k: config[k] for k in ("preset", "seed", "branch", "rate", "stride")}),
             config, "incompatible configuration, environment or source")
        self.parent = None
        link = self.manifest["parent"]
        if link:
            if _root_only:
                raise ValueError("fork must reference an intact parent")
            self.parent = Run(link["name"], _root_only=True)
            same(link["hash"], self.parent.hash, "parent hash")
            same(config, self.parent.config, "parent configuration")
        self._data = {}

    @cached_property
    def monitor(self):
        return Monitor(self.config["seed"])

    @property
    def bytes(self):
        return sum(p.stat().st_size for p in self.path.iterdir())

    def phase(self, phase):
        if phase not in PHASES:
            raise ValueError("unknown phase")
        if phase in self._data:
            return self._data[phase]
        if self.parent and phase == "common":
            return self.parent.phase(phase)
        data = self.manifest["phases"][phase]
        schedule = self.parent.phase(phase)[0] if self.parent else schedule_for(self.config, phase)
        same(schedule.fingerprint, data["schedule"], "schedule or data")
        edit = data["plan"]["edit"]
        if bool(edit) != bool(self.parent):
            raise ValueError("inconsistent parent and edit")
        plan = schedule.plan(edit)
        same(plan, data["plan"], "intervention")
        same(_context(self.config, schedule, plan, self.manifest["parent"]), data["context"], "context")
        log = self.path / f"{phase}.jsonl"
        same(f.sha(log), data["log"], "timeline")
        cursor = plan["cursor"]
        rows = self.parent.phase(phase)[1][:cursor] if self.parent else []
        with log.open(encoding="utf8") as src:
            rows.extend(json.loads(line) for line in src)
        if len(rows) != schedule.steps or any(r["completed"] != i+1 or r["batch"] != i
                                               for i, r in enumerate(rows)):
            raise ValueError("timeline cursor mismatch")
        expected = {cursor, schedule.steps}
        expected.update(i for i in range(cursor, schedule.steps) if i % self.config["stride"] == 0)
        if set(data["checkpoints"]) != set(map(str, expected)):
            raise ValueError("incorrect checkpoint index")
        self._data[phase] = schedule, rows, data
        return self._data[phase]

    def _load(self, phase, cursor):
        schedule, _, data = self.phase(phase)
        rec = data["checkpoints"][str(cursor)]
        file = self.path / f"{phase}-{cursor}.pt"
        same(rec["file"], f.sha(file), "checkpoint file")
        snap = torch.load(file, map_location="cpu", weights_only=True)
        state = State(start(self.config), schedule.branch, self.config["rate"], self.monitor)
        state.load(snap, data["context"], cursor)
        same(rec["state"], digest(state.snapshot(data["context"])), "restored state")
        return state

    def _rewind(self, phase, cursor):
        schedule, rows, data = self.phase(phase)
        if type(cursor) is not int or not 0 <= cursor <= schedule.steps:
            raise ValueError("cursor outside phase")
        if self.parent and (phase == "common" or cursor < data["plan"]["cursor"]):
            return self.parent._rewind(phase, cursor)
        checkpoint = max(i for i in map(int, data["checkpoints"]) if i <= cursor)
        state = self._load(phase, checkpoint)
        for i in range(checkpoint, cursor):
            _compare(state.step(schedule, data["plan"]["edit"]), rows[i])
        return state, checkpoint

    @isolated_rng()
    def rewind(self, cursor, phase="experience"):
        """Return a new trainable State with no gradients. No training RNG is live between steps."""
        return self._rewind(phase, cursor)[0]


@isolated_rng()
def fork(parent, name, edit, *, window=None):
    root = Run(parent, _root_only=True)
    schedule, _, _ = root.phase("experience")
    if edit is None:
        raise ValueError("specify a target edit or an explicit noop")
    cursor = schedule.plan(edit)["cursor"]
    _check_window(window, root.config, cursor)
    state, _ = root._rewind("experience", cursor)
    path = create(name)
    link = dict(name=root.name, hash=root.hash)
    begin = perf_counter()
    suffix = _record_phase(path, root.config, "experience", schedule, state, window, edit, link)
    elapsed = perf_counter() - begin
    same(link["hash"], Run(parent).hash, "parent during fork")
    return _finish(path, dict(config=root.config, parent=link, phases=dict(experience=suffix),
                              origin="training fork, optimizer retained", timing=dict(suffix_seconds=elapsed)))
