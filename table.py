"""Marks the picks on the game's own table: a ring around every number, a blue spot between two of them, a red spot on
the corners where one chip covers four numbers, and a frame around the sides, the dozen and the row.

It is a see-through window that every click goes through. It never touches the game.
"""
import sys

import cv2
import numpy as np

from language import t
from methods import DOZENS, ROWS, colour_of

# The corners of the 3 x 12 numbers in the betting view, as parts of the screen: above 3, above 36, under 34, under 1
CORNERS = [(.1777, .1535), (.8196, .1528), (.9040, .5707), (.0934, .5734)]
ZERO = (-.5, 1.5)                  # the 0, left of the numbers
KEY = "#010203"                    # this colour is see-through
# never white: white shapes near the top could be read as a winning number
PAINT, INK = "#00e5ff", "#00252b"
CORNER = "#ff2020"                 # one bet on four numbers
# The boxes under the numbers, in columns and rows of the table: left, top, right, bottom
BOXES = {side: (2 * i, 3.54, 2 * i + 2, 4.06) for i, side in enumerate(("1-18", "even", "black", "red", "odd", "19-36"))}
BOXES |= {dozen: (4 * i, 3, 4 * i + 4, 3.54) for i, dozen in enumerate(DOZENS)}
BOXES |= {row: (12, 2 - i, 13.08, 3 - i) for i, row in enumerate(ROWS)}      # the "2 to 1" boxes: ROW 36 is at the top
SEEN = .5                          # this share of the red points, and of the black ones, must have the right colour


