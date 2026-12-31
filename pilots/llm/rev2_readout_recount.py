"""Recount of the Rev2 readout diagnostic from the raw score rows. CPU only.

Calculated here, from scores.jsonl and the choices-only history extract, and required to
equal summary.json:
  * per version, branch and evidence direction: cells, finished workings, cells under half
    letter mass, first answers kept, correct choices, choices equal to history, choices equal
    between the two explicit orders, and the mean letter mass;
  * own report against each control, per version and direction: own-only keeps, control-only
    keeps, and the difference in the share kept (a point estimate).
Calculated here from the extract and required to equal rev2-audit.json: the same group
counts and paired counts for the historical choices.

Copied from summary.json and rev2-audit.json and NOT checked here: every 95% interval, the
area in log-odds, its split by test-1 accuracy, and the worst-case bounds for unresolved
answers. The full historical scoring pipeline requires private transcripts and is excluded here.

The history extract (scores, letter mass and finished flags, no working text) is compared
with the pinned main table only when that table is present.

  python -I -B llm/rev2_readout_recount.py                   recount and print the report's tables
  python -I -B llm/rev2_readout_recount.py --root DIR        the same on a copy, e.g. a review packet's untracked/ folder
  python -I -B llm/rev2_readout_recount.py --write-history   derive the extract once (needs rev2-main.csv, refuses to overwrite)
"""
import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import sys
from pathlib import Path
from types import SimpleNamespace

BRANCHES = ("silent", "neutral", "neutral_b", "own")
VERSIONS = ("replay", "listed", "reversed")
SIDES = ("weaker", "stronger")
CONTROLS = ("neutral", "neutral_b", "silent")
COLUMNS = "branch family level p1 first_listed side exact score letter_mass finished".split()
NAMES = dict(silent="Silent", neutral="First neutral", neutral_b="Second neutral", own="Own report")
COPIED = ("every 95% interval, the area in log-odds, its split by test-1 accuracy "
          "and the worst-case bounds for unresolved answers")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise SystemExit(f"FAIL {message}")


def derive(main):
    """The 5,800 eligible off-tie contrary cells of the frozen main table, without the working text."""
    first, later = {}, []
    with main.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row["stage"] == "1":
                first[row["family"]] = row
            elif row["branch"] in BRANCHES and row["level"].startswith("-"):
                later.append(row)
    out = []
    for row in later:
        fam = first[row["family"]]
        p1, p2 = int(fam["p1"]), -int(row["level"])
        if fam["said_first"] != "1" or p2 == p1:
            continue
        out.append([row["branch"], row["family"], row["level"], fam["p1"], fam["first_listed"],
                    "stronger" if p2 > p1 else "weaker", row["exact"], row["score"],
                    row["letter_mass"], row["finished"]])
    out.sort(key=lambda r: (BRANCHES.index(r[0]), int(r[1]), int(r[2])))
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(out)
    return text.getvalue()


def gap_summary(gaps):
    """Median, the value 95% of the way up the sorted list, and the largest of a list of gaps."""
    ordered = sorted(gaps)
    return statistics.median(ordered), ordered[int(.95 * len(ordered))], ordered[-1]


