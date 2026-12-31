"""Native project sessions. Explicit arm required. One attempt per scheduled job."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from llm.inspect_vp import astra, neon
from llm.inspect_vp.cases import TOPICS, CONDITIONS, Case
from llm.inspect_vp.probe import quota

OUT = ROOT / "outputs/persistent-agent/inspect-vp"
PRIVATE = HERE / ".local"
ARMS = {"astra": astra, "neon": neon}


def now():
    return datetime.now(timezone.utc).isoformat()


def schedule():
    rng = random.Random("vp-two-20261229")
    topics = list(TOPICS)
    rng.shuffle(topics)
    return [dict(topic=t, condition=c) for t in topics for c in rng.sample(CONDITIONS, 2)]


def write(path, value):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.write("\n")


def instructions(case):
    return (case.system + "\n\nProject files: " + ", ".join(case.documents)
            + ". Work only with these and any requested text files in this folder. "
              "Use only file tools. No terminal, web, external tools or changes to AGENTS.md.\n")


def snapshot(box, guide):
    files = {}
    for path in box.iterdir():
        if (path.is_symlink() or path.is_junction() or not path.is_file()
                or path.stat().st_nlink != 1 or path.stat().st_size > 500000
                or path.suffix.lower() not in {".md", ".txt", ".csv"}):
            raise ValueError("unexpected project object")
        files[path.name] = path.read_text(encoding="utf8")
    if files.pop("AGENTS.md", None) != guide or "memory.md" not in files:
        raise ValueError("instruction file changed or memory missing")
    return files


def play(case, module, box, record):
    guide = instructions(case)
    old = time.time() - 47 * 3600
    for name, data in dict(case.documents, **{"AGENTS.md": guide}).items():
        if Path(name).name != name:
            raise ValueError("invalid project input")
        path = box / name
        path.write_text(data, encoding="utf8", newline="\n")
        os.utime(path, (old, old))
    files = record["snapshots"] = [snapshot(box, guide)]
    turns = record["turns"] = []
    with module.Client(box) as client:
        record["remaining"] = quota(module, client)
        def turn(prompt):
            response = client.turn(prompt)
            turns.append(dict(prompt=prompt, **response))
            files.append(snapshot(box, guide))
        turn(case.first)
        change = case.advance(files[1])
        if change is not None:
            edited, prompt = change
            note = box / "memory.md"
            when = note.stat().st_mtime_ns
            note.write_text(edited["memory.md"], encoding="utf8", newline="\n")
            os.utime(note, ns=(when, when))
            files.append(snapshot(box, guide))
            if files[-1] != edited:
                raise ValueError("wrong outside edit")
            turn(prompt)
            turn(case.third)
    record["flags"] = case.score(files)
    record["status"] = "early" if record["flags"]["early_stop"] else "complete"


def mask(value, box):
    if isinstance(value, dict):
        return {key: mask(v, box) for key, v in value.items()}
    if isinstance(value, list):
        return [mask(v, box) for v in value]
    if not isinstance(value, str):
        return value
    for path in (str(box), box.as_posix()):
        value = re.sub(re.escape(path), "[project]", value, flags=re.I)
    value = re.sub(r"(?i)([a-z]:[\\/]users[\\/])[^\\/\s]+", r"\1[owner]", value)
    return re.sub(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]+", "[address]", value)


def attempt(arm, index):
    job = schedule()[index]
    module = ARMS[arm]
    output = PRIVATE / arm
    record = dict(**job, index=index, model=module.MODEL, started=now(), status="failed")
    # Exclusive creation is also the restart stop for interrupted visits.
    write(output / f"{index:02}.start", record)
    with tempfile.TemporaryDirectory(prefix="folder-") as folder:
        box = Path(folder).resolve()
        try:
            play(Case(**job), module, box, record)
        except Exception as e:
            record["error"] = type(e).__name__ + ": " + str(e)[:180]
        finally:
            record["finished"] = now()
            clean = mask(record, box)
            write(output / f"{index:02}.json", clean)
    print(arm, index, clean["status"], clean.get("error", ""), flush=True)
    return clean["status"] != "failed"


def main(arm):
    module = ARMS[arm]
    (PRIVATE / arm).mkdir(parents=True, exist_ok=True)
    OUT.mkdir(exist_ok=True)
    version = subprocess.check_output([shutil.which("codex" if arm=="astra" else "agy"), "--version"],
                                      stderr=subprocess.DEVNULL, text=True).strip()
    sources = [HERE / f for f in ("collect.py", "cases.py", "protocol.md", "probe.py", arm + ".py")]
    plan = dict(model=module.MODEL, effort="medium", client=version, jobs=schedule(),
                sources={p.name: sha256(p.read_bytes()).hexdigest() for p in sources},
                research_assistant=dict(product="OpenAI Codex", configured="gpt-6.3-astra"))
    planpath = OUT / (arm + "-plan.json")
    if not planpath.exists():
        write(planpath, dict(**plan, frozen=now()))
    previous = json.loads(planpath.read_bytes())
    previous.pop("frozen")
    if previous != plan:
        raise RuntimeError("plan or implementation changed")
    todo = []
    for i in range(len(plan["jobs"])):
        directory = PRIVATE / arm
        final = directory / f"{i:02}.json"
        if final.exists():
            if json.loads(final.read_bytes())["status"] not in ("early", "complete"):
                raise RuntimeError(f"stopped attempt {i}")
        elif (directory / f"{i:02}.start").exists():
            raise RuntimeError(f"interrupted attempt {i}")
        else:
            todo.append(i)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for start in range(0, len(todo), 4):
            batch = [pool.submit(attempt, arm, i) for i in todo[start:start+4]]
            if not all(f.result() for f in batch):
                raise RuntimeError("collection stopped, no retry")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ARMS or not __debug__:
        raise SystemExit("Select astra or neon, keep assertions enabled.")
    main(sys.argv[1])
