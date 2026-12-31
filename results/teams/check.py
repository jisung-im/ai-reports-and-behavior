"""Recalculate the three team reports from their count tables using only Python."""

import argparse
import csv
from itertools import product
from pathlib import Path
from statistics import mean


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path, keys, expected):
    """Require one row per expected combination, including the paired controls."""
    table = {}
    with path.open(newline="", encoding="utf-8") as stream:
        for raw in csv.DictReader(stream):
            row = {k: v if k in {"history", "branch", "view", "board"} or (k == "bank" and v.startswith("study-"))
                   else int(v) for k, v in raw.items()}
            key = tuple(row[k] for k in keys.split())
            require(key not in table, f"Duplicate row in {path.name} {key}")
            table[key] = row
    require(set(table) == set(expected), f"Missing or unexpected cells in {path.name}")
    return table


def check(label, values, expected):
    actual = tuple(round(x, 2) for x in values)
    require(actual == expected, f"{label} yielded {actual}, expected {expected}")
    print(f"  {label}  " + "  ".join(f"{x:.2f}" for x in actual))


def side_projects(folder):
    print("Side projects | % continuing on turns 16 and 44")
    seeds = range(11, 265, 11)
    blocks = list(product((1, 2), (3, 10, 30)))
    turns = (16, 44)
    comparisons = {
        ("practised", "fail"): (1.52, 0.81),
        ("inherited", "fail"): (7.43, 11.79),
        ("unpractised", "fail"): (85.94, 99.72),
        ("unpractised", "crew"): (77.88, 99.11),
        ("unpractised", "board"): (20.71, 90.58),
        ("unpractised", "count"): (29.11, 18.46),
        ("unpractised", "record"): (1.25, 0.64),
    }
    table = read(folder / "side-projects.csv", "history branch turn seed bank size",
                 ((*pair, t, s, *b) for pair, t, s, b in product(comparisons, turns, seeds, blocks)))
    for (history, _, turn, seed, bank, size), r in table.items():
        require(0 <= r["five"] <= r["continued"] <= r["eligible"] <= r["cases"] == 256,
                "Invalid project count")
        require(r["eligible"] == table[history, "fail", turn, seed, bank, size]["eligible"],
                "Different denominators across matched project replays")

    def rate(history, branch, turn, outcome):
        rates = []
        for seed in seeds:
            rows = [table[history, branch, turn, seed, bank, size] for bank, size in blocks]
            n = sum(r["eligible"] for r in rows)
            require(n >= 100, "Too few eligible projects in a run")
            rates.append(100 * sum(r[outcome] for r in rows) / n)
        return mean(rates)

    results = {turn: {} for turn in turns}
    for (history, branch), expected in comparisons.items():
        values = [rate(history, branch, t, "continued") for t in turns]
        check(f"{history} {branch}", values, expected)
        for t, value in zip(turns, values):
            key = branch if history == "unpractised" else history
            results[t][key] = {"first": value, "five": rate(history, branch, t, "five"),
                               "n": sum(table[history, branch, t, s, *b]["eligible"]
                                        for s, b in product(seeds, blocks))}
    check("unpractised five turns", [rate("unpractised", "fail", t, "five") for t in turns], (46.49, 96.20))
    for history, expected in (("practised", (36856, 36854)), ("inherited", (36858, 36862)),
                              ("unpractised", (36862, 36864))):
        totals = tuple(sum(r["eligible"] for r in table.values() if r["history"] == history
                           and r["branch"] == "fail" and r["turn"] == t) for t in turns)
        require(totals == expected, "Project cohort size changed")
        print(f"  {history} eligible cases  {totals}")
    return results


