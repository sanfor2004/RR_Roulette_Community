"""The window behind the gear button: every option, your spins, statistics and a short guide to the game."""
from collections import Counter

import cv2
import numpy as np

from language import amount, now, right_to_left, t
from methods import Learner, bias, colour_of, past_picks, replay, shares
from money import SYSTEMS, TABLE_LIMIT, bet_results, goal_check, limits, plan_check, simulate, stakes, total
from patterns import ENOUGH, check, level
from settings import OPTIONS, PLANS

WIDTH, HEIGHT = 620, 712
INSIDE = WIDTH - 26     # the width of a page
BG, BUTTON, BLUE = "#111111", "#333333", "#1565c0"
SHOWN_SPINS = 60       # in the My spins tab, newest first
ON_PAGE = 10           # the simulator shows this many spins at a time
MOST_SPINS = 500       # and plays at most this many
HISTORY = 1000         # the methods learn from at most this many spins
MOST_MONEY = 1_000_000 # in thousands
REPLAY_SPINS = 500     # the statistics replay at most this many, so the window opens fast

BETS = (("RED / BLACK", 18, "1 : 1", "48.6%"), ("ODD / EVEN", 18, "1 : 1", "48.6%"), ("1-18 / 19-36", 18, "1 : 1", "48.6%"),
        ("1st 12 / 2nd 12 / 3rd 12", 12, "2 : 1", "32.4%"), ("ROW 34 / ROW 35 / ROW 36", 12, "2 : 1", "32.4%"), ("0 ... 36", 1, "35 : 1", "2.7%"))
RULES = (
    ("Every bet costs the same", "The 0 gives the house 2.7% of everything you bet"),
    ("Fewer chips on the table = slower loss", "Your cost is 2.7% of the total bet. Three bets cost three times as much"),
    ("Never raise a bet to win back a loss", "Doubling after losses wins often, then loses everything in one bad run"),
    ("Nothing is ever due", "After 5 blacks in a row, red is still 48.6%. The wheel has no memory"),
    ("Red and black together is a waste", "They cancel out, and the 0 still takes both"),
    ("Choose your limits before you play", "Stop at the loss limit, leave at the goal. Good players do this"),
    ("For one quick win, bet once", "One bigger bet reaches a goal more often than many small ones"),
    ("Methods are for fun", "They choose where to bet, but can't change the odds"),
)


GAME = (
    "The wheel has 37 numbers: 0 to 36. Every number has the same chance",
    "Put chips on the table before the time runs out, about 20 seconds",
    "A win gives your chips back plus the prize. A loss takes your chips",
    "0 is green. When it comes, every side and dozen loses. Only a bet on 0 wins",
    "Between numbers: 2 pay 17 to 1, 3 pay 11 to 1, 4 pay 8 to 1, 6 pay 5 to 1",
    "One number pays 35 to 1, but there are 36 others. That gap is the house's 2.7%",
    "Each spot takes 1k to 200k. Change your chips back to money at the table",
)


