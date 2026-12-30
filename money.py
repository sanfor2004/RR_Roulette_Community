"""Your chips: what you won or lost, how much to bet, when to stop, and what a betting plan can do."""
import numpy as np

from methods import DOZENS, IN_SIDE, ROWS, SIDES, facts

PAYOUT_SECONDS = 8    # wins are paid by then. Chips that appear later in a round were bought
TABLE_LIMIT = 200     # the most the table takes on one spot, in thousands
# ways to size the bets, for the Goal tab, and how each one works
SYSTEMS = {
    "Same bet": "The first bet on red, every spin",
    "Paroli": "Double after a win. After 3 wins in a row, start again",
    "Two dozens": "The first bet on each of two dozens. Wins 65% of spins",
    "D'Alembert": "One bet more after a loss, one less after a win",
    "Martingale": "Double after a loss, up to 200k. Start again after a win",
    "Biggest bet": "Up to 200k on red every spin, whatever the first bet is",
}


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
        self.step, self.style, self.changed = 0, settings["bet_style"], False      # where you were in Paroli or D'Alembert before the last spin

    def spin(self):
        if not self.new_round:
            self.step, self.changed = self.level(), False
        self.new_round = True

    def level(self):
        """Where you are in Paroli or D'Alembert now. It follows what your chips really did: a spin without a bet changes nothing."""
        if self.style != self.settings["bet_style"]:                  # another way to bet was chosen: it starts with the next spin
            self.step, self.style, self.changed = 0, self.settings["bet_style"], True
        if self.changed or self.new_round or self.last_spin() is None:
            return self.step
        return int(next_level(self.style, self.step, self.last_spin()))

    def bets(self):
        """How much to put on each kind of bet now, like stakes()."""
        return raised(stakes(self.bet_from(), self.settings), int(times(self.style, self.level())), self.top or 0)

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

    def bet_from(self):
        """The chips for stakes(): the ones you had before this round's bets, or the ones you started with."""
        return bet_from(self.top, self.start, self.settings)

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
    spots += [(ROWS[r], 12, 2, number > 0 and (number - 1) % 3 == r) for r in range(3)]
    spots.append((f"NUMBER {number}", 1, 35, True))
    return [(name, covers, stake * pays, stake * pays if right else -stake) for name, covers, pays, right in spots]


def next_level(style, level, change):
    """The place in Paroli or D'Alembert after a spin that won or lost this much. Works for one player or many."""
    if style == "paroli":
        after = np.where(np.greater(change, 0), (level + 1) % 3, 0)
    elif style == "dalembert":
        after = np.where(np.greater(change, 0), np.maximum(level - 1, 0), level + 1)
    else:
        return level * 0
    return np.where(np.equal(change, 0), level, after)


def times(style, level):
    """How many times the first bet that is: Paroli 1, 2, 4 and D'Alembert 1, 2, 3 and so on."""
    return 2 ** level if style == "paroli" else level + 1 if style == "dalembert" else level * 0 + 1


def total(bets):
    sides, each, dozen, numbers, on_number, zero, row = bets
    return sides * each + dozen + row + numbers * on_number + zero


