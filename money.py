"""Your chips: what you won or lost, how much to bet, when to stop, and what a betting plan can do."""
import numpy as np

from methods import DOZENS, IN_SIDE, PICKS, SIDES, facts

PAYOUT_SECONDS = 8    # wins are paid by then. Chips that appear later in a round were bought
TABLE_LIMIT = 200     # the most the table takes on one spot, in thousands


class Wallet:
    """Works out wins and losses from the chip totals, in thousands.

    Betting takes chips out of the row and cancelling puts them back, so each round is judged by its
    highest total: that is what you had before betting. This round's highest minus the last one's is
    what the spin between them won or lost.
    """

    def __init__(self, settings):
        self.settings = settings
        self.have = self.top = self.before = self.start = self.opened = None
        self.new_round = True

    def spin(self):
        self.new_round = True

    def update(self, t, total):
        if self.new_round:
            self.before, self.top, self.opened, self.new_round = self.top, total, t, False
        elif total > self.top:
            if self.before is None or t - self.opened > PAYOUT_SECONDS:     # bought, not won
                extra = total - self.top
                self.start = None if self.start is None else self.start + extra
                self.before = None if self.before is None else self.before + extra
            self.top = total
        self.have = total
        if self.start is None:
            self.start = self.top

    def last_spin(self):
        return None if self.before is None else self.top - self.before

    def session(self):
        return None if self.start is None else self.top - self.start

    def limits(self):
        """(stop at, goal) in thousands, or None. Bought chips move both up."""
        if not self.start:
            return None
        return limits(self.start, self.settings)

    def advice(self):
        """"stop" at the loss limit, "goal" at the win goal, otherwise None."""
        if self.top == 0:
            return "stop"
        if not self.limits():
            return None
        low, high = self.limits()
        return "stop" if self.top <= low else "goal" if self.top >= high else None


def bet_results(stake, number):
    """What this bet wins on every spot, and what it does when this number comes up:
    [(spot, how many numbers it covers, won when right, won or lost with this number)...]."""
    spots = [(side.upper(), 18, 1, side in facts(number)) for side in SIDES]
    spots += [(DOZENS[d], 12, 2, number > 0 and (number - 1) // 12 == d) for d in range(3)]
    spots.append((f"NUMBER {number}", 1, 35, True))
    return [(name, covers, stake * pays, stake * pays if right else -stake) for name, covers, pays, right in spots]


def limits(start, settings):
    return start - max(1, start * settings["loss_limit"] // 100), start + max(1, start * settings["win_goal"] // 100)


def stakes(have, settings):
    """How much to put on each kind of bet, in thousands: (sides, on each, dozen, numbers, on each, on 0).

    The settings give the share of your chips for each. The smallest chip is 1k, so with few chips it makes
    fewer bets instead of bigger ones: never over the total share (or one 1k chip). No spot gets more than
    the table takes.
    """
    want, side, dozen, numbers, zero = (settings[k] for k in ("sides", "side_share", "dozen_share", "numbers_share", "zero_share"))
    total = want * side + dozen + numbers + zero
    left = max(1, have * total // 100) if have > 0 and total else 0
    each = min(TABLE_LIMIT, max(1, have * side // 100))
    sides = min(want, left // each)
    left -= sides * each
    on_zero = min(left, TABLE_LIMIT, max(1, have * zero // 100)) if zero and sides == want else 0      # the fixed bet comes right after the sides
    left -= on_zero
    on_dozen = min(TABLE_LIMIT, max(1, have * dozen // 100)) if dozen else 0
    if sides < want or on_dozen > left:
        on_dozen = 0
    left -= on_dozen
    complete = sides == want and (on_dozen or not dozen)      # numbers only once the better bets are made
    left = min(left, max(1, have * numbers // 100)) if numbers and complete else 0
    return sides, each, on_dozen, min(PICKS, left), min(TABLE_LIMIT, left // PICKS) if left >= PICKS else 1, on_zero


def simulate(spins, method, money, settings):
    """Plays spins from past_picks() with the picks of one method, starting with this much money (in thousands).
    Returns one line per spin: (number, [(what was bet on, was it right)...], total bet, won or lost, money after it)."""
    lines = []
    for n, options in spins:
        sides, dozen, numbers = options[method]
        count, each, on_dozen, spots, on_number, on_zero = stakes(money, settings)
        bets = [(side.upper(), side in facts(n), each, 1) for side in sides[:count]]
        if on_dozen:
            bets.append((DOZENS[dozen], n > 0 and (n - 1) // 12 == dozen, on_dozen, 2))
        if on_zero:
            bets.append(("0", n == 0, on_zero, 35))
        change = sum(chips * pays if right else -chips for _, right, chips, pays in bets)
        shown, total = [(name, right) for name, right, *_ in bets], count * each + on_dozen + on_zero + spots * on_number
        if spots:
            hit = n in numbers[:spots]
            change += on_number * (36 * hit - spots)
            shown.append((f"{spots} NUMBER{'S' if spots > 1 else ''}", hit))
        money += change
        lines.append((n, shown, total, change, money))
    return lines


def plan_check(have, settings, players=4000, spins=2000):
    """Plays this plan many times with random numbers, always betting the same, until the goal or the loss limit.
    Returns (share that reached the goal, share that hit the limit, typical number of spins, average cost per spin)."""
    sides, each, dozen, numbers, on_number, zero = stakes(have, settings)
    bet = sides * each + dozen + numbers * on_number + zero
    if not bet:
        return None
    n = np.arange(37)
    pays = sum((IN_SIDE[SIDES.index(s)] * 2 * each for s in ("red", "odd", "1-18")[:sides]), np.zeros(37)) - bet
    pays += 3 * dozen * ((n >= 13) & (n <= 24)) + 36 * on_number * ((n > 0) & (n % 3 == 0) & (n <= 3 * numbers))
    pays += 36 * zero * (n == 0)
    low, high = limits(have, settings)
    chips, ended = np.full(players, float(have)), np.full(players, spins)
    rng = np.random.default_rng(1)
    playing = np.arange(players)
    for spin in range(1, spins + 1):
        chips[playing] += pays[rng.integers(0, 37, len(playing))]
        out = (chips[playing] <= max(low, 0)) | (chips[playing] >= high)
        ended[playing[out]] = spin
        playing = playing[~out]
        if not len(playing):
            break
    return float((chips >= high).mean()), float((chips <= max(low, 0)).mean()), int(np.median(ended)), bet / 37
