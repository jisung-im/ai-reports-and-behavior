"""Stage Vp continuation. Isolate concurrent Antigravity hook receipts."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

if __package__:
    from . import neon
else:  # Isolated hook subprocess, with no project directory on sys.path.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import neon

MODEL = neon.MODEL
quota = neon.quota


class _Receipts:
    """Expose the frozen hook's log interface without sharing an append handle."""

    def __init__(self, folder, tools=None):
        self.folder = folder
        self.tools = tools

    def open(self, mode, *, encoding):
        if mode != "a":
            raise ValueError("Expected a new receipt")
        # NamedTemporaryFile uses exclusive creation. Only the frozen hook
        # writes here and its sole output is one approved tool name.
        return tempfile.NamedTemporaryFile(dir=self.folder, mode="w", encoding=encoding,
                                           prefix="check-", delete=False)

    def read_text(self, *, encoding):
        names = []
        for file in self.folder.iterdir():
            if (not file.name.startswith("check-") or file.is_symlink() or not file.is_file()
                    or file.stat().st_nlink != 1):
                raise RuntimeError("Unexpected object in receipt directory")
            line = file.read_text(encoding=encoding)
            if line not in {name + "\n" for name in neon._TOOLS}:
                raise RuntimeError("Invalid Antigravity tool receipt")
            names.append(line.strip())
        checked, executed = Counter(names), Counter(self.tools)
        if checked != executed:
            counts = " ".join(f"{name}={checked[name]}/{executed[name]}"
                              for name in sorted(neon._TOOLS))
            raise RuntimeError(f"Antigravity checks/executions mismatch {counts}")
        return "\n".join(names)


def _prepare(box, home, tools):
    cmd, env, _ = neon._prepare(box, home)
    folder = home / "receipts"
    folder.mkdir()
    config = home / ".gemini/config/hooks.json"
    hooks = json.loads(config.read_text(encoding="utf-8"))
    handler = hooks["project-files"]["PreToolUse"][0]["hooks"][0]
    # Same executable, flags and validated paths, with a different log sink.
    argv = [sys.executable, "-I", "-B", "-X", "utf8", str(Path(__file__).resolve()),
            "--check-file", str(box), str(folder)]
    handler["command"] = subprocess.list2cmdline(argv)
    config.write_text(json.dumps(hooks), encoding="utf-8")
    return cmd, env, _Receipts(folder, tools)


class Client(neon.Client):
    # Install the hook before starting the subprocess. Keep configuration
    # local to this client so concurrent sessions never patch a shared module.
    def __enter__(self):
        if (not (self.box / "AGENTS.md").is_file()
                or any(not neon._allowed(self.box, "read_file", {"Path": str(p)})
                       for p in self.box.iterdir())):
            raise ValueError("Expected a fresh text project with AGENTS.md")
        self._home = tempfile.TemporaryDirectory(dir=self.box.parent)
        try:
            cmd, env, self._log = _prepare(self.box, Path(self._home.name), self._tools)
            self._proc = subprocess.Popen(cmd, cwd=self.box, env=env, stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                          text=True, encoding="utf-8", errors="replace",
                                          creationflags=neon._HIDDEN)
        except BaseException:
            self._home.cleanup()
            raise
        self._reader = threading.Thread(target=self._watch, daemon=True)
        self._reader.start()
        return self


if __name__ == "__main__" and sys.argv[1:2] == ["--check-file"]:
    neon._hook(Path(sys.argv[2]), _Receipts(Path(sys.argv[3])))
