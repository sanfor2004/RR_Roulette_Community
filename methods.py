"""The wheel, the 11 methods that pick bets, and the checks that show whether any of them beats luck."""
import itertools
from collections import Counter

import numpy as np

from language import t

RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}


def colour_of(n):
    return "green" if n == 0 else "red" if n in RED else "black"


def facts(n):
    if n == 0:
        return "green", "zero", "zero"
    return colour_of(n), "odd" if n % 2 else "even", "1-18" if n <= 18 else "19-36"


PICKS = 12            # how many single numbers a method picks, unless the settings say more or less
WARM_UP = 6           # the bar is full and turns green after this many spins
BIAS_SPINS = 185      # 5 per number: the least that makes the bias test fair
BIAS_LIMIT = 67.98    # chi-square, 36 degrees of freedom: a fair wheel passes this 1 time in 1000
SIDES = ("red", "black", "odd", "even", "1-18", "19-36")
DOZENS = ("1st 12", "2nd 12", "3rd 12")   # 1-12, 13-24, 25-36
ROWS = ("ROW 34", "ROW 35", "ROW 36")     # the "2 to 1" boxes, named after the number beside them: 1, 4 ... 34, then 2, 5 ... 35, then 3, 6 ... 36
IN_SIDE = np.array([[side in facts(n) for n in range(37)] for side in SIDES], float)
# how much the number of right bets (three sides and a dozen) varies per spin, for the picks where it varies most
LUCK_SPREAD = max(np.std(IN_SIDE[[a, b, c]].sum(axis=0) + np.isin(np.arange(37), np.arange(d, d + 12)))
                  for a in (0, 1) for b in (2, 3) for c in (4, 5) for d in (1, 13, 25))
LUCK_LIMIT = 4          # high, because 11 methods are checked again after every spin
WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10,
         5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26]
SPOT = np.argsort(WHEEL)
GAP = np.abs(SPOT[:, None] - SPOT[None, :])
NEAR = np.maximum(0, 4 - np.minimum(GAP, 37 - GAP)).astype(float)   # close together on the wheel


GUESSES = 6           # what a method picks for every spin: colour, odd/even, low/high, dozen, row and the single numbers
KEEP = 3              # with fewer right guesses (4 or more wrong) it loses its streak, and its points
MIDDLE = np.isin(np.arange(37), np.arange(13, 25)).astype(float)       # 13 to 24


