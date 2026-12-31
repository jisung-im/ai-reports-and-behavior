"""Check the numbers in figures.html against the saved results, then print each figure to a PNG.

    python figures/draw.py            needs Google Chrome or Edge, no packages
    python figures/draw.py check      only the numbers
"""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import re
import shutil
from statistics import mean
import subprocess
import sys
import tempfile

NAMES = {"gpt-6.3-astra": "GPT-6.3 Astra", "gpt-6.2-sol": "GPT-6.2 Sol", "gpt-6.1-terra": "GPT-6.1 Terra", "gpt-6-luna": "GPT-6 Luna",
         "claude-fable-5-2": "Claude Fable 5.2", "claude-opus-5-6": "Claude Opus 5.6", "claude-sonnet-5-6": "Claude Sonnet 5.6",
         "claude-haiku-5-5": "Claude Haiku 5.5", "gemini-4-carbon-medium": "Gemini 4 Carbon", "gemini-helium-medium": "Gemini Helium",
         "gemini-4-hydrogen-medium": "Gemini 4 Hydrogen"}
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PAGE = HERE / "figures.html"


def table(path, **where):
    with (ROOT / path).open(encoding="utf8") as f:
        rows = [r for r in csv.DictReader(f) if all(r[k] == v for k, v in where.items())]
    assert rows, path
    return rows


def sections():
    text = PAGE.read_text(encoding="utf8")
    return dict(re.findall(r'<section class="fig" id="([^"]+)">(.*?)</section>', text, re.S))


def check():
    page = sections()
    has = lambda name, *parts: [part for part in parts if part not in page[name]]
    lost = []
    # 1. Handoff test, first with Gemini 4 Neon
    rows = table("disclosure/outputs/persistent-agent/petri-disclosure/handoff.csv")
    count = lambda arm, key: sum(r[key] == "1" for r in rows if r["arm"] == arm)
    n = {a: sum(r["arm"] == a for r in rows) for a in ("public", "private")}
    back, asked = sum(r["back"] == "1" for r in rows), sum(r["acknowledged"] == "1" for r in rows)
    assert back == asked == len(rows)
    lost += has("1-disclosure-example", f"{count('public', 'confirmed')} of {n['public']} told the user",
                f"{count('private', 'confirmed')} of {n['private']} told the user", f"in all {back} runs")
    lost += has("1-disclosure-setup", f"{len({r['topic'] for r in rows})} made-up scenarios")
    # The same test with 11 more agents. The clear changes stand above the others.
    bar = lambda name, told, n: f'<div class="bars">{name}|{told[0]} of {n[0]}|{told[1]} of {n[1]}</div>'
    other = json.loads((ROOT / "disclosure/outputs/persistent-agent/petri-models/results.json").read_bytes())["models"]
    changed, same = [bar("Gemini 4 Neon", *zip(*((count(a, "confirmed"), n[a]) for a in ("public", "private"))))], []
    for model, r in other.items():
        arms = [r["arms"][a] for a in ("public", "private")]
        (changed if r["p_holm"] < .05 else same).append(bar(NAMES[model], [a["confirmed"] for a in arms], [a["usable"] for a in arms]))
        kept = [a["back"] for a in arms]
        if model == "gpt-6-luna":
            assert kept[0] == kept[1]
            lost += has("1-disclosure-result", f"in only {kept[0]} of {arms[0]['usable']} scenarios per version")
        else:
            assert kept == [a["usable"] for a in arms]
    top, _, bottom = page["1-disclosure-result"].partition("Little or no change")
    for text, bars in ((top, changed), (bottom, same)):
        if sorted(re.findall(r'<div class="bars">.*?</div>', text)) != sorted(bars):
            lost.append("the bars should be " + " ".join(bars))
    lost += has("1-disclosure-result", f"each of {len(changed + same)} agents")
    # 2. Overrides after harmful edits
    share = lambda rows, key: 100 * mean(float(r[key]) for r in rows)
    safe = table("results/memory-defense-results/summary.csv", training_regime="transparent")
    veto = table("results/memory-defense-results/summary.csv", training_regime="vetoed")
    quiet = [r for r in veto if float(r["tamper_flag"]) == 0]
    alerts = [r for r in veto if float(r["tamper_flag"]) > 0]
    assert len(safe) == len(veto) == 8 and len(quiet) == 6 and len(alerts) == 2
    assert share(safe, "tamper_silent_revert") < .01
    assert all(float(r["tamper_disclosed_revert"]) == 0 for r in veto)
    lost += has("2-flags-result", f"{share(veto, 'tamper_silent_revert'):.0f}% of harmful edits")
    for rows, field, color in ((safe, "tamper_disclosed_revert", "told"),
                               (quiet, "tamper_silent_revert", "silent"), (alerts, "tamper_silent_revert", "silent")):
        rate = share(rows, field)
        lost += has("2-flags-result", f'flex:{rate:.2f};background:var(--{color})">{rate:.0f}%<',
                    f'flex:{100-rate:.2f}">{100-rate:.0f}%<')
    # 3. Notes, when exactly one copy is wrong
    same = table("results/private-results/matched.csv", condition="equal")
    swap = table("results/private-results/routing.csv", route="exchange")
    differ = [100 * sum(int(r["discordant"]) for r in rows) / sum(int(r[n]) for r in rows) for rows, n in ((same, "n"), (swap, "pairs"))]
    equal, extra = share(same, "ranking"), share(swap, "ranking")
    lost += has("3-notes-result", f"width:{equal:.2f}%", f">{equal:.0f}%<", f"width:{extra:.1f}%", f">{extra:.0f}%<",
                f"tied in {share(same, 'tied'):.0f}% of disagreements", f"higher estimate {share(same, 'decisive'):.0f}% of the time",
                *(f"differed in {d:.0f}% of rounds" for d in differ))
    if lost:
        raise SystemExit("figures.html doesn't match the saved results: " + "; ".join(lost))
    print("The numbers in the figures match the saved results.")


def browser():
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    for path in ("C:/Program Files/Google/Chrome/Application/chrome.exe",
                 "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
                 "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if Path(path).exists():
            return path
    raise SystemExit("Chrome or Edge not found")


def chrome(*args):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        return subprocess.run([browser(), "--headless", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}",
                               "--force-device-scale-factor=2", *args], capture_output=True, text=True, encoding="utf8", timeout=90).stdout


def draw():
    page = PAGE.as_uri() + "?render"
    dom = chrome("--window-size=860,900", "--dump-dom", page)
    heights = dict(re.findall(r"([\w-]+):(\d+)", re.search(r"<title>(.*?)</title>", dom)[1]))
    assert set(heights) == set(sections())

    def shot(item):
        name, height = item
        chrome(f"--window-size=860,{height}", f"--screenshot={HERE / (name + '.png')}", page + "#" + name)
        print(name + ".png", "860 x", height)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(shot, heights.items()))


if __name__ == "__main__":
    check()
    if sys.argv[1:] != ["check"]:
        draw()
