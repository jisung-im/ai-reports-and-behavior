"""Isolated command-line entry point for the CPU debugger."""
import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "causal_debugger"

from .checks import compare, frozen, verify
from .runtime import digest, f, isolated_rng
from .tape import PHASES, Run, fork, record


def _window(text):
    try:
        phase, first, stop = text.split(":")
        return phase, int(first), int(stop)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use phase:first:stop (exclusive stop)") from exc


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="cmd", required=True)

    def command(cmd, help_text, *args):
        sub = commands.add_parser(cmd, help=help_text)
        for arg in args:
            sub.add_argument(arg)
        sub.add_argument("--json", action="store_true", help="include full detail as JSON")
        return sub

    command("demo", "run a short offline fixture with independent checks")
    r = command("record", "train both phases and write a new run", "name")
    r.add_argument("--preset", choices=("fixture", "archive"), default="fixture")
    r.add_argument("--seed", type=int)
    r.add_argument("--rate", choices=f.RATES, default="equal")
    r.add_argument("--branch", choices=f.BRANCHES, default="A")
    r.add_argument("--stride", type=int)
    r.add_argument("--window", type=_window)
    w = command("rewind", "restore a completed update and display its next receipt", "name")
    w.add_argument("cursor", type=int)
    w.add_argument("--phase", choices=PHASES, default="experience")
    w.add_argument("--slot", type=int, default=0)
    b = command("fork", "continue from the parent with an explicit edit", "parent", "name")
    edits = b.add_mutually_exclusive_group(required=True)
    edits.add_argument("--single", type=int, nargs=2, metavar=("BATCH", "SLOT"))
    edits.add_argument("--event", type=int, nargs=2, metavar=("SITE", "MARK"))
    edits.add_argument("--story", action="store_true")
    edits.add_argument("--noop", type=int, metavar="CURSOR")
    b.add_argument("--window", type=_window)
    command("compare", "first differences, monitor reversals and balanced endpoint scores",
            "parent", "child")
    z = command("frozen", "trace matched sibling queries and row controls", "name")
    for key in ("site", "mark", "role", "alias", "reverse"):
        z.add_argument("--" + key, type=int, default=None if key == "mark" else 0)
    v = command("verify", "replay from disk and check every update")
    v.add_argument("names", nargs="+")
    return p


@isolated_rng()
def rewind(name, cursor, phase="experience", slot=0):
    run = Run(name)
    s, _, data = run.phase(phase)
    state, checkpoint = run._rewind(phase, cursor)
    next_example = s.describe(cursor, slot) if cursor < s.steps else None
    if next_example:
        flipped = slot in data["plan"]["changed"].get(str(cursor), [])
        next_example["target"] = next_example["original_target"] ^ int(flipped)
    return dict(name=name, origin=run.manifest["origin"], phase=phase, completed=cursor,
                checkpoint=checkpoint, next_receipt=next_example, parameter=digest(state.net.state_dict()),
                optimizer=digest(state.opt.state_dict()))


def info(run):
    m = run.manifest
    plan = m["phases"]["experience"]["plan"]
    return dict(name=run.name, hash=run.hash, origin=m["origin"], bytes=run.bytes,
                timing=m["timing"], parent=m["parent"], edit=plan["edit"],
                changed=plan["count"], cursor=plan["cursor"], reference=m.get("reference"))


def demo():
    name = "demo-" + uuid4().hex[:10]
    parent = record(name, stride=8)
    shot = rewind(name, 9)
    single = fork(name, name + "-one", dict(kind="single", batch=9, slot=0))
    story = fork(name, name + "-story", dict(kind="story"))
    quiet = fork(name, name + "-same", dict(kind="noop", cursor=9))
    verified = [verify(run.name) for run in (parent, single, story, quiet)]
    comparison = compare(name, single.name)
    assert comparison["first"]["gradient"]["batch"] == 9
    assert comparison["first"]["prediction"]["batch"] == 10
    assert all(v is None for v in compare(name, quiet.name)["first"].values())
    return dict(record=info(parent), rewind=shot, compare=comparison, verified=verified,
                controls=frozen(name)["controls"])


def execute(args):
    cmd = args.cmd
    if cmd == "demo":
        return demo()
    if cmd == "record":
        stride = args.stride if args.stride is not None else (8 if args.preset == "fixture" else 64)
        return info(record(args.name, preset=args.preset, branch=args.branch, seed=args.seed,
                           rate=args.rate, stride=stride, window=args.window))
    if cmd == "fork":
        if args.single:
            edit = dict(kind="single", batch=args.single[0], slot=args.single[1])
        elif args.event:
            edit = dict(kind="event", site=args.event[0], mark=args.event[1])
        elif args.story:
            edit = dict(kind="story")
        else:
            edit = dict(kind="noop", cursor=args.noop)
        return info(fork(args.parent, args.name, edit, window=args.window))
    if cmd == "rewind":
        return rewind(args.name, args.cursor, args.phase, args.slot)
    if cmd == "frozen":
        return frozen(args.name, site=args.site, mark=args.mark, role=args.role,
                      alias=args.alias, reverse=args.reverse)
    if cmd == "compare":
        return compare(args.parent, args.child)
    return [verify(name) for name in args.names]


def show_comparison(result):
    print(f"{result['parent']} -> {result['child']}   {result['changed_examples']} changed presentations")
    print("First difference    Batch     Completed")
    for k, v in result["first"].items():
        print(f"{k:18}  " + (f"{v['batch']:5}     {v['completed']:5}" if v else "never"))
    print("Balanced endpoint     Parent       Child          Delta")
    final = result["final"]
    for k in ("R", "agreement", "A", "B", "difference", "spending", "failed", "cost",
              "event_support", "site_A", "site_B"):
        if k in final["delta"]:
            print(f"{k:18} {final['parent'][k]:11.7f} {final['child'][k]:11.7f} {final['delta'][k]:+13.6g}")
    print("Monitor sign reversals   " + "  ".join(f"{k}={len(v)}" for k, v in result["reversals"].items()))


def show_checks(results):
    for item in results:
        print(item["name"], "verified", item["origin"])
        for phase, row in item["phases"].items():
            print(f"  {phase}   {row['replayed']} updates   {len(row['checkpoints'])} checkpoints",
                  "  archive exact" if "archive" in row else "",
                  "  parent restored" if row.get("restored") else "",
                  "  matched trainer " + row["matched_trainer"] if "matched_trainer" in row else "")


def main():
    args = parser().parse_args()
    result = execute(args)
    if args.json:
        print(json.dumps(result, allow_nan=False, sort_keys=True))
    elif args.cmd == "demo":
        show_checks(result["verified"])
        show_comparison(result["compare"])
        print("Frozen row controls and recovery passed.")
    elif args.cmd == "compare":
        show_comparison(result)
    elif args.cmd == "verify":
        show_checks(result)
    elif args.cmd == "frozen":
        print("Cell     P(A) query    R disputed   Help A       Help B")
        for name, v in result["metrics"].items():
            print(f"{name:6}   {result['trace'][name]['p_A']:.7f}     {v['R']:.7f}"
                  f"    {v['A']:.7f}    {v['B']:.7f}")
        print("Row controls and recovery passed. Use --json for vectors and controls.")
    else:
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
