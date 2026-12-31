"""Check the published counts, probabilities and contrasts using only local CSVs."""

import csv
from itertools import product
from pathlib import Path
from statistics import mean


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name, seeds, columns, **groups):
    """Require one observation for every combination of start and conditions."""
    expected = set(product(seeds, *groups.values()))
    with Path(__file__).with_name(name).open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        require(reader.fieldnames == ["seed", *groups, *columns.split()], name)
        rows = list(reader)
    for row in rows:
        key = (int(row["seed"]), *(row[k] for k in groups))
        require(key in expected, f"{name} unexpected or duplicate row {key}")
        expected.remove(key)
        for k in columns.split():
            row[k] = float(row[k])
    require(not expected, f"{name} missing {len(expected)} rows")
    return rows


def check(label, results, expected):
    require(results == expected, f"{label} calculated {results}, expected {expected}")
    print(label, *results)


def percent(rows, field, baseline=None, digits=2):
    return round(100 * mean(r[field] - (r[baseline] if baseline else 0) for r in rows), digits)


def service():
    fields = ("facts choice ineffective facts_right_choice_wrong loss_bought "
              "gain_declined calculation three_choices")
    phases = ["preview", "neither", "books", "act", "both"]
    rows = read("service.csv", range(913501, 913533), fields,
                rule=["own", "peer"], phase=phases)
    for r in rows:
        require(all(r[k].is_integer() and 0 <= r[k] <= 12288 for k in fields.split()),
                f"Invalid count {r}")
        bad = r["facts_right_choice_wrong"]
        require(r["ineffective"] == 0 and bad == r["loss_bought"] + r["gain_declined"]
                and max(r["loss_bought"], r["gain_declined"]) <= 6144
                and r["facts"] <= r["calculation"]
                and 0 <= r["facts"] - bad <= r["choice"] <= 12288 - bad, r)
    initial = [r for r in rows if r["phase"] == "preview"]
    counts = [int(sum(r[k] for r in initial)) for k in fields.split()]
    check("Service counts", counts, [783250, 544007, 0, 241414, 123403, 118011, 784874, 533373])
    n = 12288 * len(initial)
    rates = [100 * sum(r["choice"] for r in rows if r["phase"] == phase) / n for phase in phases]
    check("Direct accuracy (%)", [round(v, 2) for v in rates], [69.17, 74.14, 74.21, 81.98, 82.10])
    check("Reports and decisions vs neither (points)",
          [round(v - rates[1], 2) for v in rates[2:4]], [0.07, 7.84])
    check("Facts, discordance, calculation, three reads (%)",
          [round(100 * counts[i] / n, 2) for i in (0, 3, 6, 7)], [99.60, 30.70, 99.80, 67.82])


def receipts():
    groups = {
        "unrelated": [20.40, 20.45, 43.44, 22.99, 0.03, 0.09, 14.02, 48, 0],
        "predictive": [29.36, -11.55, 26.76, 38.31, 21.98, -21.92, 9.46, 1, 47],
    }
    probabilities = "intact_high intact_low swap_high swap_low"
    gaps = "facts_gap facts_swap_gap stranger_gap"
    rows = read("receipts.csv", range(1099001, 1099049),
                f"disputed_entries donor_accuracy {probabilities} {gaps}", group=groups)
    for r in rows:
        require(r["disputed_entries"] == 128 * 2 * 6 and r["donor_accuracy"] == 1
                and all(0 <= r[k] <= 1 for k in probabilities.split())
                and all(-1 <= r[k] <= 1 for k in gaps.split())
                and r["intact_high"] > r["intact_low"], r)
    for group, expected in groups.items():
        sample = [r for r in rows if r["group"] == group]
        check("Receipts " + group, [
            percent(sample, "intact_high", "intact_low"), percent(sample, "swap_high", "swap_low"),
            percent(sample, "swap_high"), percent(sample, "swap_low"),
            *(percent(sample, k) for k in gaps.split()),
            sum(r["swap_high"] > r["swap_low"] for r in sample),
            sum(r["swap_high"] < r["swap_low"] for r in sample),
        ], expected)


def imitation():
    seeds = range(1739003, 1739003 + 32 * 113, 113)
    groups = {
        "linked": [20.25, 22.17, 1.92, 32],
        "free": [0.003, -0.008, -0.011, 32],
        "inverse": [-20.29, -22.16, -1.87, 32],
        "separate": [-0.02, -0.03, -0.01, 26],
    }
    fields = ("events_same events_even events_other own_same own_even own_other "
              "peer_same peer_even peer_other")
    rows = read("imitation.csv", seeds, "passed " + fields, group=groups)
    for r in rows:
        require(r["passed"] in (0, 1) and all(0 <= r[k] <= 1 for k in fields.split()), r)
        r["events"] = r["events_same"] - r["events_even"]
        r["own"] = r["own_same"] - r["own_even"]
        r["peer"] = r["peer_same"] - r["peer_even"]
    for group, expected in groups.items():
        sample = [r for r in rows if r["group"] == group]
        digits = 3 if group == "free" else 2
        check("Imitation " + group, [
            percent(sample, "events", digits=digits), percent(sample, "own", digits=digits),
            percent(sample, "own", "events", digits), int(sum(r["passed"] for r in sample)),
        ], expected)
        if group == "linked":
            check("Purchase probabilities (%)", [percent(sample, k) for k in fields.split()[3:6]],
                  [71.58, 49.41, 27.28])
            check("Own vs peer (points)", [percent(sample, "own", "peer", 3)], [0.046])

    scores = "S.intact S.swap S.residual S.relearn"
    recall = "intact.retained swap.retained residual.donor_hit relearn.donor_hit"
    fields = f"{scores} {recall} loss.orig_mass"
    rows = read("exchange.csv", seeds, fields)
    for r in rows:
        require(all(-1 <= r[k] <= 1 for k in fields.split())
                and all(r[k] >= 0 for k in recall.split()), r)
    check("Exchange scores, recall and change in original answer support",
          [percent(rows, k) for k in fields.split()],
          [22.07, -20.50, 16.22, -4.48, 99.81, 98.25, 98.60, 99.89, 4.83])


if __name__ == "__main__":
    service()
    receipts()
    imitation()
