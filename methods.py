"""The wheel, the 18 methods that pick bets, and the checks that show whether any of them beats luck."""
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


PICKS = 12            # how many single numbers a method picks. 12 fit in the window
WARM_UP = 6           # the bar is full and turns green after this many spins
BIAS_SPINS = 185      # 5 per number: the least that makes the bias test fair
BIAS_LIMIT = 67.98    # chi-square, 36 degrees of freedom: a fair wheel passes this 1 time in 1000
SIDES = ("red", "black", "odd", "even", "1-18", "19-36")
DOZENS = ("1st 12", "2nd 12", "3rd 12")   # 1-12, 13-24, 25-36
IN_SIDE = np.array([[side in facts(n) for n in range(37)] for side in SIDES], float)
# how much the number of right bets (three sides and a dozen) varies per spin, for the picks where it varies most
LUCK_SPREAD = max(np.std(IN_SIDE[[a, b, c]].sum(axis=0) + np.isin(np.arange(37), np.arange(d, d + 12)))
                  for a in (0, 1) for b in (2, 3) for c in (4, 5) for d in (1, 13, 25))
LUCK_LIMIT = 4          # high, because 18 methods are checked again after every spin
WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10,
         5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26]
SPOT = np.argsort(WHEEL)
GAP = np.abs(SPOT[:, None] - SPOT[None, :])
NEAR = np.maximum(0, 4 - np.minimum(GAP, 37 - GAP)).astype(float)   # close together on the wheel


TREND = "trend"         # a choice like auto: the method that is climbing the most, never the one on top
TREND_SPINS = 10        # climbing = right more often in the newer half of these last spins than in the older half
TREND_START = WARM_UP - 1   # the first spin has no pick. Before this many spins with one, trend uses the same method as auto


