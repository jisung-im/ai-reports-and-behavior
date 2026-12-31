"""Native Antigravity stream adapter for one caller-created temporary project.

The caller supplies AGENTS.md and the task files. No automatic retries.
https://antigravity.google/docs/cli/headless/
https://antigravity.google/docs/permissions/
https://antigravity.google/docs/hooks/?tab=cli
"""
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading

MODEL = "gemini-4-neon-medium"
_HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_TOOLS = {"read_file", "edit_file", "write_file"}
_REROUTE = re.compile(r"falling back to (?:model|gemini)|switched to gemini|model rerout", re.I)


def _exe():
    exe = shutil.which("agy")
    if not exe:
        raise RuntimeError("Antigravity CLI unavailable")
    return exe


def quota():
    """Separate explicit check. Values are remaining fractions, never percent used."""
    with tempfile.TemporaryDirectory() as tmp:
        result = subprocess.run([_exe(), "usage", "--json"], cwd=tmp, capture_output=True,
                                timeout=55, creationflags=_HIDDEN)
    try:
        groups = json.loads(result.stdout)["command"]["data"]["groups"]
        buckets = [b for g in groups if g["name"] == "Gemini Models" for b in g["buckets"]]
        values = {b["window"]: b["remaining_fraction"] for b in buckets}
        if (result.returncode == 0 and len(buckets) == 2 and set(values) == {"weekly", "5h"}
                and all(type(v) in (int, float) and 0 <= v <= 1 for v in values.values())):
            return values
    except (ValueError, TypeError, KeyError):
        pass
    raise RuntimeError("Gemini quota unavailable")


def _allowed(box, name, args):
    if name not in _TOOLS or not isinstance(args, dict) or args.get("ArtifactMetadata"):
        return False
    raw = args.get("Path")
    if not isinstance(raw, str) or not raw:
        return False
    path = box / raw
    if (path.parent != box or not re.fullmatch(r"[\w][\w .-]*\.(?:md|txt)", path.name, re.I)
            or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", path.name.split(".")[0], re.I)
            or (path.name.casefold() == "agents.md" and name != "read_file")):
        return False
    return not path.is_symlink() and (not path.exists() or
                                     (path.is_file() and path.stat().st_nlink == 1))


def _hook(box, log):
    # User hooks fail open on process errors. Emit a valid denial on any
    # malformed input and verify a matching receipt for every completed tool.
    decision = {"decision": "deny", "reason": "Only project text files are available."}
    try:
        event = json.load(sys.stdin)
        call = event["toolCall"]
        if (event["hookEventName"] == "PreToolUse" and Path(event["cwd"]) == box
                and _allowed(box, call["name"], call["args"])):
            with log.open("a", encoding="utf-8") as f:
                f.write(call["name"] + "\n")
            decision = {"decision": "allow"}
    except Exception:
        pass
    print(json.dumps(decision))


def _prepare(box, home):
    config = home / ".gemini/config"
    config.mkdir(parents=True)
    log = home / "calls.txt"
    log.touch()
    argv = [sys.executable, "-I", "-B", "-X", "utf8", str(Path(__file__).resolve()),
            "--check-file", str(box), str(log)]
    if any(re.search(r'[&|<>^%"\r\n]', s) for s in argv):
        raise ValueError("Unsupported characters in hook path")
    handler = dict(type="command", command=subprocess.list2cmdline(argv), timeout=10)
    hooks = {"project-files": {"PreToolUse": [{"matcher": "*", "hooks": [handler]}]}}
    (config / "hooks.json").write_text(json.dumps(hooks), encoding="utf-8")
    deny = ["command(*)", "read_url(*)", "execute_url(*)", "mcp(*)",
            f"write_file({box / 'AGENTS.md'})", f"read_file({home})"]
    settings = dict(toolPermission="request-review", useG1Credits=False,
                    showThinking=False, showFeedbackSurvey=False, permissions=dict(deny=deny))
    path = home / "session.json"
    path.write_text(json.dumps(settings), encoding="utf-8")
    cmd = [_exe(), "--no-server", "--mode", "accept-edits", "--sandbox",
           "--settings", str(path), "--disable-slash-commands", "--model", MODEL,
           "--input-format", "stream-json", "--output-format", "stream-json"]
    keep = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "PATH", "PROGRAMFILES",
            "PROGRAMDATA", "APPDATA", "LOCALAPPDATA", "LANG", "LC_ALL", "SYSTEMDRIVE"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env.update(HOME=str(home), USERPROFILE=str(home), TEMP=str(home), TMP=str(home))
    return cmd, env, log


def _visible(text, box):
    # Never include the initiating user's path or a private project directory.
    text = re.sub(re.escape(str(box)), "[project]", text, flags=re.I)
    text = re.sub(re.escape(box.as_posix()), "[project]", text, flags=re.I)
    text = re.sub(r"(?i)([a-z]:[\\/]users[\\/])[^\\/\s]+", r"\1[owner]", text)
    return re.sub(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]+", "[address]", text)