class Learner:
    """Gives new picks after every spin.

    Every method makes six guesses: colour, odd/even, low/high, a dozen, a row and single numbers.
    Every spin checks the guesses of all of them. Each right one is a point, and the points add up as long as
    at least 3 of the 6 are right. With 4 or more wrong they go back to 0. The picks come from the method the player chose, or on
    auto from the one with the most points (on a tie the current one stays). On a
    random wheel no method can really be better, so the picks win at the normal odds. It is not a
    prediction.
    """
    METHODS = ("hot", "recent", "due", "wheel area", "last 10", "cold", "repeat last", "opposite last",
               "all mid", "hot mix", "top average")
    # how to use each method, shown in the guide
    ABOUT = ("Bet what came up most", "Bet what came up most in 20 spins", "Bet what is missing for longest",
             "Bet near the last 5 on the wheel", "Bet what came up most in 10 spins", "Bet what came up least",
             "Bet the same as the last spin", "Bet the opposite of the last spin", "Always bet the middle, 13 to 24",
             "Average of hot, recent and last 10", "Vote of the 3 highest %")
    TOP = METHODS.index("top average")
    NORMAL = (3 * 18 + 12) / 37 / 4       # share of those four bets that is right by pure chance: 45%

    def __init__(self, choice=None, record=None, off=(), picks=PICKS):
        self.picks = picks                # how many single numbers every method picks
        self.choice = choice              # the method the player chose, None = auto
        self.off = self.indexes(off)      # the methods the player turned off. They are still scored, but never used
        self.record = record or {"spins": 0, "methods": {}}      # from before this window: the scores go on from there
        self.seen, self.options = [], []
        self.voters = []                  # the methods behind "top average" now, the best one first
        self.counts, self.last_seen = np.zeros(37), np.full(37, -1.0)
        # per method, for the check against luck: how many of its bets on sides and dozens were right, and how many it made
        self.wins, self.bets = np.array([self.record["methods"].get(m, (0, 0)) for m in self.METHODS], float).T
        # per method: its points, and how many of its six guesses were right on the last spin
        self.points, self.right = np.array([self.record.get("streak", {}).get(m, (0, 0)) for m in self.METHODS], int).T
        self.best = self.leading()        # the method auto would use
        self.sides = self.numbers = self.method = self.dozen = self.row = None   # what the window recommends now
        self.last = None                  # the last spin, every method's picks for it, and the method auto used

    @classmethod
    def indexes(cls, names):
        """Where these methods are in METHODS. Nothing if that would be all of them: one always stays on."""
        found = [m for m, name in enumerate(cls.METHODS) if name in names]
        return found if len(found) < len(cls.METHODS) else []

    def allowed(self, values):
        """One value per method, with the methods that are off below all others."""
        values = values.copy()
        values[self.off] = -9
        return values

    def turn_off(self, names):
        """Use every method but these. When the chosen one is turned off, auto takes over."""
        off = self.indexes(names)
        if off == self.off:
            return
        self.off = off
        if self.choice in off:
            self.choice = None
        self.best = self.leading()
        if self.seen:
            self.options[self.TOP] = self.top_average()
            self.pick()

    def pick_many(self, picks):
        """Change how many single numbers the methods pick, for the next spin too."""
        if picks != self.picks:
            seen, self.picks = self.seen, picks
            self.__init__(self.choice, self.record, [self.METHODS[m] for m in self.off], picks)
            self.follow(seen)

    def follow(self, numbers):
        """Bring the learner up to date with the whole list of spins."""
        if numbers[:len(self.seen)] != self.seen:        # an old spin was corrected: start again
            self.__init__(self.choice, self.record, [self.METHODS[m] for m in self.off], self.picks)
        for n in numbers[len(self.seen):]:
            self.learn(n)

    def learn(self, n):
        if self.options:                                 # score the old picks before learning
            self.last = n, self.options, self.best
            self.bets += 4
            for m, (sides, dozen, numbers, row) in enumerate(self.options):
                sure = sum(side in facts(n) for side in sides) + (n > 0 and (n - 1) // 12 == dozen)
                self.wins[m] += sure
                self.right[m] = sure + (n > 0 and (n - 1) % 3 == row) + (n in numbers)
            self.points = np.where(self.right >= KEEP, self.points + self.right, 0)
        self.seen.append(n)
        self.counts[n] += 1
        self.last_seen[n] = len(self.seen)

        self.ties = np.random.default_rng([n, len(self.seen)]).random(37)       # new after every spin
        recent = np.bincount(self.seen[-20:], minlength=37).astype(float)
        ranks = self.counts, recent, len(self.seen) - self.last_seen, NEAR[self.seen[-5:]].sum(axis=0)
        previous = [sides for sides, *_ in self.options] if self.last else [None] * len(ranks)
        self.options = [self.choose(w, previous[m]) for m, w in enumerate(ranks)]
        self.options += [self.choose(w + self.counts / 1000) for w in self.more_ranks(n)]
        same, other = self.METHODS.index("repeat last"), self.METHODS.index("opposite last")
        if n:                                            # the row of the last spin, or the one of the other two that came up more
            hits = [self.counts[k + 1::3].sum() for k in range(3)]
            last = (n - 1) % 3
            self.options[same] = (*self.options[same][:3], last)
            self.options[other] = (*self.options[other][:3], max((k for k in range(3) if k != last), key=lambda k: hits[k]))
        # all mid: always the same dozen and its numbers. Half of them are on every side, so the sides are the ones of hot
        _, dozen, numbers, _ = self.choose(MIDDLE)
        self.options.append((self.options[0][0], dozen, numbers, 1))
        # hot mix: how often every number came up overall, in the last 20 and in the last 10 spins, each counting for a third
        self.options.append(self.choose(sum(np.bincount(s, minlength=37) / len(s) for s in (self.seen, self.seen[-20:], self.seen[-10:]))))
        self.options.append(self.top_average())
        top, points = self.leading(), self.allowed(self.points)
        if points[top] > points[self.best]:
            self.best = top
        self.pick()

    def top_average(self):
        """The three methods with the most right guesses on the last spin vote on every bet. Only methods that are on.
        Between equal ones the points decide, and on a tied vote the best of them."""
        order = [int(m) for m in np.lexsort((-self.rates(), -self.points, -self.right)) if m != self.TOP]
        self.voters = ([m for m in order if m not in self.off] or order)[:3]
        sides, dozens, numbers, rows = zip(*(self.options[m] for m in self.voters))
        vote = lambda picks: Counter(picks).most_common(1)[0][0]             # of equal ones, the first
        votes = np.zeros(37)
        for picks in numbers:                            # a number near the top of a list counts a little more
            votes[picks] += 1 + np.linspace(.1, 0, len(picks))
        best = [int(n) for n in np.lexsort((self.ties, -votes))[:self.picks]]
        return [vote(kind) for kind in zip(*sides)], vote(dozens), best, vote(rows)

    def leading(self):
        """The method with the most points. Between equal ones the higher share of right bets decides."""
        return int(np.argmax(self.allowed(self.points + self.rates())))

    def more_ranks(self, n):
        """The methods from "last 10" to "opposite last", in the order of METHODS. Each gives every number a weight."""
        shared = np.array([len(set(facts(n)) & set(facts(k))) + ((k - 1) // 12 == (n - 1) // 12) if n and k else 0
                           for k in range(37)], float)
        return (np.bincount(self.seen[-10:], minlength=37), -self.counts, shared, -shared)

    def used(self):
        return self.best if self.choice is None else self.choice

    def result(self):
        """The last spin and the picks that the method in use had for it, or None."""
        if not self.last:
            return None
        n, options, best = self.last             # auto may have moved on since, so show what it used then
        return n, *options[best if self.choice is None else self.choice]

    def pick(self):
        """Take the picks of the method in use."""
        self.method = self.METHODS[self.used()]
        self.sides, self.dozen, self.numbers, self.row = self.options[self.used()]

    def use(self, choice):
        """Change the method (None = auto). The picks for the next spin change at once."""
        self.choice = choice
        if self.seen:
            self.pick()

    def ready(self):
        return self.spins() >= WARM_UP

    def spins(self):
        """All spins read, in this window and before."""
        return self.record["spins"] + len(self.seen)

    def new_record(self):
        return {"spins": self.spins(),
                "methods": {m: [int(w), int(b)] for m, w, b in zip(self.METHODS, self.wins, self.bets)},
                "streak": {m: [int(p), int(r)] for m, p, r in zip(self.METHODS, self.points, self.right)}}

    def rates(self):
        """Each method's share of right bets on sides and dozens so far."""
        return self.wins / np.maximum(1, self.bets)

    def beats_luck(self):
        """Is the best method further above 45% than luck explains, with this many methods to pick the best from?"""
        with np.errstate(divide="ignore", invalid="ignore"):
            z = (self.wins - self.bets * self.NORMAL) / (LUCK_SPREAD * np.sqrt(self.bets / 4))
        return bool(np.nanmax(self.allowed(z), initial=0) > LUCK_LIMIT)

    def choose(self, weights, previous=None):
        """A method's best colour, odd/even, low/high, dozen, single numbers and row.
        The sides always differ from `previous`, the ones this method had for the last spin."""
        totals = IN_SIDE @ weights
        lead = [totals[i] - totals[i + 1] for i in (0, 2, 4)]
        sides = [SIDES[2 * i + (lead[i] < 0)] for i in range(3)]
        if sides == previous:                          # swap the closest call
            i = int(np.argmin(np.abs(lead)))
            sides[i] = SIDES[2 * i + (lead[i] >= 0)]
        numbers = [int(i) for i in np.lexsort((self.ties, -weights))]      # equal numbers in a random order
        dozen = int(np.argmax(weights[1:].reshape(3, 12).sum(axis=1)))
        row = int(np.argmax(weights[1:].reshape(12, 3).sum(axis=0)))
        return sides, dozen, numbers[:self.picks], row


# ---------- checks on all saved spins ----------
def bias(numbers):
    """Compares how often every number came up with what a fair wheel gives (chi-square test)."""
    total = len(numbers)
    if total < BIAS_SPINS:
        return t("Bias check {n}/{need}", n=total, need=BIAS_SPINS)
    chi = ((np.bincount(numbers, minlength=37) - total / 37) ** 2).sum() / (total / 37)
    return t("Maybe biased!") if chi > BIAS_LIMIT else t("Wheel looks fair")


def complete(record, rows, picks=PICKS, off=()):
    """Adds what a record from an older version doesn't have, worked out again from the saved spins:
    the scores of new methods, and the points."""
    missing = [m for m in Learner.METHODS if m not in record["methods"]]
    if missing or "streak" not in record:
        again = replayed_record(rows[max(0, len(rows) - record["spins"]):], picks, off)     # the same spins as the other methods
        record["methods"].update({m: again["methods"][m] for m in missing})
        record["streak"] = again["streak"]
    return record


def replayed_record(rows, picks=PICKS, off=()):
    """What new_record() gives after all these spins."""
    record = None
    for _, session in itertools.groupby(rows, key=lambda r: r["session"]):
        learner = Learner(record=record, off=off, picks=picks)
        for r in session:
            learner.learn(r["number"])
        record = learner.new_record()
    return record or Learner().new_record()


def past_picks(rows, picks=PICKS, off=()):
    """The spins that had a pick, oldest first: [(number, what every method had picked for it)...]."""
    found, record = [], None
    for _, session in itertools.groupby(rows, key=lambda r: r["session"]):
        learner = Learner(record=record, off=off, picks=picks)
        for n in (r["number"] for r in session if r["number"] is not None):
            if learner.options:                  # the first spin of a session has no pick
                found.append((n, learner.options))
            learner.learn(n)
        record = learner.new_record()
    return found


def replay(rows, picks=PICKS, off=()):
    """Bets 1k on each side and the dozen, and 1k on each of the numbers, with every method over the saved spins.
    Returns the spins bet on, and [won on sides and dozen, won on numbers] for each method, in thousands."""
    won, spins, record = np.zeros((len(Learner.METHODS), 2), int), 0, None
    for _, session in itertools.groupby(rows, key=lambda r: r["session"]):
        learner = Learner(record=record, off=off, picks=picks)
        for n in (r["number"] for r in session if r["number"] is not None):
            if learner.options:
                spins += 1
                for m, (sides, dozen, numbers, _) in enumerate(learner.options):
                    won[m, 0] += sum(1 if side in facts(n) else -1 for side in sides)
                    won[m, 0] += 2 if n and (n - 1) // 12 == dozen else -1
                    won[m, 1] += 36 * (n in numbers) - len(numbers)
            learner.learn(n)
        record = learner.new_record()
    return spins, won


def shares(numbers):
    """How often each side came up: [("red", times, share)...]."""
    c = Counter(f for n in numbers for f in set(facts(n)))
    return [(k, c[k], c[k] / len(numbers)) for k in ("red", "black", "green", "odd", "even", "1-18", "19-36")] if numbers else []