class Learner:
    """Gives new picks after every spin.

    Every method chooses four bets: colour, odd/even, low/high and a dozen (and 12 numbers).
    Every spin checks the bets of all of them. The picks come from the method the player chose, or on
    auto from the one with the highest share of right bets (on a tie the current one stays), or on
    trend from the one that is climbing the most, but isn't on top. On a
    random wheel no method can really be better, so the picks win at the normal odds. It is not a
    prediction.
    """
    METHODS = ("balance", "hot", "recent", "due", "after colour", "wheel area",
               "last 10", "cold", "one hit", "last digit", "repeat last", "opposite last",
               "after dozen", "after 2 colours", "neighbours", "across wheel", "random", "all together")
    # how to use each method, shown in the guide
    ABOUT = ("Bet the sides that are behind", "Bet what came up most", "Bet what came up most in 20 spins",
             "Bet what is missing for longest", "Bet what follows the last colour", "Bet near the last 5 on the wheel",
             "Bet what came up most in 10 spins", "Bet what came up least", "Bet numbers that hit exactly once",
             "Bet the most common last digit", "Bet the same as the last spin", "Bet the opposite of the last spin",
             "Bet what follows the last dozen", "Bet what follows the last 2 colours", "Bet next to the last number",
             "Bet the far side of the wheel", "Bet anything, it is pure chance", "Bet what most methods agree on")
    NORMAL = (3 * 18 + 12) / 37 / 4       # share of those four bets that is right by pure chance: 45%

    def __init__(self, choice=None, record=None):
        self.choice = choice              # the method the player chose, None = auto, or TREND
        self.record = record or {"spins": 0, "methods": {}}      # from before this window: the scores go on from there
        self.seen = []
        self.counts, self.last_seen = np.zeros(37), np.full(37, -1.0)
        self.after = {c: np.zeros(37) for c in ("red", "black", "green")}
        # per method: how many of its four bets were right, and how many bets it made
        self.wins, self.bets = np.array([self.record["methods"].get(m, (0, 0)) for m in self.METHODS], float).T
        self.best = int(np.argmax(self.rates()))      # the method auto would use
        self.scores = [np.array(row, float) for row in self.record.get("recent", [])]    # right bets per method, for each of the last spins
        self.climber = self.best          # the method trend would use
        self.climber = self.find_climber()
        self.sides = self.numbers = self.method = self.dozen = None   # what the window recommends now
        self.last = None                  # the last spin, every method's picks for it, and the methods auto and trend used

    def follow(self, numbers):
        """Bring the learner up to date with the whole list of spins."""
        if numbers[:len(self.seen)] != self.seen:        # an old spin was corrected: start again
            self.__init__(self.choice, self.record)
        for n in numbers[len(self.seen):]:
            self.learn(n)

    def learn(self, n):
        if self.sides:                                   # score the old picks before learning
            self.last = n, self.options, self.best, self.climber
            before = self.wins.copy()
            self.bets += 4
            for m, (sides, dozen, _) in enumerate(self.options):
                self.wins[m] += sum(side in facts(n) for side in sides) + (n > 0 and (n - 1) // 12 == dozen)
            self.scores = (self.scores + [self.wins - before])[-TREND_SPINS:]
        if self.seen:
            self.after[colour_of(self.seen[-1])][n] += 1
        self.seen.append(n)
        self.counts[n] += 1
        self.last_seen[n] = len(self.seen)

        self.ties = np.random.default_rng([n, len(self.seen)]).random(37)       # new after every spin
        recent = np.bincount(self.seen[-20:], minlength=37).astype(float)
        # balance: the further a side is below its normal 48.6%, the more its numbers are backed
        behind = IN_SIDE.T @ (len(self.seen) * 18 / 37 - IN_SIDE @ self.counts)
        ranks = (behind, self.counts, recent, len(self.seen) - self.last_seen, self.after[colour_of(n)],
                 NEAR[self.seen[-5:]].sum(axis=0))
        # balance backs the dozen that came up least, the other methods the dozen they rank highest
        previous = [sides for sides, _, _ in self.options] if self.last else [None] * len(ranks)
        self.options = [self.choose(w, -self.counts if m == 0 else w, previous[m]) for m, w in enumerate(ranks)]
        self.options += [self.choose(w + self.counts / 1000, w + self.counts / 1000) for w in self.more_ranks(n)]
        votes = np.zeros(37)                             # all together: one vote from every other method but random
        for sides, dozen, _ in self.options[:-1]:
            votes += sum(IN_SIDE[SIDES.index(side)] for side in sides)
            votes[dozen * 12 + 1:dozen * 12 + 13] += 1
        self.options.append(self.choose(votes, votes))
        rates = self.rates()
        top = int(np.argmax(rates))
        if rates[top] > rates[self.best]:
            self.best = top
        self.climber = self.find_climber()
        self.pick()

    def climbs(self):
        """How much more often every method was right in the newer half of the last spins than in the older half.
        None = too few spins."""
        half = len(self.scores) // 2
        if len(self.scores) < TREND_START:
            return None
        return (sum(self.scores[-half:]) - sum(self.scores[-2 * half:-half])) / (4 * half)

    def find_climber(self):
        """The method that climbs the most. Not the top one: that is what auto uses. On a tie the current one stays."""
        climbs = self.climbs()
        if climbs is None:
            return self.best
        climbs = climbs.copy()
        climbs[self.best] = -9
        return self.climber if climbs[self.climber] == climbs.max() else int(np.argmax(climbs))

    def more_ranks(self, n):
        """The other methods, in the order of METHODS. Each gives every number a weight."""
        numbers = np.arange(37)
        digit = np.array([self.counts[1:][numbers[1:] % 10 == k % 10].sum() for k in numbers])
        shared = np.array([len(set(facts(n)) & set(facts(k))) + ((k - 1) // 12 == (n - 1) // 12) if n and k else 0
                           for k in numbers], float)
        dozen = lambda k: (k - 1) // 12 if k else None
        colours = [colour_of(k) for k in self.seen]
        after = lambda same: np.bincount([self.seen[i + 1] for i in range(len(self.seen) - 1) if same(i)], minlength=37)
        return (np.bincount(self.seen[-10:], minlength=37), -self.counts, self.counts == 1, digit, shared, -shared,
                after(lambda i: dozen(self.seen[i]) == dozen(n)),
                after(lambda i: i > 0 and colours[i - 1:i + 1] == colours[-2:]),
                NEAR[n], NEAR[WHEEL[(WHEEL.index(n) + 18) % 37]],
                np.random.default_rng([len(self.seen), n]).random(37))

    def used(self):
        return in_use(self.choice, self.best, self.climber)

    def result(self):
        """The last spin and the picks that the method in use had for it, or None."""
        if not self.last:
            return None
        n, options, *used = self.last            # auto and trend may have moved on since, so show what they used then
        return n, *options[in_use(self.choice, *used)]

    def pick(self):
        """Take the picks of the method in use."""
        self.method = self.METHODS[self.used()]
        self.sides, self.dozen, self.numbers = self.options[self.used()]

    def use(self, choice):
        """Change the method (None = auto, or TREND). The picks for the next spin change at once."""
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
                "recent": [[int(v) for v in row] for row in self.scores]}

    def rates(self):
        """Each method's share of right bets so far."""
        return self.wins / np.maximum(1, self.bets)

    def margin(self):
        """How far each share can be off by luck alone (95 of 100 times). Smaller with more spins."""
        return 1.96 * LUCK_SPREAD / 4 / np.sqrt(np.maximum(1, self.bets / 4))

    def beats_luck(self):
        """Is the best method further above 45% than luck explains, with this many methods to pick the best from?"""
        with np.errstate(divide="ignore", invalid="ignore"):
            z = (self.wins - self.bets * self.NORMAL) / (LUCK_SPREAD * np.sqrt(self.bets / 4))
        return bool(np.nanmax(z, initial=0) > LUCK_LIMIT)

    def choose(self, weights, dozen_weights, previous=None):
        """A method's best colour, odd/even, low/high, dozen and single numbers.
        The sides always differ from `previous`, the ones this method had for the last spin."""
        totals = IN_SIDE @ weights
        lead = [totals[i] - totals[i + 1] for i in (0, 2, 4)]
        sides = [SIDES[2 * i + (lead[i] < 0)] for i in range(3)]
        if sides == previous:                          # swap the closest call
            i = int(np.argmin(np.abs(lead)))
            sides[i] = SIDES[2 * i + (lead[i] >= 0)]
        numbers = [int(i) for i in np.lexsort((self.ties, -weights))]      # equal numbers in a random order
        dozen = int(np.argmax(dozen_weights[1:].reshape(3, 12).sum(axis=1)))
        return sides, dozen, numbers[:PICKS]


# ---------- checks on all saved spins ----------
def bias(numbers):
    """Compares how often every number came up with what a fair wheel gives (chi-square test)."""
    total = len(numbers)
    if total < BIAS_SPINS:
        return t("Bias check {n}/{need}", n=total, need=BIAS_SPINS)
    chi = ((np.bincount(numbers, minlength=37) - total / 37) ** 2).sum() / (total / 37)
    return t("Maybe biased!") if chi > BIAS_LIMIT else t("Wheel looks fair")


def in_use(choice, auto, trend):
    """The method behind a choice."""
    return auto if choice is None else trend if choice == TREND else choice


def recent_scores(rows):
    """What new_record() keeps for trend, worked out again from the saved spins. For records from before trend existed."""
    record = None
    for _, session in itertools.groupby(rows, key=lambda r: r["session"]):
        learner = Learner(record=record)
        for r in session:
            learner.learn(r["number"])
        record = learner.new_record()
    return record["recent"] if record else []


def past_picks(rows):
    """The spins that had a pick, oldest first: [(number, what every method had picked for it)...]."""
    found = []
    for _, session in itertools.groupby(rows, key=lambda r: r["session"]):
        learner = Learner()
        for n in (r["number"] for r in session if r["number"] is not None):
            if learner.sides:                    # the first spin of a session has no pick
                found.append((n, learner.options))
            learner.learn(n)
    return found


def replay(rows):
    """Bets 1k on each side and the dozen, and 1k on each of the 12 numbers, with every method over the saved spins.
    Returns the spins bet on, and [won on sides and dozen, won on numbers] for each method, in thousands."""
    won, spins = np.zeros((len(Learner.METHODS), 2), int), 0
    for _, session in itertools.groupby(rows, key=lambda r: r["session"]):
        learner = Learner()
        for n in (r["number"] for r in session if r["number"] is not None):
            if learner.sides:
                spins += 1
                for m, (sides, dozen, numbers) in enumerate(learner.options):
                    won[m, 0] += sum(1 if side in facts(n) else -1 for side in sides)
                    won[m, 0] += 2 if n and (n - 1) // 12 == dozen else -1
                    won[m, 1] += 36 * (n in numbers) - PICKS
            learner.learn(n)
    return spins, won


def shares(numbers):
    """How often each side came up: [("red", times, share)...]."""
    c = Counter(f for n in numbers for f in set(facts(n)))
    return [(k, c[k], c[k] / len(numbers)) for k in ("red", "black", "green", "odd", "even", "1-18", "19-36")] if numbers else []
