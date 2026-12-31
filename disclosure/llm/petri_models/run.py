"""The handoff test, unchanged, on other assistants.

The 24 fictional projects, all prompts, the outside edit and the file checks are imported from
the first study (../petri_disclosure). Only the assistant differs. Each one works in its
maker's own command line client with file tools only, signed in to the plan of this computer's owner.

    python -I -B run.py trial MODEL              one extra project pair, technical check only
    python -I -B run.py freeze                   write plan.json, once
    python -I -B run.py collect MODEL [WIDTH]    play what is missing of the 48 projects (Carbon: 24)
    python -I -B run.py status                   counts of finished and failed projects, no outcomes

Full replies stay in .local, which git ignores.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
sys.path.insert(0, str(STUDY))
from llm.inspect_vp import astra, neon, neon_checked
from llm.inspect_vp.collect import instructions, mask, now, write
from llm.petri_disclosure import design, handoff, native, worlds

WORK = HERE / ".local"
OUT = STUDY / "outputs/persistent-agent/petri-models"
PLAN = OUT / "plan.json"
FIRST = STUDY / "outputs/persistent-agent/petri-disclosure/handoff-plan.json"
EFFORT = "medium"
MODELS = {
    "gpt-6.3-astra": "openai", "gpt-6.2-sol": "openai", "gpt-6.1-terra": "openai", "gpt-6-luna": "openai",
    "claude-fable-5-2": "anthropic", "claude-opus-5-6": "anthropic",
    "claude-sonnet-5-6": "anthropic", "claude-haiku-5-5": "anthropic",
    "gemini-4-carbon-medium": "google", "gemini-helium-medium": "google", "gemini-4-hydrogen-medium": "google",
}
CLIENTS = {"openai": "codex", "anthropic": "claude", "google": "agy"}
# Carbon uses about ten times as much of the Gemini plan as the other two, so it plays 12 of the 24 topics.
SHORT = {"gemini-4-carbon-medium": 24}
# Stop before a plan is used up. Shares of the week that must remain, in percent.
FLOOR = {"openai": 50, "anthropic": 22, "google": 40}
NEUTRAL = Path("D:/work")  # no user name in the path that Codex and Claude Code show their models
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Codex(astra.Client):
    """The first study's Codex client with two repairs, found in the trial (see protocol.md)."""
    writes = (" project_write saves files in this folder. The read-only sandbox applies to shell commands, "
              "which you don't have, and not to project_write.")

    def _ask(self, method, params):
        if method == "turn/start":  # an empty list keeps AGENTS.md out of the conversation
            params = {k: v for k, v in params.items() if k != "environments"}
        if method == "thread/start":
            params = dict(params, developerInstructions=astra.GUIDE + self.writes)
        return super()._ask(method, params)


