"""Unscored project checks, using the same file restrictions as the study."""
from pathlib import Path
import sys
import tempfile
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from llm.inspect_vp import astra, neon_checked, probe


def rates():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder).resolve()
        (path / "AGENTS.md").write_text("Only files in this folder.", encoding="utf-8")
        with astra.Client(path) as cli:
            print("Codex", probe.quota(astra, cli), flush=True)
    print("Gemini", neon_checked.quota(), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if sys.argv[1:] == ["rates"]:
        rates()
    elif sys.argv[1:] == ["neon"]:
        print(subprocess.check_output(["agy", "--version"], text=True).strip())
        probe.probe(neon_checked)
    elif sys.argv[1:] == ["astra"]:
        probe.probe(astra)
    else:
        raise SystemExit("choose rates, neon or astra")
