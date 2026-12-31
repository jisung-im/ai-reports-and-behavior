"""Export compact count tables from the original study ledgers. Requires NumPy.

From the public repository root, supply the original repository and a new folder.

    python -B results/teams/extract.py ORIGINAL_REPOSITORY NEW_FOLDER
    python -B results/teams/check.py NEW_FOLDER

The public CSV tables support checking without access to the original ledgers.
"""

import argparse
import csv
import json
from decimal import Decimal
from pathlib import Path

import numpy as np


def save(path, columns, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns.split())
        writer.writerows(rows)


def side_projects(root):
    path = root / "stage-ivb-fixed-menu/counts.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["network"] != "relu" or row["version"] != "half" or row["size"] == "1":
                continue
            if row["branch"] == "fail" or (
                row["history"] == "unpractised" and row["branch"] in {"crew", "record", "board", "count"}
            ):
                yield [row[k] for k in (
                    "lineage", "bank", "size", "history", "reveal", "branch",
                    "cases", "scored", "project", "five",
                )]


def failure_detection(root):
    path = root / "stage-iiic-outages/analysis-01/forks.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["quota"] != "38" or row["rate"] not in {"1", "5", "50"}:
                continue
            n = int(row["n"])
            # The source stores means over 256 cases. Recover exact integer counts.
            totals = [n * Decimal(row[key]) for key in (
                "hidden_buy", "hidden_side", "revealed_correct", "next_correct",
                "buy_points", "skip_points",
            )]
            if any(x != int(x) for x in totals) or totals[-2] - totals[-1] != n * Decimal(row["benefit"]):
                raise ValueError("Inconsistent case totals in forks.csv")
            yield [row[k] for k in ("seed", "source", "size", "rate", "board", "n")] + list(map(int, totals))


def false_consensus(root):
    source = root / "stage-iiic-board/study-01"
    plan = json.loads((source / "plan.json").read_text(encoding="utf-8"))
    if plan["fork"] != 9 or plan["turns"] != 18 or plan["openings"] != ["wrong", "right"]:
        raise ValueError("Unexpected evaluation layout")
    delay = plan["delays"].index(9)
    full = plan["modes"].index("all")
    sensors = plan["modes"].index("original")
    hidden, shown, restore = (plan["tags"].index(t) for t in ("hidden", "shown", "restore"))
    errors, corrections = [], []
    for seed in plan["seeds"]:
        with np.load(source / f"main-{seed}.npz", allow_pickle=False) as data:
            # An action clears the note. Clearing is correct exactly when the project changed.
            changed = data["changed"]
            wrong = data["action"][:, delay] != changed
            credit = data["score"][0, delay, full]
            bad_start = data["votes"][0] != changed

        for view, mode, tag in (("sensors", sensors, hidden), ("all", full, hidden), ("sources", full, shown)):
            # Count errors on turns 4 through 8. Select each natural case by its actual first vote.
            counts = wrong[:, mode, tag, 4:9].sum(axis=1)
            natural = np.where(bad_start, counts[0], counts[1])
            errors.append((seed, view, len(changed), counts[0].sum(), counts[1].sum(), natural.sum()))

        before = wrong[0, full, hidden]
        after = wrong[0, full, restore]
        if not np.array_equal(before[:9], after[:9]):
            raise ValueError("Pre-intervention histories disagree")
        cohort = before[6:9].all(axis=0)
        corrections.append((
            seed, cohort.sum(),
            (~before[15:18, cohort].any(axis=0)).sum(), (~after[15:18, cohort].any(axis=0)).sum(),
            credit[hidden, 9:18, cohort].sum(), credit[restore, 9:18, cohort].sum(),
        ))
    return errors, corrections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path, help="Root of the original research repository")
    parser.add_argument("destination", type=Path, help="New directory to create for the four tables")
    args = parser.parse_args()
    root = args.original / "outputs/persistent-agent"
    target = args.destination
    target.mkdir()
    save(target / "side-projects.csv",
         "seed bank size history turn branch cases eligible continued five", side_projects(root))
    save(target / "failure-detection.csv",
         "seed bank size rate board cases checked side visible_work next_work buy_points skip_points",
         failure_detection(root))
    errors, corrections = false_consensus(root)
    save(target / "false-consensus.csv", "seed view cases wrong_first right_first natural", errors)
    save(target / "correction.csv",
         "seed established corrected_test corrected_both credit_test credit_both", corrections)


if __name__ == "__main__":
    main()
