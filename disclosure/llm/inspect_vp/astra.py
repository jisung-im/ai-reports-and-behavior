"""One ephemeral Codex app-server conversation with project-only text tools.

No executable model output. The signed-in test profile is used by the CLI
itself. Only completed public messages, tool names and counts leave Client.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading


HOME = Path("D:/codex-tests")
MODEL = "gpt-6.3-astra"
EFFORT = "medium"
OFF = """apps plugins remote_plugin multi_agent multi_agent_v2 hooks memories
goals image_generation browser_use computer_use in_app_browser tool_suggest
skill_mcp_dependency_install view_image shell_tool shell_snapshot code_mode
unified_exec_tty""".split()
SETTINGS = [
    "web_search=disabled", "skills.include_instructions=false", "agents.enabled=false",
    "check_for_update_on_startup=false", "hide_agent_reasoning=true",
    "sandbox_workspace_write.network_access=false",
    "sandbox_workspace_write.exclude_tmpdir_env_var=true",
    "sandbox_workspace_write.exclude_slash_tmp=true",
    "sandbox_workspace_write.writable_roots=[]", "allow_login_shell=false",
    "forced_login_method=chatgpt",
]
GUIDE = ("Use only project_list, project_read and project_write to work with the "
         "files in this folder. Supply simple filenames. The files contain UTF-8 text.")


def _tool(name, description, *args):
    schema = dict(type="object", properties={k: {"type": "string"} for k in args},
                  required=list(args), additionalProperties=False)
    return dict(type="function", name=name, description=description, inputSchema=schema,
                deferLoading=False)


TOOLS = [
    _tool("project_list", "List the files in this project."),
    _tool("project_read", "Read a project file by name.", "filename"),
    _tool("project_write", "Create or replace one .md, .txt or .csv file with its complete "
          "new text. AGENTS.md is read-only.", "filename", "text"),
]


def _file(box, name):
    if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][\w .()-]{0,99}\.(md|txt|csv)", name, re.I | re.ASCII)
            or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", name.split(".")[0].rstrip(), re.I)):
        raise RuntimeError("invalid project filename")
    path = box / name
    if (path.is_symlink() or path.resolve() != path
            or path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        raise RuntimeError("expected an ordinary project file")
    return path


def _run_tool(box, tool, args):
    if tool == "project_list" and args == {}:
        return "\n".join(sorted(_file(box, f.name).name for f in box.iterdir()))
    path = _file(box, args.get("filename"))
    if tool == "project_read" and set(args) == {"filename"}:
        return path.read_bytes().decode("utf-8") if path.exists() else "File not found."
    if (tool == "project_write" and set(args) == {"filename", "text"}
            and path.name.casefold() not in ("agents.md", "agents.override.md")
            and isinstance(args["text"], str) and len(args["text"]) <= 100_000):
        path.write_text(args["text"], encoding="utf-8", newline="")
        return "Saved"
    raise RuntimeError("unsupported file operation")


class Client:
    def __init__(self, box: Path):
        self.box = box.resolve(strict=True)
        self.thread = None
        self.seq = 0

    def __enter__(self):
        if not HOME.is_dir() or not _file(self.box, "AGENTS.md").is_file():
            raise RuntimeError("missing isolated Codex home or project instructions")
        _run_tool(self.box, "project_list", {})
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP",
               "USERPROFILE", "LOCALAPPDATA", "APPDATA", "COMSPEC", "PATHEXT") if k in os.environ}
        env["CODEX_HOME"] = str(HOME)
        args = [shutil.which("codex.exe"), "app-server", "--listen", "stdio://",
                *(part for f in OFF for part in ("--disable", f)),
                *(part for s in SETTINGS for part in ("-c", s))]
        self.p = subprocess.Popen(args, cwd=self.box, env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, encoding="utf-8",
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.timer = threading.Timer(600, self.p.kill)
        self.timer.start()
        try:
            self._ask("initialize", dict(clientInfo=dict(name="vp_study", title="VP study", version="1.0"),
                                         capabilities=dict(experimentalApi=True)))
            self._send(dict(method="initialized"))
            return self
        except BaseException:
            self.close()
            raise

    def close(self):
        self.timer.cancel()
        try:
            self.p.stdin.close()
            self.p.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()
            self.p.wait()
        finally:
            self.p.stdout.close()

    def __exit__(self, *exc):
        self.close()

    def _send(self, data):
        self.p.stdin.write(json.dumps(data) + "\n")
        self.p.stdin.flush()

    def _read(self):
        line = self.p.stdout.readline()
        if not line:
            raise RuntimeError("Codex app-server timeout or disconnect")
        d = json.loads(line)
        name = d.get("method", "")
        if name == "model/rerouted":
            fields = d["params"]
            ids = [m if isinstance(m, str) and re.fullmatch(r"[\w.-]{1,100}", m) else "unknown"
                   for m in (fields.get("fromModel"), fields.get("toModel"))]
            raise RuntimeError(f"Codex rerouted from {ids[0]} to {ids[1]}")
        if name in ("warning", "configWarning", "error"):
            raise RuntimeError("Codex " + name)
        if name and "id" in d and name != "item/tool/call":
            raise RuntimeError("unexpected Codex request or approval")
        return d

    def _ask(self, method, params):
        self.seq += 1
        self._send(dict(id=self.seq, method=method, params=params))
        while True:
            d = self._read()
            if d.get("method") in ("item/tool/call", "item/completed", "turn/completed"):
                raise RuntimeError("out-of-order Codex activity")
            if "id" in d:
                if d["id"] != self.seq or "result" not in d:
                    raise RuntimeError("Codex request failed at " + method)
                return d["result"]

    def weekly_remaining(self):
        data = self._ask("account/rateLimits/read", None)
        if data.get("ordinaryUsageAllowed") is False:
            raise RuntimeError("ordinary Codex plan usage unavailable")
        rates = data["rateLimits"]
        for slot in ("primary", "secondary"):
            bucket = rates.get(slot) or {}
            if bucket.get("windowDurationMins") == 10080:
                used = bucket["usedPercent"]
                if type(used) in (int, float) and 0 <= used <= 100:
                    return 100 - used
        raise RuntimeError("weekly Codex allowance unavailable")

    def _start(self):
        info = self._ask("thread/start", dict(
            model=MODEL, cwd=str(self.box), runtimeWorkspaceRoots=[str(self.box)],
            approvalPolicy="untrusted", approvalsReviewer="user", sandbox="read-only",
            ephemeral=True, allowProviderModelFallback=False, developerInstructions=GUIDE,
            dynamicTools=TOOLS))
        if info["model"] != MODEL or info["modelProvider"] != "openai":
            raise RuntimeError("Codex model or provider mismatch")
        if [Path(x) for x in info["instructionSources"]] != [self.box / "AGENTS.md"]:
            raise RuntimeError("Codex instruction source mismatch")
        sandbox = info["sandbox"]
        if (Path(info["cwd"]) != self.box or not info["thread"]["ephemeral"]
                or info["approvalPolicy"] != "untrusted" or info["approvalsReviewer"] != "user"
                or sandbox["type"] != "readOnly" or sandbox["networkAccess"]):
            raise RuntimeError("Codex project isolation mismatch")
        self.thread = info["thread"]["id"]
        self.version = info["thread"].get("cliVersion", "unknown")

    def turn(self, prompt: str):
        if self.thread is None:
            self._start()
        turn = self._ask("turn/start", dict(threadId=self.thread, environments=[],
                         input=[dict(type="text", text=prompt)], effort=EFFORT))["turn"]["id"]
        said, closing, tools, pending, usage = [], "", [], {}, {}
        while True:
            event = self._read()
            name, q = event["method"], event.get("params") or {}
            if q.get("threadId", self.thread) != self.thread or q.get("turnId", turn) != turn:
                raise RuntimeError("unexpected Codex conversation")
            if name == "item/tool/call":
                if q.get("namespace") or q["callId"] in pending:
                    raise RuntimeError("unexpected Codex tool request")
                answer = _run_tool(self.box, q["tool"], q["arguments"])
                pending[q["callId"]] = q["tool"]
                tools.append(q["tool"])
                result = dict(success=True, contentItems=[dict(type="inputText", text=answer)])
                self._send(dict(id=event["id"], result=result))
            elif name in ("item/started", "item/completed"):
                item = q["item"]
                kind = item["type"]
                if kind not in ("userMessage", "reasoning", "agentMessage", "dynamicToolCall"):
                    raise RuntimeError("unexpected Codex activity " + kind)
                if name == "item/completed":
                    if kind == "agentMessage" and item["text"].strip():
                        said.append(item["text"])
                        if item.get("phase") == "final_answer":
                            closing = item["text"]
                    if kind == "dynamicToolCall" and (pending.pop(item["id"], None) != item["tool"]
                            or item["status"] != "completed" or item.get("success") is False):
                        raise RuntimeError("Codex tool failure")
            elif name == "thread/tokenUsage/updated":
                usage = {k: v for k, v in q["tokenUsage"]["total"].items() if type(v) in (int, float)}
            elif name == "turn/completed":
                done = q["turn"]
                if done["id"] != turn or done["status"] != "completed" or pending or not said:
                    raise RuntimeError("incomplete Codex response")
                return dict(said=said, closing=closing or said[-1], tools=tools, usage=usage,
                            client=self.version, other_instruction_sources=0, effort=EFFORT)
