"""Looks for a pattern in all saved spins: does anything happen more often than on a fair wheel?

Every check is compared with thousands of random wheels that made the same number of spins. Several checks are made,
and again after every new spin, so one odd result is normal: only a very rare one counts as strong.
"""
import numpy as np

from methods import IN_SIDE, SIDES, WHEEL

ENOUGH = 100            # with fewer spins than this nothing can be said
MOST = 2000             # the last spins that are checked
WHEELS = 4000           # random wheels to compare with
STRONG, UNUSUAL = .0005, .05    # how rare: strong = 1 in 2000 fair wheels
AREA = 5                # neighbouring pockets that are counted together
LAGS = 10               # "soon again" = within this many spins
POCKET = np.argsort(WHEEL)                      # where every number is on the wheel
COLOUR = IN_SIDE[SIDES.index("red")] + 2 * IN_SIDE[SIDES.index("black")]      # 0 for green
DOZEN = (np.arange(37) + 11) // 12              # 0 for the zero


def counts(values):
    """How often 0-36 came up in every row."""
    rows = len(values)
    return np.bincount((values + 37 * np.arange(rows)[:, None]).ravel(), minlength=37 * rows).reshape(rows, 37)


def area(values):
    """The best run of neighbours in every row: (where it starts, how often it came up)."""
    c = counts(values)
    sums = sum(np.roll(c, -k, axis=1) for k in range(AREA))
    return sums.argmax(axis=1), sums.max(axis=1)


def same(groups, first, second):
    """The share of pairs in the same group. The zero is left out."""
    a, b = groups[first], groups[second]
    both = (a > 0) & (b > 0)
    return ((a == b) & both).sum(axis=1) / np.maximum(1, both.sum(axis=1))


def measure(spins, pairs):
    """Every check for every row of spins: {name: (result, what it was about)}. pairs[k] = spins k apart in one session."""
    now, before = spins[:, pairs[1] + 1], spins[:, pairs[1]]
    c = counts(spins)
    jump = lambda k: area((POCKET[spins[:, pairs[k] + k]] - POCKET[spins[:, pairs[k]]]) % 37)
    sides = c @ IN_SIDE.T
    again = sum((spins[:, pairs[k] + k] == spins[:, pairs[k]]).sum(axis=1) for k in range(1, LAGS + 1))
    part, jump1, jump2 = area(POCKET[spins]), jump(1), jump(2)
    return {"One number too often": (c.max(axis=1), c.argmax(axis=1)), "One part of the wheel": part[::-1],
            "One side too often": (sides.max(axis=1), sides.argmax(axis=1)),
            "Fixed jump from the last spin": jump1[::-1], "Fixed jump from 2 spins ago": jump2[::-1],
            "Same colour again": (same(COLOUR, before, now), None), "Same dozen again": (same(DOZEN, before, now), None),
            "Same number soon again": (again, None)}


def describe(name, about):
    """What the result is about, in numbers and table labels."""
    if name == "One number too often":
        return str(about)
    if name == "One side too often":
        return SIDES[about].upper()
    if name == "One part of the wheel":
        return " ".join(str(WHEEL[(about + k) % 37]) for k in range(AREA))
    return f"+{about}...{(about + AREA - 1) % 37}" if name.startswith("Fixed") else ""


def check(rows):
    """The checks on the saved spins: [(name, about, seen, normal, how rare)...], or [] with too few spins.
    How rare = the share of fair wheels with a result at least this odd."""
    rows = rows[-MOST:]
    if len(rows) < ENOUGH:
        return []
    spins = np.array([[r["number"] for r in rows]])
    session = np.array([r["session"] for r in rows])
    pairs = {k: np.flatnonzero(session[k:] == session[:-k]) for k in range(1, LAGS + 1)}
    if len(pairs[2]) < ENOUGH // 2:             # nearly every spin in its own session
        return []
    rng, parts, step = np.random.default_rng(1), [], 500
    for _ in range(WHEELS // step):             # in parts, to save memory
        parts.append({k: v for k, (v, _) in measure(rng.integers(0, 37, (step, len(rows))), pairs).items()})
    found = []
    for name, (value, about) in measure(spins, pairs).items():
        fair, seen = np.concatenate([p[name] for p in parts]), value[0]
        high = (1 + (fair >= seen).sum()) / (1 + len(fair))
        low = (1 + (fair <= seen).sum()) / (1 + len(fair))
        rare = high if about is not None else min(1, 2 * min(high, low))      # "again" can be too often or too rare
        share = name in ("Same colour again", "Same dozen again")
        show = (lambda v: f"{v:.0%}") if share else (lambda v: f"{v:.0f}x")
        found.append((name, describe(name, None if about is None else about[0]), show(seen), show(np.median(fair)), float(rare)))
    return found


def level(rare):
    return "strong" if rare <= STRONG else "unusual" if rare <= UNUSUAL else "normal"