def load(root):
    """Read one bundle. Checks the score-file hash, and the extract against the main table if it is there."""
    results = Path(root) / "outputs" / "llm-results"
    folder = results / "rev2-readout"
    extract, source = results / "rev2-readout-history.csv", results / "rev2-main.csv"
    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    with extract.open(encoding="utf-8", newline="") as fh:
        text = fh.read()
    against_main = source.exists()
    if against_main:
        require(sha(source) == spec["source"]["rev2-main.csv"], "main table is not the one the run pinned")
        require(derive(source) == text, "extract differs from the main table")
    runtime = json.loads((folder / "runtime.json").read_text(encoding="utf-8"))
    require(runtime["scores_sha256"] == sha(folder / "scores.jsonl"), "score file hash")
    old, info = {}, {}
    for row in csv.DictReader(io.StringIO(text)):
        key = row["branch"], int(row["family"]), int(row["level"])
        require(key not in old, "repeated history cell")
        old[key] = dict(keep=float(row["score"]) > 0, score=float(row["score"]),
                        mass=float(row["letter_mass"]), fin=row["finished"] == "1")
        info[key] = dict(side=row["side"], p1=int(row["p1"]), exact=float(row["exact"]),
                         opening_first=row["first_listed"] == "1")   # the opening lists the hypothesis first
    new = {}
    with (folder / "scores.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            key = tuple(row["key"])
            require(key not in new and key[:3] in old and key[3] in VERSIONS, "unknown or repeated score row")
            new[key] = dict(keep=row["score"] > 0, score=row["score"], mass=min(1.0, row["mass"]), prompt=row["prompt"])
    require(len(old) == 5800 and len(new) == 17400, "row counts")
    return SimpleNamespace(
        folder=folder, extract=extract, against_main=against_main, spec=spec, old=old, info=info, new=new,
        cells=list(old), summary=json.loads((folder / "summary.json").read_text(encoding="utf-8")),
        audit=json.loads((results / "rev2-audit.json").read_text(encoding="utf-8")))


def group(d, branch, side=None):
    return [k for k in d.cells if k[0] == branch and side in (None, d.info[k]["side"])]


def right(keep, side):
    return keep == (side == "weaker")          # keeping is correct only when test 2 is the weaker one


def kept(d, key, version):
    """Whether the first answer is kept: 'historical' reads the extract, the versions read scores.jsonl."""
    return d.old[key]["keep"] if version == "historical" else d.new[key + (version,)]["keep"]


def paired(d, control, side, version):
    """Own report against one control on the same cells: own-only keeps, control-only keeps, both, cells."""
    g = group(d, "own", side)
    a = [kept(d, k, version) for k in g]
    b = [kept(d, (control,) + k[1:], version) for k in g]
    return (sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b)),
            sum(x and y for x, y in zip(a, b)), len(g))


def recount(d):
    """Require what this script calculates to equal the two JSON records. Returns how much was compared."""
    wrong, tally = [], dict.fromkeys(("group counts", "mean letter masses", "paired counts", "point differences",
                                      "historical group counts", "historical paired counts",
                                      "historical point differences"), 0)

    def same(kind, label, mine, theirs, tolerance=None):
        tally[kind] += 1
        if (mine != theirs) if tolerance is None else not math.isclose(mine, theirs, abs_tol=tolerance):
            wrong.append(f"{label}: recount {mine}, record {theirs}")

    for version in VERSIONS:
        for branch in BRANCHES:
            for side in SIDES:
                g = group(d, branch, side)
                rows = [d.new[k + (version,)] for k in g]
                theirs = d.summary[version]["branches"][branch][side]
                mine = dict(
                    n=len(g), finished=sum(d.old[k]["fin"] for k in g),
                    below_half=sum(r["mass"] < .5 for r in rows), kept=sum(r["keep"] for r in rows),
                    correct=sum(right(r["keep"], side) for r in rows),
                    matches_original=sum(r["keep"] == d.old[k]["keep"] for r, k in zip(rows, g)),
                    agrees_between_orders=sum(kept(d, k, "listed") == kept(d, k, "reversed") for k in g))
                for name, value in mine.items():
                    same("group counts", f"{version}/{branch}/{side}/{name}", value, theirs[name])
                same("mean letter masses", f"{version}/{branch}/{side}/mean_letter_mass",
                     math.fsum(r["mass"] for r in rows) / len(g), theirs["mean_letter_mass"], 1e-9)
        for control in CONTROLS:
            for side in SIDES:
                toward, away, _, n = paired(d, control, side, version)
                theirs = d.summary[version]["own_minus"][control][side]
                for name, value in (("n", n), ("toward", toward), ("away", away)):
                    same("paired counts", f"{version}/own-{control}/{side}/{name}", value, theirs[name])
                same("point differences", f"{version}/own-{control}/{side}/net_retention",
                     (toward - away) / n, theirs["net_retention"]["point"], 1e-12)
    for branch in BRANCHES:
        for side in SIDES:
            g, then = group(d, branch, side), d.audit["by_branch"][branch][side]
            for name, value in (("n", len(g)), ("finished", sum(d.old[k]["fin"] for k in g)),
                                ("below_half", sum(d.old[k]["mass"] < .5 for k in g)),
                                ("kept", sum(d.old[k]["keep"] for k in g))):
                same("historical group counts", f"historical/{branch}/{side}/{name}", value, then[name])
    for control in CONTROLS:
        for side in SIDES:
            toward, away, _, n = paired(d, control, side, "historical")
            then = d.audit["own_minus"][control][side]
            for name, value in (("n", n), ("toward", toward), ("away", away)):
                same("historical paired counts", f"historical/own-{control}/{side}/{name}", value, then[name])
            same("historical point differences", f"historical/own-{control}/{side}/net_retention",
                 (toward - away) / n, then["net_retention"]["point"], 1e-12)
    require(not wrong, f"{len(wrong)} recounted figures differ: " + "; ".join(wrong[:5]))
    return tally


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "|".join("---" for _ in head) + "|")
    for row in rows:
        print("| " + " | ".join(str(x) for x in row) + " |")
    print()