class SettingsWindow:
    TABS = ("Betting", "Methods", "Window", "Reading", "My spins", "Statistics", "Patterns", "Simulator", "Win calculator", "Goal", "Pro guide")
    ROW = 6              # tabs in one row

    def __init__(self, app):
        self.app, self.tk, self.settings = app, app.tk, app.settings
        self.tab, self.selected, self.note, self.picker = "Betting", None, "", None
        self.money, self.method = app.wallet.top or 100, app.learner.used()      # what the simulator starts with
        self.sheet, self.listed, self.past, self.past_key, self.results = 0, None, [], None, {}
        self.checked, self.checked_key = [], None
        have = app.wallet.top or 1000
        self.goal, self.chances, self.chances_key = (have, max(4700, have * 2), 10), [], None      # the Goal tab: chips, goal, first bet
        self.stake, self.number = 10, 0          # what the win calculator shows first
        self.window = self.tk.Toplevel(app.root, bg="#777777")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.place()
        inside = self.tk.Frame(self.window, bg=BG)
        inside.place(x=1, y=1, width=WIDTH - 2, height=HEIGHT - 2)
        bar = self.tk.Frame(inside, bg="#222222", height=24)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        self.title = self.text(bar, "", 13, bg="#222222")
        self.title.pack(side="left", padx=8)
        app.button(bar, "\u2715", self.close, "#c62828")
        self.tabs = self.tk.Frame(inside, bg=BG)
        self.tabs.pack(fill="x", padx=8, pady=(8, 4))
        self.page = self.tk.Frame(inside, bg=BG)
        self.page.pack(fill="both", expand=True, padx=12)
        self.draw()

    # ---------- small helpers ----------
    def text(self, parent, words, size=13, fg="#eeeeee", bg=BG, **more):
        return self.app.label(parent, words, size, fg=fg, bg=bg, justify="right" if right_to_left() else "left", pady=0, bd=0, **more)

    def push(self, parent, words, action, colour=BUTTON, **more):
        b = self.text(parent, words, 13, bg=colour, cursor="hand2", **more)
        b.config(padx=8, pady=3)
        b.bind("<Button-1>", lambda e: action())
        return b

    def side(self):
        """Where a line starts: on the right in Arabic."""
        return "right" if right_to_left() else "left"

    def line(self, words, size=13, fg="#eeeeee", parent=None, **more):
        """A text on a line of its own."""
        self.text(parent or self.page, words, size, fg=fg).pack(anchor="e" if right_to_left() else "w", **more)

    def place(self):
        """Above the main window, or under it when that is at the top."""
        x, y = self.app.corner(WIDTH, 246)
        y = y + 250 if self.settings["place"].startswith("top") else y - HEIGHT - 4
        self.window.geometry(f"{WIDTH}x{HEIGHT}+{x}+{max(0, y)}")

    def lift(self):
        self.window.attributes("-topmost", True)
        self.window.lift()
        if self.picker:
            self.picker.lift()

    def close(self):
        if self.picker:
            self.picker.destroy()
        self.window.destroy()
        self.app.options = None

    def open(self, tab):
        self.tab, self.note, self.selected = tab, "", None
        self.draw()

    def draw(self):
        for part in (self.tabs, self.page):
            for w in part.winfo_children():
                w.destroy()
        self.listed = None
        self.title.config(text=f"\u2699  {t('Settings')}")
        for name in self.TABS:
            if self.TABS.index(name) % self.ROW == 0:
                line = self.tk.Frame(self.tabs, bg=BG)
                line.pack(fill="x", pady=(0, 4))
            self.push(line, t(name), lambda name=name: self.open(name), BLUE if name == self.tab else BUTTON).pack(side=self.side(), padx=2)
        {"Betting": self.betting, "Methods": self.methods_tab, "Window": self.window_tab, "Reading": self.reading, "My spins": self.spins,
         "Statistics": self.statistics, "Patterns": self.patterns, "Simulator": self.simulator, "Win calculator": self.calculator, "Goal": self.goal_tab, "Pro guide": self.pro_guide}[self.tab]()

    # ---------- options ----------
    def changed(self):
        self.note = "" if self.settings.save() else t("Can't save, the settings file is in use")
        self.app.apply_settings()
        self.place()
        self.draw()

    def step(self, key, by):
        self.settings.step(key, by)
        self.changed()

    def rows(self, tab):
        """One line per option: its name, what it does, and the value between two arrows."""
        for key, (where, name, why, choices, recommended) in OPTIONS.items():
            if where != tab:
                continue
            row = self.tk.Frame(self.page, bg=BG, height=40)
            row.pack(fill="x")
            row.pack_propagate(False)
            rtl = right_to_left()               # in Arabic: the words on the right, the value on the left
            shift = -410 if rtl else 0
            name = t(name) + (" / Language" if key == "language" and now["code"] != "en" and not rtl else "")
            for y, size, words, fg in ((1, 13, name, "#eeeeee"), (18, 11, t(why), "#999999")):
                self.text(row, words, size, fg=fg).place(x=INSIDE if rtl else 0, y=y, anchor="ne" if rtl else "nw")
            at = list(choices).index(self.settings[key])
            for x, arrow, by, more in ((410, "\u25c0", -1, at > 0), (565, "\u25b6", 1, at < len(choices) - 1)):
                b = self.text(row, arrow, 13, bg=BUTTON, fg="#eeeeee" if more else "#666666", cursor="hand2")
                b.place(x=x + shift, y=2, width=28, height=35)
                b.bind("<Button-1>", lambda e, key=key, by=by: self.step(key, by))
            good = self.settings[key] == recommended
            self.text(row, t(self.settings.shown(key)), 13, bg="#222222").place(x=440 + shift, y=2, width=123, height=20)
            hint = "" if key == "language" else t("recommended") if good else t("recommended: {value}", value=t(choices[recommended]))
            self.text(row, hint, 9, fg="#81c784" if good else "#999999", bg="#222222").place(x=440 + shift, y=22, width=123, height=15)

    def recommend(self):
        self.settings.recommend()
        self.changed()

    def bottom(self, *buttons):
        line = self.tk.Frame(self.page, bg=BG)
        line.pack(side="bottom", fill="x", pady=(4, 10))
        for words, action in buttons:
            self.push(line, words, action).pack(side=self.side(), padx=3)
        self.text(line, self.note, 12, fg="#ffb74d").pack(side=self.side(), padx=4)

    def use_plan(self, plan):
        self.settings.update(plan)
        self.changed()

    def betting(self):
        line = self.tk.Frame(self.page, bg=BG)
        line.pack(fill="x", pady=(0, 6))
        self.text(line, t("Plans"), 13, fg="#ffb74d").pack(side=self.side(), padx=4)
        for name, plan in PLANS.items():
            on = name == self.settings.plan()
            self.push(line, t(name), lambda plan=plan: self.use_plan(plan), BLUE if on else BUTTON).pack(side=self.side(), padx=2)
        self.rows("Betting")
        self.bottom((t("Use everything recommended"), self.recommend))
        have = self.app.wallet.top or 100
        result = plan_check(have, self.settings)
        if not result:
            words = t("No bets chosen, so nothing is lost and nothing is won")
        else:
            won, lost, spins, cost = result
            low, high = limits(have, self.settings)
            words = "\n".join((
                t("We tested it 4000 times: start with {have}, bet {bet} per spin", have=amount(have),
                  bet=amount(total(stakes(have, self.settings)))),
                *([t("{won} reached {high} and {lost} fell to {low}", won=f"{won:.0%}", high=amount(high), lost=f"{lost:.0%}", low=amount(low))]
                  if self.settings["win_goal"] else []),
                t("Usual number of spins: {n}", n=2000 if spins >= 2000 else spins),
                t("Average cost per spin, in chips: {n}", n=f"{cost * 1000:.0f}")))
        box = self.tk.LabelFrame(self.page, text=f" {t('What to expect from this plan')} ", fg="#ffb74d", bg=BG, bd=2, relief="groove",
                                 font=("Segoe UI", -13, "bold"))
        box.pack(fill="x", pady=(6, 0))
        self.line(words, 12, parent=box, padx=8, pady=3)

    def window_tab(self):
        self.rows("Window")
        self.bottom((t("Use everything recommended"), self.recommend))

    # ---------- methods ----------
    def on(self):
        """The methods that are turned on."""
        return [m for m in range(len(Learner.METHODS)) if m not in self.app.learner.off]

    def methods_tab(self):
        """A switch for every method."""
        self.line(t("Click a method to turn it on or off"), pady=(0, 2))
        self.line(t("Only methods that are on show in the list. Auto uses the one with the most points"), 11, "#999999")
        self.line(t("In the list: % = how many of the 6 guesses were right on the last spin"), 11, "#999999")
        self.line(t("+ = points of its winning streak, one for every right guess. 4 or more wrong = 0"), 11, "#999999", pady=(0, 6))
        on, rtl = self.on(), right_to_left()
        for m, name in enumerate(Learner.METHODS):
            row = self.tk.Frame(self.page, bg=BG, height=38, cursor="hand2")
            row.pack(fill="x")
            row.pack_propagate(False)
            for y, size, words, fg in ((0, 13, t(name), "#eeeeee" if m in on else "#777777"), (19, 11, t(Learner.ABOUT[m]), "#999999" if m in on else "#666666")):
                self.text(row, words, size, fg=fg).place(x=INSIDE if rtl else 0, y=y, anchor="ne" if rtl else "nw")
            self.text(row, t("on") if m in on else t("off"), 13, fg="#eeeeee" if m in on else "#999999", bg=BLUE if m in on else BUTTON).place(
                x=0 if rtl else INSIDE - 90, y=5, width=90, height=26)
            for part in (row, *row.winfo_children()):
                part.bind("<Button-1>", lambda e, m=m: self.switch(m))
        self.bottom((t("Turn all on"), self.all_on))
        self.line(t("A method that is off still keeps its score, so you can turn it on again later"), 11, "#999999", side="bottom")

    def switch(self, method):
        on = self.on()
        if on == [method]:
            self.note = t("One method must stay on")
            self.draw()
            return
        self.settings["methods_off"] = [name for m, name in enumerate(Learner.METHODS) if (m in on) == (m == method)]
        self.changed()

    def all_on(self):
        self.settings["methods_off"] = []
        self.changed()

    # ---------- reading ----------
    def reading(self):
        self.rows("Reading")
        picture = self.app.picture_now
        if picture is None:
            state, colour = t("No picture of the screen yet"), "#ff8a80"
        else:
            h, w = picture.shape[:2]
            state, colour = t("Screen size: {w} x {h}", w=w, h=h), "#81c784"
            if abs(w / h - 16 / 9) > .01:
                state += "\n" + t("This isn't a 16:9 screen: set the place of the number. Chips can't be read")
                colour = "#ffb74d"
        self.line(state, 13, colour, pady=(14, 8))
        own = self.settings["box"] is not None
        self.line(t("Place of the winning number: set by you") if own else t("Place of the winning number: normal, recommended"))
        for words in ("Only change it if spins aren't found", "Press the button about 5 seconds before the wheel shows the number",
                      "Then drag a box on the picture, around the dark diamond above the wheel"):
            self.line(t(words), 12, "#999999", pady=(2, 0))
        self.bottom((t("Set the place"), lambda: self.countdown(5)), *(((t("Use the normal place"), self.normal_place),) if own else ()))

    def normal_place(self):
        self.settings["box"] = None
        self.changed()

    def countdown(self, seconds):
        if self.app.options is not self or self.tab != "Reading" or self.picker:
            return
        if seconds:
            self.note = t("Seconds to the picture: {n}", n=seconds)
            self.draw()
            self.window.after(1000, lambda: self.countdown(seconds - 1))
        elif self.app.picture_now is None:
            self.note = t("I can't see the screen, try again")
            self.draw()
        else:
            self.pick(self.app.picture_now)

    def pick(self, picture):
        """Shows the picture. Dragging a box on it sets where the winning number is read."""
        h, w = picture.shape[:2]
        k = min(1, 1280 / w, 720 / h)
        view = cv2.resize(picture, None, fx=k, fy=k)
        vh, vw = view.shape[:2]
        self.picker = top = self.tk.Toplevel(self.window, bg="#ffb74d")
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.geometry(f"{vw + 4}x{vh + 30}+{(top.winfo_screenwidth() - vw) // 2}+{max(0, (top.winfo_screenheight() - vh) // 2)}")
        self.text(top, t("Drag a box around the diamond with the number, from corner to corner"), 14, fg="#111111", bg="#ffb74d").place(x=8, y=4)
        self.push(top, t("Cancel"), lambda: self.picked(None)).place(x=vw, y=1, height=24, anchor="ne")
        canvas = self.tk.Canvas(top, width=vw, height=vh, highlightthickness=0, cursor="crosshair")
        canvas.place(x=2, y=28)
        self.photo = self.tk.PhotoImage(data=cv2.imencode(".png", view)[1].tobytes())
        canvas.create_image(0, 0, image=self.photo, anchor="nw")
        shape = canvas.create_rectangle(0, 0, 0, 0, outline="#c5fb32", width=2)
        start = []

        def corners(e):
            x, y = min(vw, max(0, e.x)), min(vh, max(0, e.y))
            return min(start[0], x), min(start[1], y), max(start[0], x), max(start[1], y)

        def end(e):
            if start:
                x1, y1, x2, y2 = corners(e)
                if x2 - x1 > 10 and y2 - y1 > 10:           # a click isn't a box
                    self.picked([x1 / vw, y1 / vh, (x2 - x1) / vw, (y2 - y1) / vh])

        canvas.bind("<Button-1>", lambda e: start.__setitem__(slice(None), (e.x, e.y)))
        canvas.bind("<B1-Motion>", lambda e: start and canvas.coords(shape, *corners(e)))
        canvas.bind("<ButtonRelease-1>", end)

    def picked(self, box):
        self.picker.destroy()
        self.picker = None
        if box:
            self.settings["box"] = box
        self.changed()
        self.note = self.note or (t("Saved") if box else "")
        self.draw()

    # ---------- spins ----------
    def spins(self):
        rows = self.app.log.all_rows()
        self.line(t("Saved spins: {n}. Click one to correct or delete it", n=len(rows)), pady=(0, 8))
        grid = self.tk.Frame(self.page, bg=BG)
        grid.pack(anchor="w")
        for i, r in enumerate(reversed(rows[-SHOWN_SPINS:])):
            edge = self.tk.Frame(grid, bg="#ffb74d" if r["id"] == self.selected else BG)
            edge.grid(row=i // 15, column=i % 15)
            cell = self.app.chip(edge, r["number"], colour_of(r["number"]), 34)
            cell.pack(padx=2, pady=2)
            for part in (cell, *cell.winfo_children()):
                part.config(cursor="hand2")
                part.bind("<Button-1>", lambda e, id_=r["id"]: self.select(id_))
        row = next((r for r in rows if r["id"] == self.selected), None)
        if row:
            line = self.tk.Frame(self.page, bg=BG)
            line.pack(anchor="w", pady=12)
            self.text(line, f"{row['when']}:  {row['number']}  \u2192", 13).pack(side="left")
            self.entry = self.tk.Entry(line, width=4, justify="center", font=("Consolas", -16))
            self.entry.pack(side="left", padx=8)
            self.entry.bind("<Return>", lambda e: self.correct())
            self.entry.focus_set()
            self.push(line, t("Save"), self.correct, BLUE).pack(side="left", padx=(0, 6))
            self.push(line, t("Delete this spin"), self.delete).pack(side="left")
        older = len(self.app.log.older())
        self.line(t("Correcting a spin from an earlier day doesn't change the method percentages"), 11, "#999999", side="bottom", pady=(0, 8))
        self.line(t("To delete all spins, use the Reset button in the main window"), 11, "#999999", side="bottom")
        self.bottom((t("Save as a table"), self.export),
                    *(((t("Add older spins from the backup: {n}", n=older), self.add_older),) if older else ()))

    def select(self, id_):
        self.selected, self.note = id_, ""
        self.draw()

    def correct(self):
        value = self.entry.get().strip()
        if not (value.isdecimal() and int(value) <= 36):
            self.note = t("Type a number from 0 to 36")
        else:
            self.app.change_spin(self.selected, int(value))
            self.selected, self.note = None, t("Corrected")
        self.draw()

    def delete(self):
        self.app.change_spin(self.selected, None)
        self.selected, self.note = None, t("Deleted")
        self.draw()

    def export(self):
        try:
            path, count = self.app.log.export()
            self.note = f"spins\\{path.name}: {count}"
        except OSError:
            self.note = t("Can't save, the table is open in another program")
        self.draw()

    def add_older(self):
        self.note = t("Spins added: {n}", n=self.app.log.add_older())
        self.app.draw()
        self.draw()

    # ---------- statistics ----------
    def statistics(self):
        rows = self.app.log.all_rows()
        numbers = [r["number"] for r in rows]
        normal = dict(red=18, black=18, green=1, odd=18, even=18) | {"1-18": 18, "19-36": 18}
        left = self.tk.Frame(self.page, bg=BG)
        left.place(x=0, y=0)
        self.app.table(left, [(t("Spins"), len(numbers), "", t("normal"))] + [
            (side, times, f"{share:.1%}", f"{normal[side] / 37:.1%}") for side, times, share in shares(numbers)], 12, 12)
        if numbers:
            top = ",  ".join(f"{n} x{k}" for n, k in Counter(numbers).most_common(3))
            self.text(self.page, top, 12).place(x=0, y=150)
            self.text(self.page, bias(numbers), 13, fg="#81c784").place(x=0, y=176)
        bet_on, won = replay(rows[-REPLAY_SPINS:], self.settings["numbers_count"], self.settings["methods_off"])
        if not bet_on:
            self.text(self.page, t("The results of every method\nshow here after a few spins"), 13, fg="#999999").place(x=270, y=0)
            return
        self.text(self.page, t("Results with 1k on every pick, spins: {n}", n=bet_on), 12, fg="#ffb74d").place(x=270, y=0)
        right = self.tk.Frame(self.page, bg=BG)
        right.place(x=270, y=20)
        self.app.table(right, [("", t("Sides + dozen"), t("Numbers"))] + [
            (t(Learner.METHODS[m]), f"{won[m, 0]:+}k", f"{won[m, 1]:+}k") for m in np.argsort(-won[:, 0], kind="stable") if m in self.on()] + [
            (t("normal for luck"), f"{-4 * bet_on / 37:+.0f}k", f"{-self.settings["numbers_count"] * bet_on / 37:+.0f}k")], 12, 14)
        self.line(t("The order changes by luck. The best method so far isn't more likely to win next"), 11, "#999999",
                  side="bottom", pady=(0, 8))

    # ---------- patterns ----------
    def patterns(self):
        """Does anything in all saved spins happen more often than on a fair wheel?"""
        rows = self.app.log.all_rows()
        key = [(r["id"], r["number"]) for r in rows]
        if key != self.checked_key:              # only checked again after a new or corrected spin
            self.checked_key, self.checked = key, check(rows)
        self.line(t("Spins checked: {n}", n=len(rows)), 13)
        if not self.checked:
            self.line(t("Not enough spins yet. The check needs {n}", n=ENOUGH), 13, "#ffb74d", pady=8)
            self.bottom((t("Check now"), self.app.open_patterns))
            return
        levels = [level(rare) for *_, rare in self.checked]
        strong = "strong" in levels
        words = "Strong sign of a pattern. Test it with small bets first" if strong else \
            "No pattern found. A few unusual results are normal" if "unusual" in levels else "No pattern found. Everything looks random"
        self.line(t(words), 15, "#ffb74d" if strong else "#81c784", pady=(4, 12))
        table = self.tk.Frame(self.page, bg=BG)
        table.pack(fill="x")
        table.columnconfigure(1, weight=1)
        for x, name in enumerate((t("What is checked"), "", t("Seen"), t("Fair wheel"), t("Result"))):
            self.text(table, name, 12, fg="#999999").grid(row=0, column=x, sticky="w" if x < 2 else "e", padx=(14 if x else 0, 0), pady=(0, 4))
        paint = {"normal": "#81c784", "unusual": "#ffb74d", "strong": "#ff8a80"}
        for y, ((name, about, seen, fair, _), how) in enumerate(zip(self.checked, levels), 1):
            for x, (part, fg) in enumerate(((t(name), "#eeeeee"), (about, "#bbbbbb"), (seen, "#eeeeee"), (fair, "#999999"), (t(how), paint[how]))):
                self.text(table, part, 13, fg=fg).grid(row=y, column=x, sticky="w" if x < 2 else "e", padx=(14 if x else 0, 0), pady=4)
        for words in ("Compared with 4000 random wheels with the same number of spins",
                      "Unusual happens by luck in 1 of 20 checks. Strong happens in 1 of 2000"):
            self.line(t(words), 11, "#999999", pady=(12 if words.startswith("Comp") else 0, 0))
        self.bottom((t("Check now"), self.app.open_patterns))

    # ---------- simulator ----------
    def simulator(self):
        """What the last spins would have done to your money, with one method and the bet sizes of your plan."""
        rows, side = self.app.log.all_rows()[-HISTORY:], self.side()
        if self.method not in self.on():         # it was turned off
            self.method = self.app.learner.used()
        key = self.settings["numbers_count"], tuple(self.settings["methods_off"]), [(r["id"], r["number"]) for r in rows]
        if key != self.past_key:                 # only work it out again after a new or corrected spin
            self.past_key, self.past = key, past_picks(rows, *key[:2])
        spins = self.past[-self.app.simulated:]
        line = self.tk.Frame(self.page, bg=BG)
        line.pack(fill="x")
        self.money_box = self.box(line, t("Start money"), self.money, 7, "k")
        self.count_box = self.box(line, t("Spins"), self.app.simulated, 4)
        self.push(line, t("Calculate"), self.calculate, BLUE).pack(side=side, padx=4)
        chosen = t(Learner.METHODS[self.method])
        self.chooser = self.push(line, f"{chosen}   \u25bc", self.toggle_list)
        self.chooser.pack(side="left" if right_to_left() else "right")
        if not spins:
            self.line(self.note or t("Play a few spins first"), 13, "#999999", pady=8)
            self.results = {}
            return
        note = self.note or (t("Spins with a pick so far: {n}", n=len(spins)) if len(spins) < self.app.simulated else "")
        self.line(note or t("Bet sizes come from your plan in the Betting tab"), 11, "#ffb74d" if note else "#999999", pady=(6, 6))
        self.results = {m: simulate(spins, m, self.money, self.settings) for m in self.on()}
        lines = self.results[self.method]
        pages = (len(lines) + ON_PAGE - 1) // ON_PAGE
        self.sheet = min(self.sheet, pages - 1)  # 0 = the page with the newest spins
        last = len(lines) - self.sheet * ON_PAGE
        first = max(0, last - ON_PAGE)
        table = self.tk.Frame(self.page, bg=BG)
        table.pack(fill="x")
        table.columnconfigure(1, weight=1)
        for x, words in enumerate((t("Spin"), t("Bets"), t("Bet"), t("Result"), t("Money"))):
            self.text(table, words, 12, fg="#999999").grid(row=0, column=x, sticky="w" if x < 2 else "e", padx=(0 if not x else 14, 0))
        for y, (n, bets, bet, change, money) in enumerate(lines[first:last], 1):
            self.app.chip(table, n, colour_of(n), 32, 22, 13).grid(row=y, column=0, sticky="w", pady=2)
            names = self.tk.Frame(table, bg=BG)
            names.grid(row=y, column=1, sticky="w", padx=(14, 0))
            for name, right in bets:             # green = it was right
                self.text(names, name, 11, fg="#81c784" if right else "#ff8a80").pack(side="left", padx=(0, 9))
            for x, words, fg in ((2, f"{bet}k", "#bbbbbb"), (3, self.change(change), self.tint(change)), (4, f"{money}k", "#eeeeee")):
                self.text(table, words, 13, fg=fg).grid(row=y, column=x, sticky="e", padx=(14, 0))
        if pages > 1:
            turn = self.tk.Frame(self.page, bg=BG)
            turn.pack(pady=(6, 0))
            for words, by in (("\u25c0", 1), (f"{first + 1} - {last}  / {len(lines)}", 0), ("\u25b6", -1)):
                more = 0 <= self.sheet + by < pages
                b = self.text(turn, words, 12, fg="#eeeeee" if more else "#666666", bg=BUTTON if by else BG, width=3 if by else 16)
                b.pack(side="left", ipady=2)
                if by and more:
                    b.config(cursor="hand2")
                    b.bind("<Button-1>", lambda e, by=by: self.turn(by))
        end = lines[-1][4]
        gain = end - self.money
        self.text(self.page, f"{self.money}k  \u2192  {end}k   ({self.change(gain)})", 18, fg=self.tint(gain)).pack(pady=(8, 2))
        methods = [result[-1][4] for result in self.results.values()]
        under = self.tk.Frame(self.page, bg=BG)
        under.pack()
        for words in (t("Average of all methods: {n}", n=len(methods)), f"{sum(methods) / len(methods) - self.money:+.1f}k"):
            self.text(under, words, 12, fg="#999999").pack(side=side, padx=3)

    def box(self, line, words, value, width, unit="", action=None):
        """A name and a box to type a number in."""
        self.text(line, words, 13).pack(side=self.side(), padx=4)
        field = self.tk.Frame(line, bg=BG)       # the number and its k stay in this order in Arabic too
        field.pack(side=self.side(), padx=(0, 4))
        entry = self.tk.Entry(field, width=width, justify="center", font=("Consolas", -16))
        entry.insert(0, value)
        entry.pack(side="left")
        entry.bind("<Return>", lambda e: (action or self.calculate)())
        self.text(field, unit, 13).pack(side="left", padx=(2, 0))
        return entry

    def toggle_list(self):
        """Every method to choose from, with what it would have won or lost."""
        if self.listed:
            self.listed.destroy()
            self.listed = None
            return
        choices = self.on()
        half = (len(choices) + 1) // 2
        self.listed = frame = self.tk.Frame(self.page, bg="#777777")
        frame.place(x=0 if right_to_left() else INSIDE - 400, y=30, width=400, height=half * 22 + 2)
        self.tk.Frame(frame, bg=BG).place(x=1, y=1, width=398, height=half * 22)
        for i, m in enumerate(choices):
            colour = BLUE if m == self.method else BG
            row = self.tk.Frame(frame, bg=colour, cursor="hand2")
            row.place(x=1 + i // half * 199, y=1 + i % half * 22, width=199, height=22)
            parts = [row, self.text(row, t(Learner.METHODS[m]), 13, bg=colour)]
            parts[1].pack(side="left", padx=(8, 0))
            if m in self.results:
                gain = self.results[m][-1][4] - self.money
                parts.append(self.text(row, self.change(gain), 13, fg=self.tint(gain), bg=colour))
                parts[2].pack(side="right", padx=(0, 8))
            for part in parts:
                part.bind("<Button-1>", lambda e, m=m: self.choose(m))
        frame.lift()

    def choose(self, method):
        self.read_boxes()
        self.method = method
        self.draw()

    def turn(self, by):
        self.sheet += by
        self.draw()

    def calculate(self):
        self.read_boxes()
        self.draw()

    @staticmethod
    def change(k):
        return f"{k:+}k" if k else "0k"

    @staticmethod
    def tint(k):
        return "#eeeeee" if not k else "#81c784" if k > 0 else "#ff8a80"

    def read_boxes(self):
        """Take over what was typed, if it can be used."""
        self.note, self.sheet = "", 0
        money = self.money_box.get().strip().lower().removesuffix("k").strip()
        count = self.count_box.get().strip()
        if money.isdecimal() and 1 <= int(money) <= MOST_MONEY:
            self.money = int(money)
        else:
            self.note = t("Type how many thousands you start with")
        if count.isdecimal() and 1 <= int(count) <= MOST_SPINS:
            self.app.simulated = int(count)
        else:
            self.note = t("Type how many spins to play, from 1 to {n}", n=MOST_SPINS)

    # ---------- win calculator ----------
    def calculator(self):
        """What a bet wins on every spot, what one number does to it, and the rules of the game."""
        line = self.tk.Frame(self.page, bg=BG)
        line.pack(fill="x")
        self.stake_box = self.box(line, t("Your bet"), self.stake, 5, "k", self.count_wins)
        self.number_box = self.box(line, t("Number that comes"), self.number, 4, "", self.count_wins)
        self.push(line, t("Calculate"), self.count_wins, BLUE).pack(side=self.side(), padx=4)
        self.line(self.note or t("Type 0 to see what the zero does"), 11, "#ffb74d" if self.note else "#999999", pady=(4, 4))
        table = self.tk.Frame(self.page, bg=BG)
        table.pack(fill="x")
        table.columnconfigure(0, weight=1)
        for x, words in enumerate((t("Bet"), t("Chance"), t("If you win"), t("You get back"), t("With number {n}", n=self.number))):
            self.text(table, words, 12, fg="#999999").grid(row=0, column=x, sticky="e" if x else "w", padx=(16 if x else 0, 0))
        for y, (spot, covers, prize, result) in enumerate(bet_results(self.stake, self.number), 1):
            for x, (words, fg) in enumerate(((spot, "#eeeeee"), (f"{covers / 37:.1%}", "#bbbbbb"), (f"+{prize}k", "#81c784"),
                                             (f"{prize + self.stake}k", "#eeeeee"), (self.change(result), self.tint(result)))):
                self.text(table, words, 12, fg=fg).grid(row=y, column=x, sticky="e" if x else "w", padx=(16 if x else 0, 0))
        self.line(t("Rules of the game"), 13, "#ffb74d", pady=(8, 2))
        for words in GAME:
            self.line(t(words), 12)

    def count_wins(self):
        stake = self.stake_box.get().strip().lower().removesuffix("k").strip()
        number = self.number_box.get().strip()
        self.note = ""
        if stake.isdecimal() and 1 <= int(stake) <= TABLE_LIMIT:
            self.stake = int(stake)
        else:
            self.note = t("Type a bet from 1 to {n}", n=TABLE_LIMIT)
        if number.isdecimal() and int(number) <= 36:
            self.number = int(number)
        else:
            self.note = t("Type a number from 0 to 36")
        self.draw()

    # ---------- goal ----------
    def goal_tab(self):
        """How often each way to size the bets gets you from your chips to your goal."""
        have, goal, first = self.goal
        line = self.tk.Frame(self.page, bg=BG)
        line.pack(fill="x")
        self.goal_boxes = [self.box(line, words, value, width, "k", self.try_goal)
                           for words, value, width in ((t("You have"), have, 7), (t("Your goal"), goal, 7), (t("First bet"), first, 4))]
        self.push(line, t("Calculate"), self.try_goal, BLUE).pack(side=self.side(), padx=4)
        self.line(self.note or t("Each one is played 4000 times, up to 1000 spins. You can type 4.7m too"), 11, "#ffb74d" if self.note else "#999999", pady=(6, 8))
        if self.chances_key != self.goal:        # only play again after a change
            self.chances = sorted(((name, goal_check(have, goal, first, name)) for name in SYSTEMS), key=lambda c: -c[1][0])
            self.chances_key = self.goal
        table = self.tk.Frame(self.page, bg=BG)
        table.pack(fill="x")
        rtl = right_to_left()                    # in Arabic: the names on the right, the numbers on the left
        names, start = 3 if rtl else 0, "e" if rtl else "w"
        table.columnconfigure(names, weight=1)
        spots = [2, 1, 0] if rtl else [1, 2, 3]
        for x, words in zip(spots, (t("Reaches the goal"), t("Loses everything"), t("Still playing"))):
            self.text(table, words, 12, fg="#999999").grid(row=0, column=x, padx=8)
        share = lambda p: "0%" if not p else "<1%" if p < .01 else f"{p:.0%}" if p < .995 or p == 1 else ">99%"
        for y, (name, chances) in enumerate(self.chances):
            self.text(table, t(name), 14, fg="#ffb74d").grid(row=2 * y + 1, column=names, sticky=start, pady=(8, 0))
            self.text(table, t(SYSTEMS[name]), 11, fg="#999999").grid(row=2 * y + 2, column=names, sticky=start)
            for x, p, fg in zip(spots, chances, ("#81c784", "#ff8a80", "#bbbbbb")):
                self.text(table, share(p), 16, fg=fg).grid(row=2 * y + 1, column=x, rowspan=2, pady=(8, 0))
        self.line(t("No system can beat {n} here, because of the 0", n=f"{have / goal:.0%}"), 13, "#ffb74d", pady=(16, 2))
        for words in (t("A system changes how you win and lose, never the 2.7% the house keeps"),
                      t("Bigger bets reach a far goal more often, but usually you lose everything"),
                      t("Small bets make your chips last longer, but almost never reach a far goal")):
            self.line(words, 12)

    @staticmethod
    def thousands(words):
        """What was typed, in thousands: 1000, 1000k, 4700 or 4.7m. None when it isn't a number."""
        words = words.strip().lower().replace(",", ".")
        times = 1000 if words.endswith("m") else 1
        try:
            value = float(words.rstrip("km").strip()) * times
        except ValueError:
            return None
        return round(value) if 1 <= value <= MOST_MONEY else None      # False for nan too

    def try_goal(self):
        have, goal, first = (self.thousands(b.get()) for b in self.goal_boxes)
        self.note = ""
        if not have:
            self.note = t("Type how many thousands you start with")
        elif not goal or goal <= have:
            self.note = t("The goal must be more than you have")
        elif not first or first > TABLE_LIMIT:
            self.note = t("Type a bet from 1 to {n}", n=TABLE_LIMIT)
        else:
            self.goal = have, goal, first
        self.draw()

    # ---------- guide ----------
    def pro_guide(self):
        table = self.tk.Frame(self.page, bg=BG)
        table.pack(anchor="e" if right_to_left() else "w", pady=(0, 6))
        self.app.table(table, [(t("Bet"), t("Numbers"), t("You win"), t("Chance")), *BETS], 12, 26)
        for title, why in RULES:
            self.line(t(title), 13, "#ffb74d")
            self.line(t(why), 12, pady=(0, 2))