def raised(bets, by, have):
    """These bets this many times bigger, but never more than your chips or the table's limit. The fixed bet on 0 stays."""
    sides, each, dozen, numbers, on_number, zero, row = bets
    by = min(by, max(1, have // max(1, total(bets))))
    each, dozen, on_number, row = (min(TABLE_LIMIT, chips * by) for chips in (each, dozen, on_number, row))
    return sides, each, dozen, numbers, on_number, zero, row


def limits(start, settings):
    """(stop at, goal). Switched off = until the chips are gone, and no goal."""
    lose, win = settings["loss_limit"], settings["win_goal"]
    return start - max(1, start * lose // 100) if lose else 0, start + max(1, start * win // 100) if win else float("inf")


def bet_from(have, start, settings):
    """The chips that the bet sizes are worked out from. "Share" = the ones you have. The others = the chips you
    started with, until half of them are gone. Then the bets get smaller, never bigger."""
    if settings["bet_style"] != "share" and start and have and have * 2 >= start:
        if total(stakes(start, settings)) <= have:
            return start
    return have or 0


def stakes(have, settings):
    """How much to put on each kind of bet, in thousands: (sides, on each, dozen, numbers, on each, on 0, row).

    The settings give the share of your chips for each. The smallest chip is 1k, so with few chips it makes
    fewer bets instead of bigger ones: never over the total share (or one 1k chip). No spot gets more than
    the table takes.
    """
    want, side, dozen, row, numbers, zero = (settings[k] for k in ("sides", "side_share", "dozen_share", "row_share", "numbers_share", "zero_share"))
    total = want * side + dozen + row + numbers + zero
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
    on_row = min(TABLE_LIMIT, max(1, have * row // 100)) if row else 0
    if sides < want or on_row > left or dozen and not on_dozen:
        on_row = 0
    left -= on_row
    many = settings["numbers_count"]
    complete = sides == want and (on_dozen or not dozen) and (on_row or not row)      # numbers only once the better bets are made
    left = min(left, max(1, have * numbers // 100)) if numbers and complete else 0
    return sides, each, on_dozen, min(many, left), min(TABLE_LIMIT, left // many) if left >= many else 1, on_zero, on_row


def simulate(spins, method, money, settings):
    """Plays spins from past_picks() with the picks of one method, starting with this much money (in thousands).
    Returns one line per spin: (number, [(what was bet on, was it right)...], total bet, won or lost, money after it)."""
    lines, start, level, style = [], money, 0, settings["bet_style"]
    for n, options in spins:
        sides, dozen, numbers, row = options[method]
        count, each, on_dozen, spots, on_number, on_zero, on_row = raised(
            stakes(bet_from(money, start, settings), settings), int(times(style, level)), money)
        bets = [(side.upper(), side in facts(n), each, 1) for side in sides[:count]]
        if on_dozen:
            bets.append((DOZENS[dozen], n > 0 and (n - 1) // 12 == dozen, on_dozen, 2))
        if on_row:
            bets.append((ROWS[row], n > 0 and (n - 1) % 3 == row, on_row, 2))
        if on_zero:
            bets.append(("0", n == 0, on_zero, 35))
        change = sum(chips * pays if right else -chips for _, right, chips, pays in bets)
        shown, bet = [(name, right) for name, right, *_ in bets], count * each + on_dozen + on_row + on_zero + spots * on_number
        if spots:
            hit = n in numbers[:spots]
            change += on_number * (36 * hit - spots)
            shown.append((f"{spots} NUMBER{'S' if spots > 1 else ''}", hit))
        money += change
        level = int(next_level(style, level, change))
        lines.append((n, shown, bet, change, money))
    return lines


def pays(bets):
    """What these bets win or lose with each of the 37 numbers, for picks that overlap like they usually do."""
    sides, each, dozen, numbers, on_number, zero, row = bets
    n = np.arange(37)
    won = sum((IN_SIDE[SIDES.index(s)] * 2 * each for s in ("red", "odd", "1-18")[:sides]), np.zeros(37))
    won += 3 * dozen * ((n >= 13) & (n <= 24)) + 36 * on_number * np.isin(n, [*range(3, 37, 3), *range(1, 37, 3), *range(2, 37, 3), 0][:numbers])
    return won + 36 * zero * (n == 0) + 3 * row * (n % 3 == 1) - total(bets)


def plan_check(have, settings, players=4000, spins=2000):
    """Plays this plan many times with random numbers, starting from the same first bet, until the goal or the loss limit.
    Returns (share that reached the goal, share that hit the limit, typical number of spins, average cost per spin)."""
    first, style = stakes(have, settings), settings["bet_style"]
    if not total(first):
        return None
    most = {"paroli": 4, "dalembert": TABLE_LIMIT}.get(style, 1)      # every spot is at the table's limit by then
    steps = [raised(first, by, 10 ** 9) for by in range(1, most + 1)]
    results, totals = np.array([pays(bets) for bets in steps]), np.array([total(bets) for bets in steps])
    low, high = limits(have, settings)
    chips, ended, level = np.full(players, float(have)), np.full(players, spins), np.zeros(players, int)
    rng = np.random.default_rng(1)
    playing, bet, count = np.arange(players), 0, 0
    for spin in range(1, spins + 1):
        by = np.minimum(np.minimum(times(style, level[playing]), most), np.maximum(1, chips[playing] // totals[0])).astype(int) - 1
        change = results[by, rng.integers(0, 37, len(playing))]
        bet, count = bet + int(totals[by].sum()), count + len(playing)
        chips[playing] += change
        level[playing] = next_level(style, level[playing], change)
        out = (chips[playing] <= max(low, 0)) | (chips[playing] >= high)
        ended[playing[out]] = spin
        playing = playing[~out]
        if not len(playing):
            break
    return float((chips >= high).mean()), float((chips <= max(low, 0)).mean()), int(np.median(ended)), bet / count / 37


def goal_check(have, goal, first, system, players=4000, spins=1000):
    """Plays one of SYSTEMS many times with random numbers, until the goal is reached or every chip is gone.
    Returns (share that reached the goal, share that lost everything, share still playing after all these spins)."""
    chips, level = np.full(players, float(have)), np.zeros(players, int)      # level = where each player is in the system
    rng = np.random.default_rng(1)
    for _ in range(spins):
        playing = np.flatnonzero((chips > 0) & (chips < goal))
        if not len(playing):
            break
        now, step, n = chips[playing], level[playing], rng.integers(0, 37, len(playing))
        if system == "Two dozens":
            bet = np.minimum(first, now / 2)                                  # on each
            chips[playing] += np.where((n >= 1) & (n <= 24), bet, -2 * bet)
            continue
        won = (n >= 1) & (n <= 18)                                            # as many numbers as red has
        if system == "Paroli":
            bet, after = first * 2 ** step, np.where(won, (step + 1) % 3, 0)
        elif system == "Martingale":
            bet, after = first * 2 ** step, np.where(won, 0, np.minimum(step + 1, 8))      # 2 ** 8 is over the limit from 1k on
        elif system == "D'Alembert":
            bet, after = first * (step + 1), np.where(won, np.maximum(step - 1, 0), step + 1)
        else:
            bet, after = np.minimum(TABLE_LIMIT, goal - now) if system == "Biggest bet" else np.full(len(now), first), step
        bet = np.minimum(np.minimum(bet, TABLE_LIMIT), now)
        chips[playing] += np.where(won, bet, -bet)
        level[playing] = after
    reached, lost = float((chips >= goal).mean()), float((chips <= 0).mean())
    return reached, lost, max(0., 1 - reached - lost)