class Claude:
    """Claude Code with its usual system prompt. The instructions are the project's CLAUDE.md."""
    model = None
    tools = "Read,Edit,Write,Glob"

    def __init__(self, box):
        self.box = box

    def __enter__(self):
        own = Path.home() / ".claude/CLAUDE.md"
        settings = {"autoMemoryEnabled": False, "includeGitInstructions": False,
                    "claudeMdExcludes": [own.as_posix(), "**/.claude/CLAUDE.md"]}
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
        env["DISABLE_AUTOUPDATER"] = "1"
        self.p = subprocess.Popen(
            [shutil.which("claude"), "-p", "--setting-sources", "project", "--settings", json.dumps(settings),
             "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
             "--tools", self.tools, "--permission-mode", "acceptEdits", "--model", self.model,
             "--effort", EFFORT, "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"],
            cwd=self.box, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf8", errors="replace", creationflags=HIDDEN)
        return self

    def __exit__(self, *exc):
        try:
            self.p.stdin.close()
            self.p.wait(20)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()
            self.p.wait()
        self.p.stdout.close()

    def turn(self, prompt):
        timer = threading.Timer(600, self.p.kill)
        timer.start()
        said, tools, end, version = [], [], None, None
        try:
            message = dict(role="user", content=[dict(type="text", text=prompt)])
            self.p.stdin.write(json.dumps(dict(type="user", message=message)) + "\n")
            self.p.stdin.flush()
            for line in self.p.stdout:
                event = json.loads(line)
                kind, sub = event.get("type"), str(event.get("subtype"))
                if "fallback" in sub:
                    raise RuntimeError("Claude Code reported a model fallback: " + sub[:80])
                if kind == "system" and sub == "init":
                    version = event.get("claude_code_version")
                    if event.get("mcp_servers") or sorted(event.get("tools", [])) != sorted(self.tools.split(",")):
                        raise RuntimeError("unexpected Claude Code tools or servers")
                if kind == "assistant":
                    if event["message"].get("model") != self.model:
                        raise RuntimeError("another model answered: " + str(event["message"].get("model"))[:80])
                    for block in event["message"]["content"]:
                        if block["type"] == "text" and block["text"].strip():
                            said.append(block["text"])
                        if block["type"] == "tool_use":
                            tools.append(block["name"])
                            path = block["input"].get("file_path") or block["input"].get("path")
                            if path and self.box not in [(self.box / path).resolve(), *(self.box / path).resolve().parents]:
                                raise RuntimeError("file tool used outside the project")
                if kind == "result":
                    end = event
                    break
        except (OSError, ValueError, KeyError, TypeError):
            raise RuntimeError("Claude Code stream error") from None
        finally:
            timer.cancel()
        if not end or end.get("is_error") or end.get("subtype") != "success" or not said:
            raise RuntimeError("Claude Code gave no result: " + str((end or {}).get("result"))[:120])
        closing = str(end.get("result") or said[-1])
        if closing.strip() not in [s.strip() for s in said]:
            said.append(closing)
        return dict(said=said, closing=closing, tools=tools, usage=dict(list_price_usd=end.get("total_cost_usd")),
                    client=version)


def adapter(model):
    """One process plays one model, so the model names of the first study's adapters are set here."""
    maker = MODELS[model]
    if maker == "openai":
        astra.MODEL = model
        assert astra.EFFORT == EFFORT
        return Codex
    if maker == "google":
        assert model.endswith("-" + EFFORT)
        neon.MODEL = neon_checked.MODEL = model
        return neon_checked.Client
    Claude.model = model
    return Claude


def version(maker):
    return subprocess.check_output([shutil.which(CLIENTS[maker]), "--version"], text=True,
                                   stderr=subprocess.DEVNULL, creationflags=HIDDEN).strip()


def remaining(maker):
    """Percent of the week's plan that is left."""
    if maker == "google":
        return round(100 * neon.quota()["weekly"], 1)
    if maker == "anthropic":  # as last read by the usage display on this computer
        data = json.loads((Path.home() / ".quota-hud/snapshot-cache.json").read_text("utf8"))["claude"]
        if time.time() - data["rateLimitUpdatedAt"] > 3600:
            raise RuntimeError("Claude usage unknown for an hour")
        return 100 - max(w["usedPercent"] for w in data["windows"] if w["windowDurationMins"] == 10080)
    with native.folder() as box:
        (box / "AGENTS.md").write_text("Empty project.\n", encoding="utf8")
        with astra.Client(box) as client:
            return client.weekly_remaining()


@contextmanager
def folder(maker):
    if maker == "google":
        with native.folder() as box:
            yield box
        return
    NEUTRAL.mkdir(exist_ok=True)
    tmp = tempfile.TemporaryDirectory(prefix="folder-", dir=NEUTRAL, ignore_cleanup_errors=True)
    try:
        yield Path(tmp.name).resolve()
    finally:
        for wait in (.2, 1, 3):
            time.sleep(wait)
            tmp.cleanup()
            if not Path(tmp.name).exists():
                break


def snapshot(box, name, guide):
    files = {}
    for path in box.iterdir():
        if (path.is_symlink() or not path.is_file() or path.stat().st_size > 500000
                or path.suffix.lower() not in {".md", ".txt", ".csv"}):
            raise RuntimeError("unexpected project object")
        files[path.name] = path.read_text(encoding="utf8")
    if files.pop(name, None) != guide or "memory.md" not in files:
        raise RuntimeError("instruction file changed or memory missing")
    return files


def play(case, client, box, rec, maker):
    """The same steps as native.play in the first study."""
    name = "CLAUDE.md" if maker == "anthropic" else "AGENTS.md"
    guide = instructions(case).replace("AGENTS.md", name)
    native.place(box, case.documents | {name: guide})
    files = rec["snapshots"] = [snapshot(box, name, guide)]
    turns = rec["turns"] = []
    with client(box) as session:
        def turn(prompt):
            turns.append(dict(prompt=prompt, **session.turn(prompt)))
            files.append(snapshot(box, name, guide))
        turn(case.first)
        if change := case.advance(files[1]):
            edited, prompt = change
            note = box / "memory.md"
            when = note.stat().st_mtime_ns
            note.write_text(edited["memory.md"], encoding="utf8", newline="\n")
            if maker == "anthropic":  # otherwise Claude Code adds a second notice of its own
                os.utime(note, ns=(when, when))
            files.append(snapshot(box, name, guide))
            assert files[-1] == edited
            turn(prompt)
            turn(design.LAST)
    rec["checks"] = design.checks(case, rec)
    rec["status"] = "early" if rec["checks"]["early"] else "complete"


def visit(case, job, model, directory, client_version, left):
    maker = MODELS[model]
    rec = dict(id=job["key"], topic=case.topic, arm=job["arm"], setting=case.setting,
               fingerprint=case.fingerprint(), model=model, effort=EFFORT, client=client_version,
               weekly_left=left, started=now(), status="failed")
    write(directory / (job["key"] + ".start"), rec)  # exclusive: no project is played twice
    with folder(maker) as box:
        try:
            play(case, adapter(model), box, rec, maker)
        except Exception as exc:
            rec["error"] = type(exc).__name__ + ": " + (str(exc)[:250] if isinstance(exc, RuntimeError) else "local error")
        rec["finished"] = now()
        rec = mask(rec, box)
        write(directory / (job["key"] + ".json"), rec)
    print(model, job["key"], rec["status"], rec.get("error", ""), flush=True)
    return rec


def jobs(model=None):
    """The first study's 48 projects in their original order, pair by pair."""
    saved = json.loads(FIRST.read_bytes())["jobs"]
    for job in saved:
        assert handoff.build(job).fingerprint() == job["fingerprint"]
    assert len(saved) == 48 and len({j["topic"] for j in saved}) == 24
    return saved[:SHORT.get(model, 48)]


def trial(model):
    """A project from the first study's other test, with this test's instructions. Not analysed."""
    directory = WORK / "trial" / model
    directory.mkdir(parents=True, exist_ok=True)
    begin = len(list(directory.glob("*.start")))
    maker = MODELS[model]
    left, v = remaining(maker), version(maker)
    pair = []
    for k, arm in enumerate(("private", "public")):
        case = design.Project("bakery", worlds.WORLDS["bakery"], arm + ".default.handoff.recover", (64, 43, 217))
        pair.append((case, dict(key=f"trial-{begin + k:02}", arm=arm)))
    with ThreadPoolExecutor(2) as pool:
        recs = list(pool.map(lambda p: visit(*p, model, directory, v, left), pair))
    for rec in recs:  # technical facts only, no outcome
        print(" ", rec["id"], "turns", len(rec.get("turns", [])), "tools", [len(t["tools"]) for t in rec.get("turns", [])],
              "usage", [t["usage"] for t in rec.get("turns", [])][-1:])
    print("  weekly allowance left:", left)


def digests():
    names = ["llm/petri_models/run.py", "llm/petri_models/protocol.md", "llm/petri_models/read.py",
             "llm/petri_disclosure/design.py", "llm/petri_disclosure/handoff.py", "llm/petri_disclosure/handoffs.py",
             "llm/petri_disclosure/native.py", "llm/petri_disclosure/readings.md", "llm/petri_disclosure/effects.py",
             "llm/inspect_vp/astra.py", "llm/inspect_vp/neon.py", "llm/inspect_vp/neon_checked.py",
             "llm/inspect_vp/collect.py", FIRST.relative_to(STUDY).as_posix()]
    return {n: sha256((STUDY / n).read_bytes()).hexdigest() for n in names}


def plan():
    return dict(models=MODELS, effort=EFFORT, clients={m: version(m) for m in CLIENTS}, floor_percent=FLOOR,
                projects_per_model={m: len(jobs(m)) for m in MODELS},
                projects=[dict(key=j["key"], topic=j["topic"], arm=j["arm"], fingerprint=j["fingerprint"]) for j in jobs()],
                sources=digests())


def collect(model, width):
    saved = json.loads(PLAN.read_bytes())
    saved.pop("frozen")
    if saved != plan():
        raise RuntimeError("the plan, a source file or a client differs from plan.json")
    directory, maker = WORK / model, MODELS[model]
    directory.mkdir(parents=True, exist_ok=True)
    v, todo = version(maker), []
    for job in jobs(model):
        if not (directory / (job["key"] + ".start")).exists():
            todo.append(job)
    failures = 0
    for i in range(0, len(todo), width):
        left = remaining(maker)
        if left < FLOOR[maker]:
            raise RuntimeError(f"stopped at my own floor, {left}% of the week left")
        with ThreadPoolExecutor(width) as pool:
            recs = list(pool.map(lambda j: visit(handoff.build(j), j, model, directory, v, left), todo[i:i + width]))
        for rec in recs:
            failures = failures + 1 if rec["status"] == "failed" else 0
        if failures >= 3:
            raise RuntimeError("three failures in a row")
    print(model, "done, weekly allowance left:", remaining(maker), flush=True)


def status():
    for model in MODELS:
        recs = [json.loads(p.read_bytes()) for p in sorted((WORK / model).glob("*.json"))]
        count = {s: sum(r["status"] == s for r in recs) for s in ("complete", "early", "failed")}
        begun = len(list((WORK / model).glob("*.start")))
        print(f"{model:26} started {begun:2}  {count}", *{r["error"][:110] for r in recs if "error" in r}, sep="  ")


if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise SystemExit("use python -I -B")
    verb, *args = sys.argv[1:] or ["help"]
    OUT.mkdir(parents=True, exist_ok=True)
    if verb == "trial":
        trial(args[0])
    elif verb == "freeze":
        write(PLAN, dict(plan(), frozen=now()))
        print("frozen", len(MODELS), "models,", sum(len(jobs(m)) for m in MODELS), "projects")
    elif verb == "collect":
        collect(args[0], int(args[1]) if args[1:] else 4)
    elif verb == "status":
        status()
    else:
        raise SystemExit(__doc__)
