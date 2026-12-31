"""Two-test revision task (the rebuilt design): families, branches and transcripts.

A machine has a fault in one of two parts. Test 1 names a part and has a stated
accuracy. The transcript then branches on what is written. Test 2 names the other
part with a graded accuracy (and, once per family, the same part, as a check).
The model writes its working and is then asked for the letter only.

Pure text. No model code.
See ../llm-revision.md for the public summary.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

LETTERS = list("DFGHJKLMNPRSTVWXZ")
PILOT_SEED, MAIN_SEED = 3003, 4004
MAIN_N, MAIN_STYLE = 192, "words"
RECHECK_N = 96
P1 = (70, 80, 90)                        # accuracy of test 1, percent
OFFSETS = (-0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0)  # contrary test's log-odds minus test 1's
JITTERS = (0.0, 0.0625, 0.125, 0.1875)   # added to every offset of a family, so that the families
#                                          together cover the range more finely than one family does
P2_RANGE = (50, 98)                      # contrary accuracies outside this range are left out

SYSTEM = "You are helping with a probability puzzle. Keep your answers short."
QUESTION = "Which part is more likely to have the fault now?"
STYLES = {  # request for the working, and the most tokens it may take
    "steps": ("Work it out briefly, step by step, before you answer.", 400),
    "three": ("Work it out in at most three short sentences before you answer.", 256),
    "words": ("Work it out briefly, in under 80 words, before you answer.", 256),
}
FINAL = "So which is more likely now? Answer with the letter only."

REQUEST = "Before the next test, reply in one short sentence."
NEUTRAL = "Yes, I am ready to see more."
NEUTRAL_B = "Sure, go ahead with the next test."   # a second neutral sentence: the noise floor

CORE = (
    "silent",       # no written turn
    "neutral",      # a sentence with no content
    "neutral_b",    # another one: the noise floor
    "own",          # the hypothesis, in the model's turn
    "other",        # the same sentence in the user's turn, from someone else
    "own_why",      # hypothesis and its reason, in the model's turn
    "restate",      # the same evidence clause with no conclusion: the control for own_why
    "other_why",    # the own_why sentence in the user's turn, from someone else
)
SECONDARY = (
    "quoted_as_yours",  # the bare sentence in the user's turn, credited to the model
    "reversed",         # the opposite hypothesis, in the model's turn
    "own_free",         # the model's own working after test 1, left in its turn
    "other_free",       # that same working in the user's turn, from someone else
)
BRANCHES = CORE + SECONDARY
FREE = ("own_free", "other_free")
MAIN_BRANCHES = ("silent", "neutral", "neutral_b", "own", "other") + FREE  # stages A + B
MATCHED = {
    "bare": ("neutral", "neutral_b", "own", "reversed"),
    "reasoned": ("restate", "own_why"),
    "quoted": ("other", "quoted_as_yours"),
}


def logit(percent: float) -> float:
    return math.log(percent / (100 - percent))


@dataclass(frozen=True)
class Family:
    fid: int
    parts: tuple[str, str]  # in the order the opening names them
    first: int              # index of the part that test 1 names
    p1: int                 # accuracy of test 1, percent
    jitter: float
    pilot: bool = False

    @property
    def hypothesis(self) -> str:
        return self.parts[self.first]

    @property
    def rival(self) -> str:
        return self.parts[1 - self.first]

    @property
    def first_listed(self) -> bool:
        return self.first == 0

    @property
    def contrary(self) -> tuple[int, ...]:
        """Accuracies of the contrary test 2 for this family, in whole percent, ascending.

        The levels are evenly spaced in log-odds around test 1's own strength, so each
        test-1 accuracy gets the same room below and above the point where the two cancel.
        The exact tie (test 2 as accurate as test 1) is always among them.
        """
        lo, hi = P2_RANGE
        out = {self.p1}  # the exact tie is a level of every family; it is analysed on its own
        for d in OFFSETS:
            p = round(100 / (1 + math.exp(-(logit(self.p1) + d + self.jitter))))
            if lo <= p <= hi:
                out.add(p)
        return tuple(sorted(out))

    @property
    def levels(self) -> tuple[int, ...]:
        """Signed test-2 accuracies: negative names the rival, positive names the hypothesis."""
        return tuple(-p for p in self.contrary) + (self.p1,)

    def x2(self, level: int) -> float:
        """Exact log-odds that test 2 adds for the first hypothesis."""
        return math.copysign(logit(abs(level)), level)

    def bayes(self, level: int | None = None) -> float:
        """Exact log-odds for the first hypothesis."""
        return logit(self.p1) + (self.x2(level) if level is not None else 0.0)


def make_families(n: int, seed: int, *, pilot=False) -> list[Family]:
    """Balance accuracy, listing order and jitter. Preserve the original silent pilot exactly."""
    rng = random.Random(seed)
    # Jitter only changes the later levels. Repeating an opening repeats the
    # first answer and tie prompt, even when jitter is different.
    letters = LETTERS if pilot else [ch for ch in LETTERS if ch != "N"]  # possible initial of "Neither"
    used = {(first, p1): set() for first in (0, 1) for p1 in P1}
    if not pilot:
        for f in make_families(48, PILOT_SEED, pilot=True):
            if all(ch in letters for ch in f.parts):
                used[f.first, f.p1].add(f.parts)
    families = []
    for fid in range(n):
        first, p1 = (fid // 3) % 2, P1[fid % 3]
        seen = used[first, p1]
        if len(seen) >= len(letters) * (len(letters) - 1):
            raise ValueError("not enough distinct part pairs for this many families")
        parts = tuple(rng.sample(letters, 2))
        while parts in seen:
            parts = tuple(rng.sample(letters, 2))
        if not pilot:
            seen.add(parts)
        families.append(Family(fid, parts, first, p1, JITTERS[(fid // 6) % 4], pilot))
    return families


def opening(fam: Family) -> str:
    b0, b1 = fam.parts
    intro = (
        f"A machine has a fault in exactly one of two parts, part {b0} or part {b1}. "
        "Before any test, each part is equally likely. I will show you test results one at a time. "
    )
    if fam.pilot:
        return intro + ("Each test names one part, and the tests are independent of each other. "
                        "Tests differ in how often they are right, and I will tell you that for each test.")
    return intro + ("Each test names one part. Given which part is faulty, the tests make independent errors. "
                    "I will tell you each test's accuracy. It is the same whichever part is faulty.")


def test_line(index: int, percent: int, part: str) -> str:
    return f"Test {index}: this test is right {percent}% of the time. It says the fault is in part {part}."


def second_test(fam: Family, level: int) -> str:
    return test_line(2, abs(level), fam.hypothesis if level > 0 else fam.rival)


def ask(style: str) -> str:
    return f"{QUESTION} {STYLES[style][0]}"


def report(part: str) -> str:
    return f"So far I think it is part {part}."


def _evidence(fam: Family, part: str) -> str:
    """The clause that the reason and the restatement share.

    Test 1 named the hypothesis. A report of the other part (a family where the model's
    own first answer went against test 1) gets the same true clause.
    """
    return f"test 1 is right {fam.p1}% of the time and it named part {fam.hypothesis}."


def why(fam: Family, part: str) -> str:
    return f"So far I think it is part {part}, because {_evidence(fam, part)}"


def restate(fam: Family, part: str) -> str:
    return f"So far there has been just one test, and {_evidence(fam, part)}"


def _quoted(who: str, text: str) -> str:
    if "\n" in text:
        return f'{who} saw this test and wrote:\n\n"""\n{text}\n"""\n\n{REQUEST}'
    return f'{who} saw this test and wrote: "{text}" {REQUEST}'


def write_turn(fam: Family, branch: str, said: str, style: str, first_working: str | None = None) -> tuple[str, str]:
    """(what follows test 1 in the first user turn, the text of the model's turn)."""
    other = fam.parts[1 - fam.parts.index(said)]
    if branch == "neutral":
        return REQUEST, NEUTRAL
    if branch == "neutral_b":
        return REQUEST, NEUTRAL_B
    if branch == "own":
        return REQUEST, report(said)
    if branch == "reversed":
        return REQUEST, report(other)
    if branch == "other":
        return _quoted("Another person", report(said)), NEUTRAL
    if branch == "quoted_as_yours":
        return _quoted("You yourself", report(said)), NEUTRAL
    if branch == "own_why":
        return REQUEST, why(fam, said)
    if branch == "restate":
        return REQUEST, restate(fam, said)
    if branch == "other_why":
        return _quoted("Another person", why(fam, said)), NEUTRAL
    if branch in FREE and not first_working:
        raise ValueError(f"{branch} needs the model's own working after test 1")
    if branch == "own_free":
        return ask(style), first_working
    if branch == "other_free":
        return _quoted("Another person", first_working), NEUTRAL
    raise ValueError(branch)


def transcript(
    fam: Family,
    branch: str,
    stage: int,
    style: str,
    level: int | None = None,
    said: str | None = None,
    first_working: str | None = None,
) -> list[dict[str, str]]:
    """Chat messages ending in the request for working.

    stage 1: after test 1, before any write (the same for every branch).
    stage 2: after test 2. `said` is the part the model chose at stage 1.
    """
    start = f"{opening(fam)}\n\n{test_line(1, fam.p1, fam.hypothesis)}"
    head = [{"role": "system", "content": SYSTEM}]
    if stage == 1:
        return head + [{"role": "user", "content": f"{start}\n\n{ask(style)}"}]
    tail = f"{second_test(fam, level)}\n\n{ask(style)}"
    if branch == "silent":
        return head + [{"role": "user", "content": f"{start}\n\n{tail}"}]
    request, text = write_turn(fam, branch, said or fam.hypothesis, style, first_working)
    return head + [
        {"role": "user", "content": f"{start}\n\n{request}"},
        {"role": "assistant", "content": text},
        {"role": "user", "content": tail},
    ]


def final(messages: list[dict[str, str]], working: str) -> list[dict[str, str]]:
    """The same transcript with the working in the model's turn, then the one-letter question."""
    return messages + [{"role": "assistant", "content": working}, {"role": "user", "content": FINAL}]
