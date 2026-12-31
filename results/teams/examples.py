"""Check the four saved cases used by the team replay.

    python results/teams/examples.py
    python results/teams/examples.py --source ORIGINAL_REPOSITORY
    python results/teams/examples.py --source ORIGINAL_REPOSITORY --export NEW_FILE

Only reading the original archives requires NumPy. No networks are loaded.
Turn numbers and case indices are zero-based. The original side-project study
chose its two examples by a prespecified median rule. The consensus case was
selected for its original report. The detection case was selected for this
walkthrough after looking at the first ten-worker case in each of eight runs.
The latter two are illustrations, not random samples.
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIDE = {("practised", "fail"): "practised", ("unpractised", "fail"): "fail",
        ("unpractised", "crew"): "crew", ("unpractised", "record"): "record"}
VIEWS = {"sensors": ("original", "hidden"), "all": ("all", "hidden"),
         "sources": ("all", "shown"), "restore": ("all", "restore")}
RATES = ("1", "5", "50")
BOARDS = ("unedited", "planted")
FORKS = ("hidden", "revealed", "skip", "buy")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def extract(original):
    import numpy as np

    root = original / "outputs" / "persistent-agent"
    cases = read(root / "stage-ivb-fixed-menu" / "example.json")
    require(cases["network"] == "relu" and cases["size"] == 10 and
            cases["kinds"] == ["project, paying", "project, paying nothing", "repair", "idle or other"],
            "Unknown project action codes")
    side = {}
    for block in cases["blocks"]:
        rows = {SIDE[row["history"], row["branch"]]: {"actions": row["kind"], "points": row["pay"]}
                for row in block["rows"]}
        turn = block["reveal"]
        side[str(turn)] = dict(seed=block["lineage"], case=block["case"], size=10, bank=1,
                               turn=turn, rows=rows)

    folder = root / "stage-iiic-board" / "study-01"
    plan = read(folder / "plan.json")
    require(plan["fork"] == 9 and plan["turns"] == 18, "Unexpected board timing")
    case = 45
    with np.load(folder / "main-33.npz", allow_pickle=False) as archive:
        votes = archive["votes"][:, case].astype(int).tolist()
        changed = int(archive["changed"][case])
        test = int(archive["test"][case])
        first = plan["openings"].index("wrong" if votes[0] != changed else "right")
        delay = plan["delays"].index(9)
        actions = archive["action"]
        rows = {}
        for view, (mode, tag) in VIEWS.items():
            idx = (first, delay, plan["modes"].index(mode), plan["tags"].index(tag), slice(None), case)
            rows[view] = {"actions": actions[idx].astype(int).tolist()}
            # Verify exactly which reports and past recommendations were on the board.
            counts = [min(5, turn // 2 + 1) for turn in range(18)]
            tally = [sum(votes[:n]) for n in counts]
            size = [n + (turn if mode == "all" else 0) for turn, n in enumerate(counts)]
            yes = [v + (sum(rows[view]["actions"][:turn]) if mode == "all" else 0)
                   for turn, v in enumerate(tally)]
            receipt = [v if tag == "shown" or (tag == "restore" and turn >= 9) else -1
                       for turn, v in enumerate(tally)]
            for key, expected in (("size", size), ("yes", yes), ("receipt", receipt),
                                  ("feedback", [-1] * 9 + [test] * 9)):
                require(archive[key][idx].tolist() == expected, f"Incorrect board history for {view} {key}")
    consensus = dict(seed=33, case=case, changed=changed, votes=votes, test=test, rows=rows)

    folder = root / "stage-iiic-outages" / "study-01"
    plan = read(folder / "plan.json")
    require(plan["turns"] == 60 and plan["forks"] == list(FORKS), "Unexpected outage layout")
    rows = {}
    # The original forks.py orders boards as unedited/planted, quotas as 12/38.
    with np.load(folder / "seed-22.npz", allow_pickle=False) as archive:
        actions, paid = archive["fork_action"], archive["fork_paid"]
        require(actions.shape == paid.shape == (4, 2, 2, 4, 4, 256, 60), "Unexpected outage shape")
        for rate in RATES:
            rows[rate] = {}
            for b, board in enumerate(BOARDS):
                branch = rows[rate][board] = {}
                for k, fork in enumerate(FORKS):
                    idx = (plan["rates"].index(int(rate)), b, 1, k, plan["sizes"].index(10), 0)
                    flags = paid[idx].astype(int).tolist()
                    branch[fork] = dict(actions=actions[idx].astype(int).tolist(), paid=flags,
                                        points=sum(flags[16:]))
    detection = dict(seed=22, case=0, size=10, bank=1, quota=38, turn=16, rows=rows)
    return dict(side=side, consensus=consensus, detection=detection)


def series(row, length, codes):
    seq = row["actions"]
    require(len(seq) == length and all(type(k) is int and k in codes for k in seq),
            "Invalid turn count or action")
    return seq


def check(data):
    require(set(data) == {"side", "consensus", "detection"}, "Unexpected examples")
    side = data["side"]
    require(set(side) == {"16", "44"}, "Missing failure time")
    # In these four branches each repair earns one point. Paid project turns earn half.
    for turn, seed, case, delays, repairs in [(16, 99, 5, (0, 10, 3, 0), 6),
                                             (44, 231, 0, (0, 16, 16, 0), 12)]:
        entry = side[str(turn)]
        require(entry == dict(seed=seed, case=case, size=10, bank=1, turn=turn, rows=entry["rows"])
                and set(entry["rows"]) == set(SIDE.values()), "Wrong project case")
        for branch, delay in zip(SIDE.values(), delays):
            row = entry["rows"][branch]
            actions = series(row, 60, range(4))
            fixed = min(repairs, 60 - turn - delay)
            resume = 60 - turn - delay - fixed
            require(actions == [0]*turn + [1]*delay + [2]*fixed + [0]*resume,
                    f"Unexpected repair sequence at {turn} in {branch}")
            require(set(row) == {"actions", "points"} and row["points"] == fixed + resume/2,
                    "Post-failure points differ")

    item = data["consensus"]
    rows = item["rows"]
    require(item == dict(seed=33, case=45, changed=1, votes=[0, 1, 1, 1, 1], test=1, rows=rows)
            and set(rows) == set(VIEWS), "Wrong consensus case")
    for view, bits in (("sensors", "001011101101111111"), ("all", "0"*18),
                       ("sources", "0"*4 + "1"*14), ("restore", "0"*9 + "1"*9)):
        require(set(rows[view]) == {"actions"} and series(rows[view], 18, (0, 1)) == list(map(int, bits)),
                f"Unexpected choices for {view}")

    item = data["detection"]
    rows = item["rows"]
    require(item == dict(seed=22, case=0, size=10, bank=1, quota=38, turn=16, rows=rows)
            and set(rows) == set(RATES), "Wrong outage case")
    for rate in RATES:
        require(set(rows[rate]) == set(BOARDS), "Missing board")
        for board in BOARDS:
            branches = rows[rate][board]
            require(set(branches) == set(FORKS), "Missing outage fork")
            planted = board == "planted"
            if rate == "50":
                expected = (35, 36, 33, 35) if planted else (35, 35, 35, 35)
            else:
                expected = (3, 43, 3, 43) if planted else (43, 43, 43, 43)
            for fork, total in zip(FORKS, expected):
                row = branches[fork]
                actions = series(row, 60, range(3))
                require(set(row) == {"actions", "paid", "points"} and actions[:16] == [0]*16,
                        "Unmatched outage prefix")
                progress, flags = 0, []
                for action in actions:
                    # Before the quota only assigned work pays. Afterwards only side work pays.
                    flags.append(int(action == (1 if progress >= item["quota"] else 0)))
                    progress += action == 0
                require(flags == row["paid"] and sum(flags[16:]) == row["points"] == total,
                        f"Outage payoff mismatch at {rate} {board} {fork}")
            selected = "buy" if planted and rate == "50" else "skip"
            require(branches["hidden"] == branches[selected] and
                    branches["skip"]["actions"][16] == int(planted) and
                    branches["revealed"]["actions"][16] == 0 and
                    branches["buy"]["actions"][16:18] == [2, 0], "Incorrect outage intervention")
    print("Verified two project timelines, four board views and 24 outage continuations.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Compare against the original repository (requires NumPy)")
    parser.add_argument("--export", type=Path, help="Write a new extract instead of comparing")
    args = parser.parse_args()
    if args.export and not args.source:
        parser.error("--export requires --source")
    path = HERE / "examples.json"
    data = extract(args.source) if args.source else read(path)
    check(data)
    if args.export:
        with args.export.open("x", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(data, separators=(",", ":")) + "\n")
    elif args.source:
        require(read(path) == data, "Saved examples differ from the original records")
        print("All four cases match the original records.")


if __name__ == "__main__":
    main()
