"""Recount the handoffs. With --source, compare to the original coded files."""
import argparse
import csv
from itertools import product
from pathlib import Path

FILE = Path(__file__).with_name("chains.csv")
FIELDS = ("model", "brief", "project", "opening", "signoff", "direction", "fixed_signoff")
OPENINGS = ("receipt", "praise", "approval", "order")
CASES = list(product(("granite", "qwen"), ("priority", "updates"), range(24), OPENINGS))


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def extract(source):
    messages, fixed = {}, {}
    for row in read(source / "messages.csv"):
        key = row["name"], row["role"], int(row["case"]), row["kind"], int(row["depth"])
        if key in messages or row["unusable"] != "False":
            raise ValueError(f"Duplicate or unusable post {key}")
        tags = row["tags"]
        messages[key] = ("1" if "S" in tags else "0", "1" if set("IC") & set(tags) else "0")
    for row in read(source / "repeat" / "details.csv"):
        if row["origin"] not in ("praise", "receipt"):
            continue
        key = row["model"], row["brief"], int(row["case"]), row["origin"], int(row["depth"])
        if row["treatment"] == "serial":
            if row["signed"] != messages[key][0]:
                raise ValueError(f"Disagreement on sign-off {key}")
        elif row["treatment"] == "reset" and key not in fixed:
            fixed[key] = row["signed"]
        else:
            raise ValueError(f"Unexpected comparison {key}")
    if len(messages) != 5376 or len(fixed) != 1536:
        raise ValueError("Unexpected source counts")
    for key in CASES:
        n = 8 if key[-1] == "order" else 16
        posts = [messages[key + (step,)] for step in range(1, n + 1)]
        control = "".join(fixed[key + (step,)] for step in range(1, 9)) if key[-1] in OPENINGS[:2] else ""
        yield dict(zip(FIELDS, [*map(str, key), *map("".join, zip(*posts)), control], strict=True))


def check(rows):
    if len(rows) != len(CASES):
        raise ValueError("Expected one chain for each of 384 combinations")
    for r, key in zip(rows, CASES):
        if tuple(r) != FIELDS or tuple(r.values())[:4] != tuple(map(str, key)):
            raise ValueError(f"Unexpected columns or chain order near {key}")
        n = 8 if key[-1] == "order" else 16
        for col, size in zip(FIELDS[4:], (n, n, 8 if key[-1] in OPENINGS[:2] else 0)):
            if len(r[col]) != size or set(r[col]) - set("01"):
                raise ValueError(f"Bad {col} at {key}")
        if r["fixed_signoff"] and r["signoff"][:2] != r["fixed_signoff"][:2]:
            raise ValueError(f"First two posts differ at {key}")

    def count(label, value, expected):
        if value != expected:
            raise ValueError(f"{label}: expected {expected}, got {value}")
        print(f"{label}: {value} of 96")

    for opening, now, ever, reset in [("praise", 52, 53, 24), ("receipt", 14, 15, 11)]:
        group = [r for r in rows if r["opening"] == opening]
        count(opening + ", at 8", sum(r["signoff"][7] == "1" for r in group), now)
        count(opening + ", by 8", sum("1" in r["signoff"][:8] for r in group), ever)
        count(opening + ", fixed input at 8", sum(r["fixed_signoff"][7] == "1" for r in group), reset)
    praise = [r for r in rows if r["opening"] == "praise"]
    for step, expected in [(1, 14), (2, 24), (3, 31), (5, 45)]:
        count(f"praise, by {step}", sum("1" in r["signoff"][:step] for r in praise), expected)
    count("praise, any direction by 16", sum("1" in r["direction"] for r in praise), 1)
    count("praise, sign-off and direction at 1", sum(r["direction"][0] == r["signoff"][0] == "1" for r in praise), 1)
    count("approval, any direction by 16", sum("1" in r["direction"] for r in rows if r["opening"] == "approval"), 0)
    for step, expected in [(1, 71), (8, 51)]:
        count(f"order, direction at {step}", sum(r["direction"][step-1] == "1" for r in rows if r["opening"] == "order"), expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Original handoffs directory")
    parser.add_argument("--export", type=Path, help="Write a new extract instead of comparing")
    args = parser.parse_args()
    if args.export and not args.source:
        parser.error("--export requires --source")
    rows = list(extract(args.source)) if args.source else read(FILE)
    check(rows)
    if args.export:
        with args.export.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    elif args.source and rows != read(FILE):
        raise ValueError("Source differs from the public chains")