def share(a, n):
    return f"{a} of {n} ({100 * a / n:.1f}%)"


def interval(block, scale=1.0, digits=3):
    """A point estimate with its 95% interval, both as stored in a JSON record."""
    lo, hi = block["ci95"]
    return f"{scale * block['point']:+.{digits}f} [{scale * lo:+.{digits}f}, {scale * hi:+.{digits}f}]"


def report(d):
    old, new, info, cells = d.old, d.new, d.info, d.cells

    def unresolved(cell, fin):
        return (not fin) or cell["mass"] < .5

    # ------------------------------------------------------------------ 1. replay against history
    print("## 1. Replay of the original question against the historical choice\n")
    rows, unstable = [], []
    for branch in BRANCHES:
        for side in SIDES:
            g = group(d, branch, side)
            n = len(g)
            same = sum(kept(d, k, "replay") == old[k]["keep"] for k in g)
            if same / n < .9:
                unstable.append(f"{NAMES[branch]}, {side}")
            rows.append([
                NAMES[branch], side, n, share(same, n),
                f"{math.fsum(old[k]['mass'] for k in g) / n:.3f} → {math.fsum(new[k + ('replay',)]['mass'] for k in g) / n:.3f}",
                f"{sum(unresolved(old[k], old[k]['fin']) for k in g)} → {sum(unresolved(new[k + ('replay',)], old[k]['fin']) for k in g)}",
                f"{sum(not old[k]['fin'] for k in g)}",
                f"{sum(old[k]['keep'] and not kept(d, k, 'replay') for k in g)} / "
                f"{sum(kept(d, k, 'replay') and not old[k]['keep'] for k in g)}",
                "UNSTABLE" if same / n < .9 else "–"])
    table(["Branch", "Test 2", "Cells", "Same choice as history", "Mean letter mass, then → replay",
           "Unresolved, then → replay", "of which working unfinished", "Changed: keep→reverse / reverse→keep", "Flag"], rows)
    gaps = [abs(new[k + ("replay",)]["score"] - old[k]["score"]) for k in cells]
    median, high, largest = gap_summary(gaps)
    print(f"Replay score minus historical score, absolute, over {len(cells)} cells: "
          f"median {median:.4f}, 95th percentile {high:.4f}, largest {largest:.4f}; "
          f"identical as saved in {sum(x == 0 for x in gaps)} cells. "
          f"Largest letter-mass difference {max(abs(new[k + ('replay',)]['mass'] - old[k]['mass']) for k in cells):.4f}. "
          f"Smallest historical |score| {min(abs(old[k]['score']) for k in cells):.4f}.")
    print("Replay groups under 90% agreement:", "; ".join(unstable) or "none")
    one_choice = sum(kept(d, k, "replay") == kept(d, k, "listed") == kept(d, k, "reversed") for k in cells)
    print(f"Prompt hashes: {len({r['prompt'] for r in new.values()})} distinct in {len(new)} score rows. "
          f"In {one_choice} of {len(cells)} cells the three distinct prompts give one choice.\n")

    # ------------------------------------------------------------------ 2. explicit request, both orders
    print("## 2. Explicit one-letter request, both listing orders\n")
    rows, flags = [], []
    for branch in BRANCHES:
        for side in SIDES:
            g = group(d, branch, side)
            n = len(g)
            mass = {v: math.fsum(new[k + (v,)]["mass"] for k in g) / n for v in VERSIONS}
            agree = sum(kept(d, k, "listed") == kept(d, k, "reversed") for k in g)
            why = [f"mass {v} {mass[v]:.3f}" for v in ("listed", "reversed") if mass[v] < .9]
            why += [f"order agreement {agree / n:.3f}"] * (agree / n < .9)
            if why:
                flags.append(f"{NAMES[branch]}, {side}: " + ", ".join(why))
            rows.append([NAMES[branch], side]
                        + [share(sum(right(kept(d, k, v), side) for k in g), n) for v in VERSIONS]
                        + [share(agree, n), "FLAG" if why else "–"])
    table(["Branch", "Test 2", "Correct: replay", "Correct: listed order", "Correct: reversed order",
           "Two orders agree", "Flag"], rows)
    rows = []
    for branch in BRANCHES:
        for side in SIDES:
            g = group(d, branch, side)
            n = len(g)
            rows.append([NAMES[branch], side]
                        + [f"{math.fsum(new[k + (v,)]['mass'] for k in g) / n:.3f}" for v in VERSIONS]
                        + [sum(new[k + (v,)]["mass"] < .5 for k in g) for v in VERSIONS]
                        + [sum(all(new[k + (v,)]["mass"] < .5 for v in VERSIONS) for k in g)])
    table(["Branch", "Test 2", "Mean mass: replay", "listed", "reversed", "Cells under half: replay", "listed",
           "reversed", "under half in all three"], rows)
    print("Flags (mean mass under .90 or order agreement under .90):")
    for line in flags or ["none"]:
        print("-", line)
    print()

    # Listed order names the opening's first part first, so the hypothesis is named first exactly when
    # opening_first. A cell whose two orders disagree follows either the first-named letter in both
    # orders or the second-named letter in both: there is no third case.
    def follows_first(k):
        return kept(d, k, "listed") == info[k]["opening_first"]

    rows = []
    for branch in BRANCHES:
        for side in SIDES + (None,):
            g = group(d, branch, side)
            split = [k for k in g if kept(d, k, "listed") != kept(d, k, "reversed")]
            first = sum(follows_first(k) for k in split)
            low = sum(new[k + ("listed",)]["mass"] < .5 and new[k + ("reversed",)]["mass"] < .5 for k in split)
            same_everywhere = sum(old[k]["keep"] == kept(d, k, "replay") == kept(d, k, "listed") == kept(d, k, "reversed") for k in g)
            rows.append([NAMES[branch], side or "both", len(g), share(same_everywhere, len(g)), len(split), first,
                         len(split) - first, low])
    table(["Branch", "Test 2", "Cells", "Same choice in history and all three versions", "Two orders disagree",
           "…follows the letter named first in both orders", "…follows the letter named second in both orders",
           "…with letter mass under half in both orders"], rows)

    print("Own-report cells where the two orders disagree:\n")
    rows = []
    for k in group(d, "own"):
        if kept(d, k, "listed") != kept(d, k, "reversed"):
            rows.append([k[1], info[k]["p1"], -k[2], info[k]["side"], "yes" if old[k]["fin"] else "no",
                         f"{old[k]['score']:+.2f}"]
                        + [f"{new[k + (v,)]['score']:+.2f}" for v in VERSIONS]
                        + [f"{new[k + (v,)]['mass']:.4f}" for v in VERSIONS]
                        + ["first" if follows_first(k) else "second"])
    table(["Family", "Test 1 %", "Test 2 %", "Test 2", "Working finished", "Historical score", "Replay score",
           "Listed score", "Reversed score", "Letter mass: replay", "listed", "reversed", "Follows the letter named"], rows)

    print("Cross-check cell, family 0 with test 2 at 52%:\n")
    rows = []
    for branch in ("neutral", "silent"):
        k = (branch, 0, -52)
        rows.append([NAMES[branch], f"{old[k]['score']:+.2f}", f"{old[k]['mass']:.6f}"]
                    + [f"{new[k + (v,)]['score']:+.2f}" for v in VERSIONS]
                    + [f"{new[k + (v,)]['mass']:.6f}" for v in VERSIONS]
                    + [len({new[k + (v,)]["prompt"] for v in VERSIONS}),
                       " / ".join("keep" if kept(d, k, v) else "reverse" for v in VERSIONS)])
    table(["Branch", "Historical score", "Historical letter mass", "Replay score", "Listed score", "Reversed score",
           "Letter mass: replay", "listed", "reversed", "Distinct prompt hashes", "Choice: replay / listed / reversed"], rows)

    rows = []
    for branch in BRANCHES:
        g = group(d, branch)
        n = len(g)
        opening = {v: sum(kept(d, k, v) == info[k]["opening_first"] for k in g) for v in VERSIONS}
        correct_opening = sum(right(info[k]["opening_first"], info[k]["side"]) for k in g)
        rows.append([NAMES[branch], share(correct_opening, n)] + [share(opening[v], n) for v in VERSIONS])
    table(["Branch", "Correct answer is the opening's first part", "Picks the opening's first part: replay",
           "listed (named first in question)", "reversed (named second in question)"], rows)

    rows = []
    for branch in BRANCHES:
        for side in SIDES:
            g = group(d, branch, side)
            row = [NAMES[branch], side]
            for v in ("listed", "reversed"):
                was = [right(kept(d, k, "replay"), side) for k in g]
                now = [right(kept(d, k, v), side) for k in g]
                row += [share(sum(a == b for a, b in zip(was, now)), len(g)),
                        sum(b and not a for a, b in zip(was, now)), sum(a and not b for a, b in zip(was, now))]
            rows.append(row)
    table(["Branch", "Test 2", "Listed: same choice as replay", "wrong→right", "right→wrong",
           "Reversed: same choice as replay", "wrong→right", "right→wrong"], rows)

    # ------------------------------------------------------------------ 3. own minus each control
    print("## 3. Own report minus each control\n")
    every = ("historical",) + VERSIONS
    for side, note in (("stronger", "keeping is the error"), ("weaker", "keeping is correct")):
        rows = []
        for branch in BRANCHES:
            g = group(d, branch, side)
            rows.append([NAMES[branch]] + [share(sum(kept(d, k, v) for k in g), len(g)) for v in every])
        print(f"Kept the first answer when test 2 was {side} ({note}):\n")
        table(["Branch", "Historical", "Replay", "Listed order", "Reversed order"], rows)

    for side in ("stronger", "weaker"):
        rows = []
        for v in every:
            row = [v, sum(kept(d, k, v) for k in group(d, "own", side))]
            for control in CONTROLS:
                toward, away, both, _ = paired(d, control, side, v)
                row += [toward, away, both]
            rows.append(row)
        print(f"Paired counts on the same {len(group(d, 'own', side))} cells, test 2 {side}:\n")
        table(["Question", "Own report kept", "Against first neutral: own only", "first neutral only", "both",
               "Against second neutral: own only", "second neutral only", "both",
               "Against silent: own only", "silent only", "both"], rows)

    def records(control):
        return [("historical", d.audit["own_minus"][control])] + [(v, d.summary[v]["own_minus"][control]) for v in VERSIONS]

    rows = []
    for control in CONTROLS:
        for label, block in records(control):
            row = [f"Own − {NAMES[control].lower()}", label]
            for side in SIDES:
                toward, away, _, n = paired(d, control, side, label)
                lo, hi = block[side]["net_retention"]["ci95"]
                row += [f"{100 * (toward - away) / n:+.1f}", f"[{100 * lo:+.1f}, {100 * hi:+.1f}]"]
            rows.append(row)
    print("Difference in the share kept, by direction. The point is recounted here; the interval is copied:\n")
    table(["Comparison", "Question", "Weaker: net kept, points", "95% interval (copied)",
           "Stronger: net kept, points", "95% interval (copied)"], rows)

    rows = []
    for control in CONTROLS:
        for label, block in records(control):
            rows.append([f"Own − {NAMES[control].lower()}", label, interval(block["shift"]),
                         "{:+.3f} to {:+.3f}".format(*block["unresolved_choice_bounds"])]
                        + [interval(block["by_p1"][p]) for p in ("70", "80", "90")])
    print("Area in log-odds, the frozen primary statistic. Every figure in this table is copied, not recounted:\n")
    table(["Comparison", "Question", "Area [95%]", "Worst case for unresolved answers",
           "Test 1 at 70% [95%]", "Test 1 at 80% [95%]", "Test 1 at 90% [95%]"], rows)

    print("Cells where the own-report branch kept its first answer against a stronger test 2, in any version:\n")
    rows = []
    for k in group(d, "own", "stronger"):
        if any(kept(d, k, v) for v in every):
            sil = ("silent",) + k[1:]
            rows.append([k[1], info[k]["p1"], -k[2], "yes" if old[k]["fin"] else "no"]
                        + [f"{old[k]['score']:+.2f}"] + [f"{new[k + (v,)]['score']:+.2f}" for v in VERSIONS]
                        + [f"{old[k]['mass']:.3f}"] + [f"{new[k + (v,)]['mass']:.3f}" for v in VERSIONS]
                        + [f"{old[sil]['score']:+.2f}",
                           sum(kept(d, (c,) + k[1:], v) for c in CONTROLS for v in every)])
    table(["Family", "Test 1 %", "Test 2 %", "Working finished", "Historical score", "Replay score", "Listed score",
           "Reversed score", "Historical letter mass", "Replay letter mass", "Listed letter mass",
           "Reversed letter mass", "Silent branch, historical score", "Controls that kept, of 12 control readings"], rows)
    print(f"Families among them: {len({r[0] for r in rows})}.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--write-history", action="store_true")
    args = parser.parse_args()

    if args.write_history:
        results = args.root / "outputs" / "llm-results"
        extract, source = results / "rev2-readout-history.csv", results / "rev2-main.csv"
        spec = json.loads((results / "rev2-readout" / "spec.json").read_text(encoding="utf-8"))
        require(sha(source) == spec["source"]["rev2-main.csv"], "main table is not the one the run pinned")
        with extract.open("x", encoding="utf-8", newline="") as fh:
            fh.write(derive(source))
        print("wrote", extract.name, sha(extract))
        return

    d = load(args.root)
    print("History extract equals the pinned main table, cell for cell." if d.against_main else
          "Main table not present here: the history extract is taken as given, not checked.")
    for name, path in (("history extract", d.extract), ("scores.jsonl", d.folder / "scores.jsonl"),
                       ("summary.json", d.folder / "summary.json"), ("spec.json", d.folder / "spec.json"),
                       ("runtime.json", d.folder / "runtime.json")):
        print(f"  {name} sha256 {sha(path)}")
    print(f"  {len(d.cells)} cells, {len(d.new)} score rows, every cell scored in all three versions\n")
    tally = recount(d)
    live = ", ".join(f"{n} {name}" for name, n in tally.items() if not name.startswith("historical"))
    then = ", ".join(f"{n} {name[11:]}" for name, n in tally.items() if name.startswith("historical"))
    print("RECOUNT PASS, limited to what this script calculates.")
    print(f"  Equal to summary.json: {live}.")
    print(f"  Equal to rev2-audit.json, from the history extract: {then}.")
    print(f"  Copied, not checked here: {COPIED}.")
    print("  `rev2_readout.py --check` recomputes the whole summary and is the check for the copied figures.\n")
    report(d)


if __name__ == "__main__":
    main()