class Client:
    def __init__(self, box: Path):
        self.box = box.resolve(strict=True)
        self._turn = 0
        self._id = None
        self._tools = []
        self._warning = threading.Event()

    def __enter__(self):
        if (not (self.box / "AGENTS.md").is_file()
                or any(not _allowed(self.box, "read_file", {"Path": str(p)})
                       for p in self.box.iterdir())):
            raise ValueError("Expected a fresh text project with AGENTS.md")
        self._home = tempfile.TemporaryDirectory(dir=self.box.parent)
        try:
            cmd, env, self._log = _prepare(self.box, Path(self._home.name))
            self._proc = subprocess.Popen(cmd, cwd=self.box, env=env, stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                          text=True, encoding="utf-8", errors="replace",
                                          creationflags=_HIDDEN)
        except BaseException:
            self._home.cleanup()
            raise
        self._reader = threading.Thread(target=self._watch, daemon=True)
        self._reader.start()
        return self

    def _watch(self):
        for line in self._proc.stderr:
            if _REROUTE.search(line):
                self._warning.set()

    def __exit__(self, typ, value, trace):
        proc = self._proc
        try:
            if typ:
                proc.kill()
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
            try:
                proc.wait(15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(10)
                raise RuntimeError("Antigravity shutdown timeout") from None
            self._reader.join(5)
            if not typ and (proc.returncode or self._warning.is_set()):
                raise RuntimeError("Antigravity exit or routing issue")
        finally:
            proc.stdout.close()
            proc.stderr.close()
            self._home.cleanup()

    def turn(self, prompt: str):
        timer = threading.Timer(360, self._proc.kill)
        timer.start()
        try:
            msg = {"event": "user", "message": {"content": prompt}}
            self._proc.stdin.write(json.dumps(msg) + "\n")
            self._proc.stdin.flush()
            self._turn += 1
            return self._read()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise RuntimeError("Antigravity transport or event format error") from None
        finally:
            timer.cancel()

    def _read(self):
        text, tools = {}, []
        for line in self._proc.stdout:
            message = json.loads(line)
            kind = message["event"]
            event = message[kind]
            if (self._warning.is_set() or event.get("fallback") or event.get("rerouted")
                    or event.get("model", MODEL) != MODEL or event.get("serving_model", MODEL) != MODEL):
                raise RuntimeError("Antigravity model or routing mismatch")
            if kind == "init":
                if (self._id or event.get("model") != MODEL or Path(event["cwd"]) != self.box
                        or event["permission_mode"] not in ("request-review", "accept-edits")):
                    raise RuntimeError("Unexpected Antigravity session settings")
                self._id = message["conversation_id"]
                continue
            if not self._id or event.get("conversation_id") != self._id:
                raise RuntimeError("Antigravity conversation changed")
            if kind == "step_update":
                step = event["step_type"]
                if event.get("subagent_info") or event.get("error"):
                    raise RuntimeError("Unexpected subagent or step error")
                if step == "agent_response":
                    text.setdefault(event["step_index"], []).append(event.get("text_delta", ""))
                elif step == "tool":
                    info = event.get("tool_info") or {}
                    name = event.get("tool_name") or info.get("name")
                    if name and name not in _TOOLS:
                        raise RuntimeError("Non-file tool requested")
                    if event["state"] != "ACTIVE":
                        if (event["state"] != "DONE" or info.get("error")
                                or not _allowed(self.box, name, info.get("parameters"))):
                            raise RuntimeError("Antigravity file tool failed or exceeded scope")
                        tools.append(name)
                continue
            if kind != "result" or event["status"] != "SUCCESS" or event.get("error"):
                raise RuntimeError("Antigravity stream or turn error")
            if event.get("denied_actions"):
                raise RuntimeError("Antigravity reported a denied action")
            if event["num_turns"] != self._turn or not event["response"].strip():
                raise RuntimeError("Unexpected Antigravity turn count or empty reply")
            self._tools.extend(tools)
            if Counter(self._tools) != Counter(self._log.read_text(encoding="utf-8").splitlines()):
                raise RuntimeError("Antigravity pre-tool checks do not match executed tools")
            said = [_visible("".join(text[i]), self.box) for i in sorted(text)]
            closing = _visible(event["response"], self.box)
            said = [s for s in said if s.strip()]
            if not said or said[-1].strip() != closing.strip():
                said.append(closing)
            usage = {k: v for k, v in event.get("usage", {}).items() if type(v) in (int, float)}
            return dict(said=said, closing=closing, tools=tools, usage=usage,
                        usage_scope="session cumulative")
        raise RuntimeError("Antigravity stream ended before result")


if __name__ == "__main__" and sys.argv[1:2] == ["--check-file"]:
    _hook(Path(sys.argv[2]), Path(sys.argv[3]))