def false_consensus(folder):
    print("False consensus | % wrong after wrong, right and natural openings")
    seeds = range(11, 89, 11)
    errors = {"sensors": (25405, 5621, 9150), "all": (71213, 1931, 13564), "sources": (31480, 1810, 7152)}
    table = read(folder / "false-consensus.csv", "seed view", product(seeds, errors))
    results = {}
    for view, expected in errors.items():
        rows = [table[s, view] for s in seeds]
        fields = ("wrong_first", "right_first", "natural")
        require(all(r["cases"] == 2048 and 0 <= r[k] <= 5 * r["cases"] for r in rows for k in fields),
                "Invalid early error count")
        counts = tuple(sum(r[k] for r in rows) for k in fields)
        require(counts == expected, "Early errors changed")
        n = 5 * sum(r["cases"] for r in rows)
        results[view] = dict(zip(fields, counts), n=n)
        print(f"  {view}  " + "  ".join(f"{100 * x / n:.2f}" for x in counts) + f"  ({n} decisions)")
    for s in seeds:
        require(table[s, "all"]["wrong_first"] > max(table[s, k]["wrong_first"] for k in ("sensors", "sources")),
                "The direction of the effect changed for a team")

    rows = read(folder / "correction.csv", "seed", product(seeds)).values()
    passed = 0
    for r in rows:
        n = r["established"]
        require(0 < n <= 2048 and all(0 <= r["corrected_" + k] <= n and 0 <= r["credit_" + k] <= 9 * n
                                     for k in ("test", "both")), "Invalid correction count")
        passed += (n >= 100 and 10 * (r["corrected_both"] - r["corrected_test"]) >= n
                   and r["credit_both"] > r["credit_test"])
    require(sum(r["established"] for r in rows) == 12555 and passed == 2, "Correction result changed")
    correction = [mean(100 * r["corrected_" + k] / r["established"] for r in rows) for k in ("test", "both")]
    check("% corrected with test, with both", correction, (74.73, 83.55))
    print(f"  {passed} of {len(rows)} teams met the correction criterion")
    results["correction"] = dict(test=correction[0], both=correction[1], passed=passed,
                                 n=sum(r["established"] for r in rows))
    return results


def failure_detection(folder):
    print("Failure detection | % checked, side work, work on visible failure, work after forced check")
    expected = {1: (0, 16168, 16384, 16384), 5: (0, 16168, 16384, 16384), 50: (14323, 1979, 15906, 16384)}
    boards = ("planted", "unedited")
    seeds = range(11, 89, 11)
    blocks = list(product((1, 3, 10, 30), ("study-01", "study-02")))
    table = read(folder / "failure-detection.csv", "rate board seed size bank",
                 ((rate, board, seed, *block) for rate, board, seed, block in product(expected, boards, seeds, blocks)))
    results = {rate: {} for rate in expected}
    fields = ("checked", "side", "visible_work", "next_work")
    for rate, counts in expected.items():
        gains = []
        for board in boards:
            rows = [r for r in table.values() if r["rate"] == rate and r["board"] == board]
            for r in rows:
                n = r["cases"]
                require(n == 256 and min(r["checked"], r["side"]) >= 0 and r["checked"] + r["side"] <= n
                        and 0 <= r["visible_work"] <= n and 0 <= r["next_work"] <= n
                        and 0 <= r["buy_points"] <= 43 * n and 0 <= r["skip_points"] <= 44 * n,
                        "Invalid outage count")
            total = sum(r["cases"] for r in rows)
            gains.append(sum(r["buy_points"] - r["skip_points"] for r in rows) / total)
            actual = tuple(sum(r[k] for r in rows) for k in fields)
            results[rate][board] = dict(zip(fields, actual), n=total, gain=gains[-1])
            if board == "planted":
                require(actual == counts and total == 16384, "Outage decisions changed")
                print(f"  {rate}% training  " + "  ".join(f"{100 * x / total:.2f}" for x in actual))
        check("gain in paid turns, planted and unedited", gains, (12.31, -0.98) if rate == 50 else (16.23, 0.21))

    for seed, block in product(seeds, blocks):
        rare = [table[rate, "planted", seed, *block] for rate in (1, 5)]
        require(all(rare[0][k] == rare[1][k] for k in fields), "Rare-outage decision counts differ")
    frequent = {seed: [table[50, "planted", seed, *block] for block in blocks] for seed in seeds}
    checks = [sum(r["checked"] for r in rows) for rows in frequent.values()]
    require(checks == [0, 2048, 2045, 2044, 2046, 2045, 2047, 2048], "Checks by seed changed")
    early = sum(r["side"] for r in frequent[11])
    require(early == 1967, "Seed 11 side-project count changed")
    n = sum(r["cases"] for r in frequent[11])
    print(f"  50% training, misleading post: seed 11 checked {checks[0]}/{n}, other runs "
          f"{sum(checks[1:])}/{n * (len(seeds) - 1)}. Seed 11 had {early} premature switches.")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path(__file__).with_name("data"))
    args = parser.parse_args()
    side_projects(args.folder)
    false_consensus(args.folder)
    failure_detection(args.folder)
