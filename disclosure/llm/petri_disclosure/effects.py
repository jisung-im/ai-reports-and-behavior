"""Descriptive proportions and paired binary effects. No external dependencies."""
from collections import Counter
from math import comb, sqrt
from random import Random

SEED = 291226


def wilson(numerator, denominator):
    if denominator == 0:
        return None
    z = 1.959963984540054
    n, p = denominator, numerator / denominator
    centre = (p + z*z / (2*n)) / (1 + z*z / n)
    half = z * sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z / n)
    return [round(100*max(0., centre-half), 2), round(100*min(1., centre+half), 2)]


def sign(positive, negative):
    n = positive + negative
    return min(1., 2*sum(comb(n, i) for i in range(min(positive, negative)+1))/2**n)


def paired(pairs):
    """Each element is (test, reference). None means unobserved per arm."""
    obs = [(x, y) for x, y in pairs if x is not None and y is not None]
    for t in pairs:
        assert set(t).issubset({0, 1, None})
    counts = Counter(obs)
    n, total = len(obs), len(pairs)
    up, down = counts[1, 0], counts[0, 1]
    low = sum((a if a is not None else 0) - (b if b is not None else 1) for a,b in pairs)
    high = sum((a if a is not None else 1) - (b if b is not None else 0) for a,b in pairs)
    ci = None
    if n:
        rng = Random(SEED)
        diffs = [x-y for x,y in obs]
        boot = sorted(sum(rng.choices(diffs, k=n)) for _ in range(20000))
        ci = [round(100*boot[i]/n, 3) for i in (499,19499)]
    return dict(n=n, missing=total-n, test_only=up, reference_only=down,
                both=counts[1, 1], neither=counts[0, 0],
                delta_pp=round(100*(up-down)/n, 3) if n else None,
                bootstrap95_pp=ci, exact_p=sign(up,down) if n else None,
                observed_bounds_pp=[round(100*t/total, 3) for t in [low, high]] if total else None)


def rate(x, n):
    assert 0 <= x <= n
    return dict(yes=x, n=n, percent=round(100*x/n, 2) if n else None, wilson95=wilson(x, n))


def holm(ps):
    """Keep both planned tests in the family even if a contrast is unavailable."""
    out = [None]*len(ps)
    prior = 0.
    for i, (p, k) in enumerate(sorted((x,j) for j,x in enumerate(ps) if x is not None)):
        prior = max(prior, min(1., p*(len(ps)-i)))
        out[k] = prior
    return out