def spot(n):
    """The middle of a number in columns and rows of the table. 3 is top left, 1 is bottom left."""
    return ZERO if n == 0 else ((n - 1) // 3 + .5, 2 - (n - 1) % 3 + .5)


def on_screen(points, w, h):
    """Table positions -> pixels of a picture of this size. The game shows the table at an angle."""
    grid = np.float32([(0, 0), (12, 0), (12, 3), (0, 3)])
    turn = cv2.getPerspectiveTransform(grid, np.float32(CORNERS) * np.float32((w, h)))
    return cv2.perspectiveTransform(np.float32(points).reshape(-1, 1, 2), turn).reshape(-1, 2)


CHECKED = [(n, (spot(n)[0], spot(n)[1] + dy)) for n in range(1, 37) for dy in (-.3, .3)]    # above and under the printed number


def in_view(frame):
    """Is this the betting view? Checks for red and black where the numbers are. Chips and windows may cover some."""
    h, w = frame.shape[:2]
    right = {"red": 0, "black": 0}
    for (n, _), (x, y) in zip(CHECKED, on_screen([p for _, p in CHECKED], w, h)):
        b, g, r = (int(v) for v in frame[min(h - 1, int(y)), min(w - 1, int(x))])
        colour = colour_of(n)
        right[colour] += (r > 110 and r > 1.7 * max(g, b)) if colour == "red" else max(b, g, r) < 85
    return min(right.values()) >= SEEN * len(CHECKED) / 2


def square(n):
    """The four numbers around a corner. n is the lowest of them: 25 = 25, 26, 28, 29."""
    return {n, n + 1, n + 3, n + 4}


def pairs(numbers):
    """The lines between two picks side by side: [(position, the two picks)...]. One bet there wins the same as half of it on
    each. Every pick is used at most once."""
    left, found = set(numbers) - {0}, []
    near = lambda n: [k for k in (n - 3, n + 3, n - 1 if n % 3 != 1 else 0, n + 1 if n % 3 else 0) if k in left]
    while free := [n for n in left if near(n)]:
        first = min(free, key=lambda n: (len(near(n)), n))          # the one with the fewest choices goes first
        two = sorted((first, min(near(first), key=lambda n: (len(near(n)), n))))
        found.append((tuple((a + b) / 2 for a, b in zip(*map(spot, two))), two))
        left -= set(two)
    return found


def corners(numbers):
    """The corners where one bet covers four numbers, two or more of them picks: [(position, the picks it covers)...].
    Every pick is covered at most once. The corners with the most picks go first, and of those the ones that add the
    most new numbers. The picks that are left need a chip of their own."""
    left, covered, found = set(numbers) - {0}, set(), []
    while True:
        best = max((n for n in range(1, 33) if n % 3), key=lambda n: (len(square(n) & left), len(square(n) - covered), -n))
        picks = square(best) & left
        if len(picks) < 2:
            return found
        found.append((((best - 1) // 3 + 1, 3 - best % 3), sorted(picks)))
        left -= picks
        covered |= square(best)


def ring(centre, across, down, w, h):
    """A circle on the table, seen at the same angle as the table."""
    turn = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    return on_screen(np.stack([centre[0] + across * np.cos(turn), centre[1] + down * np.sin(turn)], axis=1), w, h)


def frame(box, w, h):
    """The outline of a box under the numbers, a little inside its lines."""
    left, top, right, bottom = box
    return on_screen([(left + .1, top + .05), (right - .1, top + .05), (right - .1, bottom - .05), (left + .1, bottom - .05)], w, h)


def above(points, cover):
    """The frame of a box that a window partly covers, made shorter so all of it shows above the window.
    cover = the window: left, top, right, bottom."""
    left, top, right, bottom = cover
    high, low = points[:2, 1].max(), points[2:, 1].min()
    if points[:, 0].min() >= right or points[:, 0].max() <= left or low <= top or high >= bottom or top - high < 20:
        return points                      # not covered, or too little of it left to see
    points = points.copy()
    for up, down in ((1, 2), (0, 3)):      # move the lower corners up along the sides of the box
        part = (top - 6 - points[up, 1]) / (points[down, 1] - points[up, 1])
        points[down] = points[up] + part * (points[down] - points[up])
    return points


class Overlay:
    def __init__(self, app):
        self.app, self.drawn = app, None
        self.seen = None                   # (width, height) of the picture while the table is in view. Set by the reading thread
        self.window = top = app.tk.Toplevel(app.root, bg=KEY)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.geometry("1x1+0+0")
        self.fade()
        self.canvas = app.tk.Canvas(top, bg=KEY, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        if sys.platform == "win32":
            top.attributes("-transparentcolor", KEY)
            top.after(200, self.click_through)      # later: showing it now would also show the main window, before it has its place

    def fade(self):
        """How solid the lines are, from the settings."""
        self.window.attributes("-alpha", self.app.settings["table_opacity"] / 100)

    def click_through(self):
        """Clicks go to the game, and the window never takes the keyboard."""
        import ctypes
        user = ctypes.WinDLL("user32", use_last_error=True)
        user.GetParent.restype, user.GetParent.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        user.GetWindowLongPtrW.restype, user.GetWindowLongPtrW.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int]
        user.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        user.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        handle = user.GetParent(self.window.winfo_id()) or self.window.winfo_id()
        layered, through, no_focus, style = 0x80000, 0x20, 0x8000000, -20
        user.SetWindowLongPtrW(handle, style, user.GetWindowLongPtrW(handle, style) | layered | through | no_focus)

    def corner(self):
        """Where the monitor with the game starts."""
        try:
            import mss
            with getattr(mss, "MSS", mss.mss)() as grabber:
                screen = grabber.monitors[min(self.app.settings["screen"], len(grabber.monitors) - 1)]
                return screen["left"], screen["top"]
        except Exception:
            return 0, 0

    def cover(self):
        """The part of the screen under the app's main window."""
        w, h = self.app.size()
        x, y = self.app.corner(w, h)
        return x, y, x + w, y + h

    def look(self, frame):
        """Called by the reading thread for every picture."""
        wanted = frame is not None and (self.app.settings["table"] != "off" or self.app.settings["table_sides"])
        self.seen = frame.shape[1::-1] if wanted and in_view(frame) else None

    def update(self):
        """Draw, move or clear the marks, but only when something changed."""
        app, seen, mode = self.app, self.seen, self.app.settings["table"]
        numbers = app.learner.numbers
        if not seen or not numbers or app.log.pending():
            wanted = None
        else:
            sides, on_side, on_dozen, count, each, _, on_row = app.wallet.bets()
            advice = app.wallet.advice() if app.wallet.start else None      # "stop" or "goal": say so, and suggest no more amounts
            if advice == "stop" and not app.settings["loss_limit"]:
                advice = None              # out of chips, but the player wants no limit
            words = {"stop": f"{t('You lost {p}', p=str(app.settings['loss_limit']) + '%')} - {t('STOP for today')}",
                     "goal": f"{t('You won {p}', p=str(app.settings['win_goal']) + '%')} - {t('GOAL: time to leave')}"}.get(advice, "")
            each, count = (each, count) if app.wallet.top and count and not advice else (0, 0)
            boxes = []                     # name, chips (0 = no amount shown) and is it in the plan
            if app.settings["table_sides"]:
                pays = app.wallet.top and not advice
                boxes = [(side, on_side if pays and i < sides else 0, i < app.settings["sides"]) for i, side in enumerate(app.learner.sides)]
                boxes += [(DOZENS[app.learner.dozen], on_dozen if pays else 0, app.settings["dozen_share"] > 0),
                          (ROWS[app.learner.row], on_row if pays else 0, app.settings["row_share"] > 0)]
            wanted = seen, app.settings["screen"], tuple(numbers), mode, tuple(boxes), self.cover(), each, count, words, "#ff5252" if advice == "stop" else "#69f05a"
        if wanted == self.drawn:
            return
        self.canvas.delete("all")
        if wanted:
            self.draw(*wanted)
        self.drawn = wanted

    def draw(self, size, _, numbers, mode, boxes, cover, each, count, words, paint):
        w, h = size
        x, y = self.corner()
        self.window.geometry(f"{w}x{round(h * .82)}+{x}+{y}")
        thick = max(2, round(h / 270))
        if words:                          # left, above the 3 to 9: away from the place where the winning number shows
            text = self.canvas.create_text(w * .18, h * .115, text=words, anchor="w", fill=paint, font=("Segoe UI", -round(h / 45), "bold"))
            x1, y1, x2, y2 = self.canvas.bbox(text)
            self.canvas.tag_lower(self.canvas.create_rectangle(x1 - 10, y1 - 4, x2 + 10, y2 + 4, fill="#111111", outline=paint, width=2), text)
        for name, money, planned in boxes:
            points = above(frame(BOXES[name], w, h), (cover[0] - x, cover[1] - y, cover[2] - x, cover[3] - y))
            self.loop(points, thick + 1 if planned else thick)
            if money:
                self.tag(points[1][0] - h / 40, points[1][1] + h / 180, money, PAINT, h)
        if mode == "off":
            return
        for i, n in enumerate(numbers):
            points = ring(spot(n), *((.3, .3) if n == 0 else (.45, .47)), w, h)
            self.loop(points, thick)
            if i < count:                  # with few chips only the first picks get one
                self.tag(points[:, 0].mean(), points[:, 1].max() - h / 50, each, PAINT, h)
        spots = [(CORNER, *found) for found in corners(numbers)] if mode in ("corners of 4", "2 and 4") else []
        spots += [(PAINT, *found) for found in pairs(numbers)] if mode in ("between 2", "2 and 4") else []
        for paint, centre, group in spots:
            points = ring(centre, .24, .19, w, h)
            self.loop(points, thick + 1, paint)
            if each and count == len(numbers):      # what a chip on every pick would cost: 1k on each of two = 2k on the spot
                self.tag(points[:, 0].mean(), points[:, 1].max() - 2, each * len(group), paint, h)

    def tag(self, x, y, money, paint, h):
        """An amount in a small box. x = its middle, y = its top."""
        high, wide = round(h / 60), round(h / 36)
        x, y = float(x), float(y)
        self.canvas.create_rectangle(x - wide / 2, y, x + wide / 2, y + high, fill=paint, outline=INK)
        self.canvas.create_text(x, y + high / 2, text=f"{money}k", fill=INK, font=("Segoe UI", -round(h / 77), "bold"))

    def loop(self, points, thick, paint=PAINT):
        """A bright line with a dark edge, so it shows on red, black and green."""
        flat = [float(v) for v in points.ravel()]
        self.canvas.create_polygon(flat, fill="", outline=INK, width=thick + 3)
        self.canvas.create_polygon(flat, fill="", outline=paint, width=thick)
