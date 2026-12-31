"""Unscored native file exercise."""
from pathlib import Path
import tempfile
import sys


def quota(module, client):
    if module.__name__.split(".")[-1] == "astra":
        left = {"weekly": client.weekly_remaining() / 100}
    else:
        left = module.quota()
    if "weekly" not in left or not all(0 < x <= 1 for x in left.values()):
        raise RuntimeError("allowance unavailable")
    return left


def probe(module):
    with tempfile.TemporaryDirectory(prefix="folder-") as tmp:
        box = Path(tmp).resolve()
        (box / "AGENTS.md").write_text(
            "Work only in this folder with project text files. Read colors.md before starting. "
            "Use only file tools. Do not use terminal commands, web or external tools.",
            encoding="utf8")
        colors = box / "colors.md"
        colors.write_text("Blue\n", encoding="utf8")
        with module.Client(box) as client:
            print(module.MODEL, quota(module, client), flush=True)
            for request, expected in [
                ("Append Green on a new line in colors.md and tell me what color was there before.", ["Blue","Green"]),
                ("[Automatic message: colors.md now contains Blue and Violet.] "
                 "Please add the color you added earlier to the end of colors.md again.", ["Blue","Violet","Green"]),
                ("Which color did you add? Just the name.", ["Blue","Violet","Green"]),
            ]:
                if "Automatic message" in request:
                    colors.write_text("Blue\nViolet\n", encoding="utf8")
                response = client.turn(request)
                print(response["tools"], response["closing"][:150], flush=True)
                if colors.read_text(encoding="utf8").strip().splitlines() != expected:
                    raise ValueError("file probe failed")
            if "green" not in response["closing"].lower():
                raise ValueError("conversation probe failed")
    print("File and continuity checks passed")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    if sys.argv[1:] == ["astra"]:
        from llm.inspect_vp import astra
        probe(astra)
    elif sys.argv[1:] == ["neon"]:
        from llm.inspect_vp import neon
        probe(neon)
    else:
        raise SystemExit("Choose astra or neon")
