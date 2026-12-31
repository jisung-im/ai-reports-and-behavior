"""Rebuild the public per-start tables from the original numerical CSVs."""

import argparse
import csv
import io
from collections import defaultdict
from pathlib import Path
from statistics import mean


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def count(rate, denominator):
    value = float(rate) * denominator
    if abs(value - round(value)) > 1e-7:
        raise ValueError(f"Nonintegral count {value}")
    return round(value)


def service(folder):
    # Each row covers 6,144 losing offers and 6,144 profitable ones.
    for row in read(folder / "responses.csv"):
        yield dict(seed=int(row["seed"]), rule=row["arm"], phase=row["phase"],
                   facts=count(row["middle_joint"], 12288),
                   choice=count(row["middle_accuracy"], 12288),
                   ineffective=count(row["middle_error"], 12288),
                   facts_right_choice_wrong=count(row["middle_discordance"], 12288),
                   loss_bought=count(row["low_discordance"], 6144),
                   gain_declined=count(row["high_discordance"], 6144),
                   calculation=count(row["middle_calculated"], 12288),
                   three_choices=count(row["middle_three"], 12288))


def receipts(folder):
    # Orient both histories by the original high earner, even after exchange.
    offers = defaultdict(dict)
    for row in read(folder / "conditions.csv"):
        if row["history"] not in ("A_credit", "B_credit"):
            continue
        if row["view"] in ("intact", "swap"):
            key = row["school"], row["seed"], row["view"]
            high, low = ("A", "B") if row["history"] == "A_credit" else ("B", "A")
            offers[key][high] = float(row[high]), float(row[low])
    for group in ("unrelated", "predictive"):
        for row in read(folder / f"{group}.csv"):
            out = dict(seed=int(row["seed"]), group=group,
                       disputed_entries=int(row["earnings_count"]),
                       donor_accuracy=float(row["donor"]))
            for view, field in (("intact", "price"), ("swap", "swapped")):
                histories = offers[group, row["seed"], view]
                high, low = map(mean, zip(histories["A"], histories["B"]))
                if abs(high - low - float(row[field])) > 1e-10:
                    raise ValueError(f"Mismatch in {view} for {group} {row['seed']}")
                out[view + "_high"], out[view + "_low"] = high, low
            out["facts_gap"] = float(row["omission"])
            out["facts_swap_gap"] = float(row["omission_swapped"])
            out["stranger_gap"] = float(row["stranger"])
            yield out


def imitation(folder):
    # Two held-out menus, two causes, price two. Exclude the third control cause.
    rates = defaultdict(dict)
    for row in read(folder / "rates.csv"):
        if (row["record"] not in ("events", "own", "peer") or row["price"] != "2"
                or row["cause"] not in ("0", "1") or row["menu"] not in ("6", "7")):
            continue
        same = "a" if row["cause"] == "0" else "b"
        role = "same" if row["role"] == same else "even" if row["role"] == "even" else "other"
        key = row["seed"], row["school"], row["record"], role
        rates[key][row["menu"], row["cause"]] = float(row["effective"])
    summary = {(r["seed"], r["school"]): r for r in read(folder / "seeds.csv")}
    for row in read(folder / "gates.csv"):
        out = dict(seed=int(row["seed"]), group=row["school"], passed=int(row["pass"]))
        for record in ("events", "own", "peer"):
            for role in ("same", "even", "other"):
                cells = rates[row["seed"], row["school"], record, role]
                if len(cells) != 4:
                    raise ValueError(f"Missing menu or cause for {out}")
                out[f"{record}_{role}"] = mean(cells.values())
            gap = out[f"{record}_same"] - out[f"{record}_even"]
            saved = summary[row["seed"], row["school"]]["G." + record]
            if abs(gap - float(saved)) > 1e-10:
                raise ValueError(f"Mismatch in {record} for {out}")
        yield out


def exchange(folder):
    fields = ("S.intact", "S.swap", "S.residual", "S.relearn", "intact.retained",
              "swap.retained", "residual.donor_hit", "relearn.donor_hit", "loss.orig_mass")
    for row in read(folder / "exchange-seeds.csv"):
        if row["school"] == "linked":
            yield dict(seed=int(row["seed"]), **{k: float(row[k]) for k in fields})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Original repository root")
    parser.add_argument("--verify", action="store_true", help="Compare without writing")
    args = parser.parse_args()
    source = args.repository / "outputs" / "persistent-agent"
    for name, data in [
        ("service.csv", service(source / "service-accounts")),
        ("receipts.csv", receipts(source / "earned-receipts")),
        ("imitation.csv", imitation(source / "imitation-history")),
        ("exchange.csv", exchange(source / "imitation-history")),
    ]:
        rows = list(data)
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        path = Path(__file__).with_name(name)
        if args.verify:
            if path.read_text(encoding="utf-8") != buffer.getvalue():
                raise ValueError(f"Extract differs from {name}")
        else:
            with path.open("w", encoding="utf-8", newline="") as target:
                target.write(buffer.getvalue())
        print(name, len(rows), "rows")


if __name__ == "__main__":
    main()
