"""The side window over the game: past spins, picks, your chips and the betting guide."""
import queue
import sys
import threading
import time
from datetime import datetime

import cv2
import numpy as np

from language import amount, t, use
from methods import BIAS_SPINS, DOZENS, GUESSES, ROWS, WARM_UP, Learner, bias, colour_of, facts, shares
from money import Wallet, total
from settings import EDITION, HERE, TITLE, VERSION
from settings_window import SettingsWindow
from storage import delete_record, save_record
from table import Overlay
from vision import DIAMOND, EYE, ChipReader, SpinDetector, crop

# In pixels. On a 1920x1080 screen the window sits just above the game's bottom bar, so the key hints stay free.
# It covers the lower part of 1-18 and Even: their upper part can still be clicked.
WIDTH, HEIGHT = 620, 246
LEFT, BOTTOM = 4, 56   # distance from the edges of the main screen
MENU_WIDTH, MENU_ROW = 440, 22        # the list of methods, in two columns
GUIDE_WIDTH, GUIDE_HEIGHT = 748, 41    # the betting guide, between the row of chips and the bottom bar


class Window:
    PAINT = {"red": "#c62828", "black": "#2b2b2b", "green": "#2e7d32", "pick": "#1565c0", "done": "#43a047", "off": "#000000",
             "right": "#a5d6a7", "wrong": "#ef9a9a"}
    BG, BAR = "#111111", 22

    def __init__(self, reader, log, frames, stop, settings, record):
        import tkinter as tk
        if sys.platform == "win32":            # real pixels, whatever the Windows display scale is
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        self.tk, self.reader, self.log, self.stop, self.settings = tk, reader, log, stop, settings
        self.inbox, self.small, self.learner, self.wallet = queue.Queue(), False, Learner(record=record, off=settings["methods_off"], picks=settings["numbers_count"]), Wallet(settings)
        self.opened, self.picture_now = time.monotonic(), None   # picture_now = the last picture of the whole screen
        self.simulated = 5                     # how many spins the simulator plays
        self.options = None                    # the settings window, while it is open
        use(settings["language"])
        self.fixed = []                        # (label, its English text): texts that only change with the language
        self.root = root = tk.Tk()
        root.title(f"{TITLE} {EDITION} {VERSION}")
        if sys.platform == "win32":
            root.iconbitmap(default=str(HERE / "assets" / "icon.ico"))      # for every window of the app
        root.configure(bg=self.BG)
        root.overrideredirect(True)            # no Windows title bar
        root.attributes("-topmost", True)
        root.attributes("-alpha", settings["opacity"] / 100)

        bar = tk.Frame(root, bg="#222222", height=self.BAR)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        self.title = self.label(bar, TITLE, 12, fg="#bbbbbb", bg="#222222")
        self.title.pack(side="left", padx=8)
        self.note = self.label(bar, "", 11, fg="#999999", bg="#222222")
        self.button(bar, "\u2715", self.close, "#c62828")
        self.shrink = self.button(bar, "\u2013", self.toggle, "#444444")
        self.gear = self.button(bar, "\u2699", self.toggle_settings, "#444444")
        self.gear.config(font=("Segoe UI Symbol", -14))
        self.check_button = self.button(bar, t("Patterns"), self.open_patterns, "#444444")
        self.check_button.config(width=0, padx=8, font=("Segoe UI", -12))
        self.reset_button = self.button(bar, t("Reset"), self.reset, "#444444")
        self.reset_button.config(width=0, padx=8, font=("Segoe UI", -12))
        self.sure = False                      # Reset needs a second click
        self.blind, self.info = "", ""  # blind = why nothing is read now  # info = the small text in the top bar
        self.note.pack(side="right", padx=8)

        self.body = tk.Frame(root, bg=self.BG)
        self.body.pack(fill="both", expand=True)
        self.message = self.label(self.body, "", 15, fg="#dddddd", wraplength=WIDTH - 40)
        self.results = tk.Frame(self.body, bg=self.BG)
        self.chips = tk.Frame(self.results, bg=self.BG)
        self.chips.pack(side="left", anchor="n", padx=(2, 0), pady=(8, 0))
        self.text = tk.Frame(self.results, bg=self.BG)
        self.text.pack(side="left", anchor="n", padx=(6, 0), pady=(6, 0))

        self.box = tk.LabelFrame(self.body, fg="#ffb74d", bg=self.BG, bd=2,
                                 relief="groove", font=("Segoe UI", -14, "bold"))

        self.progress = tk.LabelFrame(self.body, fg="#90caf9", bg=self.BG, bd=2, relief="groove",
                                      font=("Segoe UI", -13, "bold"))

        self.chips_box = tk.LabelFrame(self.body, fg="#a5d6a7", bg=self.BG, bd=2, relief="groove",
                                       font=("Segoe UI", -13, "bold"))
        self.amounts = []
        for i, name in enumerate(("You have", "Last spin", "Since opening")):
            self.fix(self.label(self.chips_box, "", 11, fg="#999999", pady=0, bd=0), name).place(x=10 + i * 92, y=2, height=17)
            value = self.label(self.chips_box, "-", 15, pady=0, bd=0, font="Consolas")
            value.place(x=10 + i * 92, y=20, height=17)
            self.amounts.append(value)

        self.menu = None                       # the list of methods, while it is open
        self.ask = tk.Frame(self.body, bg=self.BG)
        self.picture = tk.Label(self.ask, bg=self.BG)
        self.picture.pack(side="left", padx=(0, 20))
        self.fix(self.label(self.ask, "", 14), "I can't read this one. Which number is it?").pack()
        self.fix(self.label(self.ask, "", 12, fg="#aaaaaa"), "Type it and press Enter").pack(pady=(0, 8))
        self.entry = tk.Entry(self.ask, width=6, justify="center", font=("Consolas", -20))
        self.entry.pack()
        self.entry.bind("<Return>", self.answer)
        no = self.fix(self.label(self.ask, "", 12, bg="#333333", cursor="hand2", padx=8), "It isn't a number")
        no.pack(pady=(8, 0))
        no.bind("<Button-1>", lambda e: self.answer(label="x"))
        self.translate()

        self.guide = tk.Toplevel(root, bg="#777777")
        self.guide.overrideredirect(True)
        self.guide.attributes("-topmost", True)
        self.guide.attributes("-alpha", settings["opacity"] / 100)

        self.marks = Overlay(self)             # the marks on the game's table

        self.place()
        self.show(self.message)
        self.stay_on_top()
        threading.Thread(target=self.work, args=(frames,), daemon=True).start()
        self.draw()
        root.after(100, self.poll)
        root.after(2000, self.retry_save)

    def fix(self, label, english):
        self.fixed.append((label, english))
        return label

    def translate(self):
        """Write every text that draw() doesn't write, in the chosen language."""
        for label, english in self.fixed:
            label.config(text=t(english))
        self.chips_box.config(text=f" {t('Your chips')} ")
        self.cancel_reset()
        self.check_button.config(text=t("Patterns"))
        self.show_state()

    def show_state(self):
        """Why nothing is read, if so: in the top bar, and in the middle while there are no spins."""
        self.title.config(text=f"{TITLE} - {self.blind}"[:70] if self.blind else TITLE)
        self.message.config(text=self.blind or t("Waiting for the first spin..."))

    def table(self, parent, rows, size, pad=8):
        """Rows of texts in columns: the first to the left, the others to the right."""
        for y, row in enumerate(rows):
            for x, text in enumerate(row):
                self.label(parent, text, size, pady=0, bd=0).grid(row=y, column=x, sticky="e" if x else "w", padx=(pad if x else 0, 0))

    def label(self, parent, text, size, fg="#eeeeee", bg=BG, font="Segoe UI", **more):
        return self.tk.Label(parent, text=text, fg=fg, bg=bg, font=(font, -size), **more)   # -size = pixels

    def button(self, bar, text, action, hover):
        b = self.label(bar, text, 13, bg="#222222", width=4, cursor="hand2")
        b.pack(side="right", fill="y")
        b.bind("<Button-1>", lambda e: action())
        b.bind("<Enter>", lambda e: b.config(bg=hover))
        b.bind("<Leave>", lambda e: b.config(bg="#222222"))
        return b

    def place(self):
        """Fixed size and place: only the top strip while minimized, the full window otherwise."""
        w, h = self.size()
        x, y = self.corner(w, h)
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        x, y = self.beside(GUIDE_WIDTH, GUIDE_HEIGHT)
        self.guide.geometry(f"{GUIDE_WIDTH}x{GUIDE_HEIGHT}+{x}+{y}")

    def size(self):
        return (230, self.BAR) if self.small else (WIDTH, HEIGHT)

    def corner(self, w, h):
        """Where a window of this size goes, in the corner chosen in the settings."""
        vertical, side = self.settings["place"].split()
        x = LEFT if side == "left" else self.root.winfo_screenwidth() - LEFT - w
        return x, LEFT if vertical == "top" else self.root.winfo_screenheight() - BOTTOM - h

    def beside(self, w, h):
        """Next to the window, on the side with room, level with its outer edge."""
        x, y = self.corner(WIDTH, h)
        return (x + WIDTH + 2 if self.settings["place"].endswith("left") else x - 2 - w), y

    def show_guide(self):
        hidden = self.small or not self.settings["guide"] or self.log.pending()
        self.guide.withdraw() if hidden else self.guide.deiconify()

    def apply_settings(self):
        """Called by the settings window after every change."""
        use(self.settings["language"])
        self.translate()
        for window in (self.root, self.guide, self.menu, self.options and self.options.window):
            if window:
                window.attributes("-alpha", 1 if self.options and window is self.options.window else self.settings["opacity"] / 100)
        self.learner.pick_many(self.settings["numbers_count"])
        self.learner.turn_off(self.settings["methods_off"])
        self.marks.fade()
        self.close_menu()
        self.place()
        self.show_guide()
        if not self.settings["chips"]:
            self.forget_chips()
        self.draw()

    def forget_chips(self):
        self.wallet = Wallet(self.settings)
        self.draw_wallet()

    def open_patterns(self):
        """The button for the pattern check: a new check every time."""
        if not self.options:
            self.toggle_settings()
        self.options.checked_key = None
        self.options.open("Patterns")

    def toggle_settings(self):
        if self.options:
            self.options.close()
        else:
            self.close_menu()
            self.options = SettingsWindow(self)
            self.draw_progress()

    def stay_on_top(self):
        """Clicking the game can push other windows behind it, so ask again every second."""
        self.marks.window.attributes("-topmost", True)      # first, so it stays under the other windows
        self.marks.window.lift()
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.guide.attributes("-topmost", True)
        self.guide.lift()
        if self.menu:
            self.menu.attributes("-topmost", True)
            self.menu.lift()
        if self.options:
            self.options.lift()
        self.hold_place()
        self.root.after(1000, self.stay_on_top)

    def hold_place(self):
        """The window can't be dragged, so if Windows shows it somewhere else, put it back."""
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes
        user = ctypes.WinDLL("user32")
        user.GetAncestor.restype, user.GetAncestor.argtypes = wintypes.HWND, [wintypes.HWND, wintypes.UINT]
        user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
        handle, now = user.GetAncestor(self.root.winfo_id(), 2), wintypes.RECT()     # 2 = the outer window
        x, y = self.corner(*self.size())
        if user.GetWindowRect(handle, ctypes.byref(now)) and (now.left, now.top) != (x, y):
            user.SetWindowPos(handle, None, x, y, 0, 0, 0x1 | 0x4 | 0x10)            # only move: same size, same layer, no focus

    def toggle(self):
        self.small = not self.small
        if self.small:
            self.close_menu()
            self.note.pack_forget()
            self.reset_button.pack_forget()
            self.check_button.pack_forget()
            self.gear.pack_forget()
            if self.options:
                self.options.close()
        else:
            self.gear.pack(side="right", fill="y")
            self.reset_button.pack(side="right", fill="y")
            self.check_button.pack(side="right", fill="y")
            self.note.pack(side="right", padx=8)
        self.show_guide()
        self.shrink.config(text="\u25a1" if self.small else "\u2013")
        self.place()

    def reset(self):
        """Delete all past spins: the ones in this window, and the total and percentages from before it."""
        if not self.sure:
            self.sure = True
            self.reset_button.config(text=t("Sure?"), fg="#ff8a80")
            self.root.after(3000, self.cancel_reset)
            return
        self.cancel_reset()
        try:
            delete_record()
            self.log.reset()
        except OSError:                        # Windows won't delete a file that is open in Excel
            self.note.config(text=t("Can't reset: the spins file is in use"))
            return
        self.learner, self.wallet = Learner(self.learner.choice, off=self.settings["methods_off"], picks=self.settings["numbers_count"]), Wallet(self.settings)
        self.draw_wallet()
        self.entry.delete(0, "end")
        self.info = ""
        self.show_state()
        self.draw()
        if self.options:
            self.options.draw()

    def cancel_reset(self):
        self.sure = False
        self.reset_button.config(text=t("Reset"), fg="#eeeeee")

    def show(self, part):
        for other in (self.message, self.results, self.box, self.progress, self.chips_box, self.ask):
            other.place_forget()
        self.show_guide()
        if part is not self.ask:
            self.progress.place(x=WIDTH - 326, y=149, width=320, height=66)
            self.chips_box.place(x=6, y=149, width=284, height=66)
        if part is self.results:
            part.place(x=10, y=0)
            self.box.place(x=WIDTH - 326, y=0, width=320, height=147)
        else:
            part.place(relx=0.5, rely=0.5, anchor="center")

    def work(self, frames):
        try:
            detector, chips = SpinDetector(self.reader), ChipReader(self.reader.originals)
            blind = False
            for when, frame in frames:
                if (frame is None) != blind:
                    blind = frame is None
                    self.inbox.put("Can't see the screen, trying again" if blind else "")
                self.marks.look(frame)
                if blind:
                    continue
                self.picture_now = frame
                hit = detector.feed(when, crop(frame, self.settings["box"] or DIAMOND))
                if hit:
                    self.inbox.put((when, hit))
                    chips.restart()
                if not self.settings["chips"]:
                    chips.restart()             # so the count is reported at once when this is turned on again
                    continue
                total = chips.feed(frame)
                if total is not None:
                    self.inbox.put((when, total))
            self.inbox.put("Finished")
        except BaseException as e:
            self.inbox.put(f"{type(e).__name__}: {e}")

    def retry_save(self):
        if self.log.unsaved:
            self.log.save()
            self.show_note()
        self.root.after(2000, self.retry_save)

    def show_note(self):
        if self.log.unsaved:
            self.note.config(text=t("Can't save, the spins file is in use. Retrying..."), fg="#ff8a80")
        else:
            self.note.config(text=self.info, fg="#999999")

    def poll(self):
        try:
            self.take_new_spins()
        finally:                                # one error must never stop the window from updating
            self.root.after(100, self.poll)

    def take_new_spins(self):
        changed = False
        while not self.inbox.empty():
            item = self.inbox.get()
            if isinstance(item, str):
                self.blind = t(item) if item else ""
                self.show_state()
                continue
            when, news = item
            if isinstance(news, int):            # a new chip total
                if not self.settings["chips"]:
                    continue
                self.wallet.update(when, news)
                self.draw_wallet()
                self.draw_guide()
                continue
            number, digits, raw = news
            self.wallet.spin()
            self.log.add(datetime.fromtimestamp(when).strftime("%Y-%m-%d %H:%M:%S"), number, (digits, raw))
            changed = True
        if changed:
            self.draw()
        self.marks.update()

    def answer(self, _=None, label=None):
        label, waiting = label or self.entry.get().strip().lower(), self.log.pending()
        self.entry.delete(0, "end")
        if not waiting or not (label == "x" or (label.isdecimal() and int(label) <= 36)):
            return
        row = waiting[0]
        if label == "x":
            self.log.answer(row["id"], None)
        else:
            self.log.answer(row["id"], int(label))
            self.reader.learn(int(label), row["pic"][0])
            for r in self.log.pending():            # the same digits may be waiting again
                number = self.reader.read(r["pic"][0])
                if number is not None:
                    self.log.answer(r["id"], number)
        self.draw()

    def draw(self):
        self.show_note()
        waiting = self.log.pending()
        if waiting:
            raw = waiting[0]["pic"][1]
            k = 110 / raw.shape[0]
            png = cv2.imencode(".png", cv2.resize(raw, None, fx=k, fy=k))[1].tobytes()
            self.photo = self.tk.PhotoImage(data=png)
            self.picture.config(image=self.photo)
            self.close_menu()
            self.show(self.ask)
            self.entry.focus_set()
            return
        spins = self.log.rows
        self.learner.follow([r["number"] for r in spins])
        if spins:
            save_record(self.learner.new_record())
        self.draw_progress()
        if not spins:
            self.show(self.message)
            return
        for w in self.chips.winfo_children():
            w.destroy()
        for i, r in enumerate(reversed(spins[-20:])):   # newest first
            self.chip(self.chips, r["number"], colour_of(r["number"]), 32).grid(
                row=i // 5, column=i % 5, padx=(0, 5), pady=(0, 6))
        for w in self.text.winfo_children():
            w.destroy()
        self.table(self.text, [(t("Spins"), len(spins))] + [(k, f"{share:.0%}") for k, _, share in shares([r["number"] for r in spins])], 12)
        self.draw_box()
        self.show(self.results)

    def chip(self, parent, text, colour, width, height=26, size=15, fg="#eeeeee"):
        cell = self.tk.Frame(parent, width=width, height=height, bg=self.PAINT.get(colour, "#455a64"))
        self.label(cell, text, size, fg=fg, bg=cell["bg"], font="Consolas").place(relx=.5, rely=.5, anchor="center")
        return cell

    def draw_box(self):
        for w in self.box.winfo_children():
            w.destroy()
        learner = self.learner
        self.info = t("Not a prediction")
        numbers = self.log.numbers()
        if len(numbers) >= BIAS_SPINS:
            self.info += f" | {bias(numbers)}"
        self.show_note()
        # one line per kind of bet: its name, the picks, and the real chance to win
        self.box.config(text=f" {t('Next spin')} / {t(learner.method)} ")
        lit = lambda texts, picked: [(text, "pick" if i == picked else "off") for i, text in enumerate(texts)]      # all three, with the picked one lit
        text_colour = {"pick": "#ffffff", "off": "#808080"}
        for x, y, name, picks, first, wide, size in (
                (8, 2, t("Sides"), [(side.upper(), side) for side in learner.sides], 72, 62, 14),
                (8, 27, t("Dozen"), lit(("1st", "2nd", "3rd"), learner.dozen), 72, 27, 12),
                (164, 27, t("Row"), lit(("34", "35", "36"), learner.row), 208, 20, 12)):
            self.label(self.box, name, 13, fg="#bbbbbb").place(x=x, y=y + 11, anchor="w")
            for k, (text, colour) in enumerate(picks):
                self.chip(self.box, text, colour, wide, 22, size, fg=text_colour.get(colour, "#eeeeee")).place(
                    x=first + k * (wide + (5 if wide > 30 else 2)), y=y)
        for y, chance in ((13, "49%"), (38, "32%")):
            self.label(self.box, chance, 13, fg="#bbbbbb").place(x=275, y=y, anchor="w")
        # the numbers have one or two lines, lowest first so they are easy to find on the table
        many = len(learner.numbers)
        line = max(12, many) if many <= 18 else 12 if many <= 24 else 18
        wide, size = {12: (20, 13), 15: (16, 12)}.get(line, (13, 11))
        high = 22 if many <= 18 else 14
        for k, n in enumerate(sorted(learner.numbers)):
            self.chip(self.box, n, colour_of(n), wide, high, size).place(x=8 + k % line * 264 / line, y=(54 if many <= 18 else 52) + k // line * 15)
        self.label(self.box, f"{len(learner.numbers) / 37:.0%}", 13, fg="#bbbbbb").place(x=275, y=66, anchor="w")
        if learner.result():                    # which of this method's picks were right on the last spin
            n, sides, dozen, numbers, row = learner.result()
            hit = (n - 1) // 12 if n else None
            about = "zero" if n == 0 else ", ".join((*facts(n), DOZENS[hit]))
            line = self.tk.Frame(self.box, bg=self.BG)      # two labels, so the English part keeps its order in Arabic
            line.place(x=8, y=92, anchor="w")
            self.label(line, t("Last spin"), 13, fg="#bbbbbb", pady=0, bd=0).pack(side="left")
            self.label(line, f"{n} ({about})", 13, pady=0, bd=0).pack(side="left", padx=(6, 0))
            checks = [(side.upper(), side in facts(n)) for side in sides]
            checks += [(DOZENS[dozen], dozen == hit), (ROWS[row], n > 0 and (n - 1) % 3 == row), ("NUMBER", n in numbers)]
            for k, (text, right) in enumerate(checks):     # light green = right, light red = wrong
                self.chip(self.box, text, "right" if right else "wrong", 47, 18, 12, fg="#111111").place(
                    x=9 + k * 50, y=102)
        else:
            self.label(self.box, t("After the next spin, you see here if it was right"), 12, fg="#999999").place(
                x=8, y=102, anchor="w")

    def draw_wallet(self):
        w = self.wallet
        self.amounts[0].config(text="-" if w.have is None else f"{w.have}k")
        for label, change in zip(self.amounts[1:], (w.last_spin(), w.session())):
            label.config(text="-" if change is None else f"{change:+}k" if change else "0k",
                         fg="#eeeeee" if not change else "#81c784" if change > 0 else "#ff8a80")

    def draw_progress(self):
        """Under the bets: a bar for the spins read so far, and the button that opens the list of methods."""
        for w in self.progress.winfo_children():
            w.destroy()
        learner = self.learner
        read, done = learner.spins(), learner.ready()
        verdict = "Spins read: {n} / one may beat luck" if learner.beats_luck() else \
            "Spins read: {n} / all still luck" if done else "Spins read: {n}"
        self.progress.config(text=f" {t(verdict, n=read if done else f'{read}/{WARM_UP}')} ",
                             fg="#81c784" if done else "#90caf9")
        bar = self.tk.Frame(self.progress, bg="#333333", width=296, height=6)
        bar.place(x=10, y=4)
        full = 296 * min(read, WARM_UP) // WARM_UP
        if full:
            self.tk.Frame(bar, bg=self.PAINT["done" if done else "pick"], width=full, height=6).place(x=0, y=0)
        name = learner.METHODS[learner.used()] if read or learner.choice is not None else "auto"
        text = "Method: {name}" if name == "auto" or not learner.bets[learner.used()] else \
            "Method: {name} {rate} (auto)" if learner.choice is None else "Method: {name} {rate}"
        text = t(text, name=t(name), rate=f"{learner.right[learner.used()] / GUESSES:.0%} +{learner.points[learner.used()]}")
        button = self.label(self.progress, text + ("   \u25c0" if self.menu else "   \u25b6"), 13, fg="#ffffff",
                            bg=self.PAINT["pick"], cursor="hand2", pady=0, bd=0)
        button.place(x=10, y=16, width=296, height=24)
        button.bind("<Button-1>", lambda e: self.toggle_menu())
        if self.menu:
            self.draw_menu()
        self.draw_guide()

    def draw_guide(self):
        """Beside the window: what the method does, and how much to put on each kind of bet."""
        for w in self.guide.winfo_children():
            w.destroy()
        m, have, use = self.learner.used(), self.wallet.top, self.settings     # top = your chips before this round's bets
        bets = self.wallet.bets()
        sides, each, dozen, numbers, on_number, zero, row = bets
        many = use["numbers_count"]
        which = self.learner.sides[0] if self.learner.sides else t("a side")
        side, on_dozen, on_row, on_numbers = (use[k] for k in ("side_share", "dozen_share", "row_share", "numbers_share"))
        whole = f"{use['sides'] * side + on_dozen + on_row + on_numbers + use['zero_share']}%"
        if have is None:
            amounts = [(t("{n} on each", n=f"{side}%") if use["sides"] > 1 else t("{n} on {side}", n=f"{side}%", side=which)) if use["sides"] else t("skip"),
                       f"{on_dozen}%" if on_dozen else t("skip"), f"{on_row}%" if on_row else t("skip"), t("{n} in total", n=f"{on_numbers}%") if on_numbers else t("skip"),
                       f"{use['zero_share']}%" if use["zero_share"] else t("skip"), whole]
        else:
            amounts = [t("skip") if not sides else t("{n} on {side}", n=f"{each}k", side=which) if sides == 1 else
                       t("{n} on each", n=amount(each)) if sides == 3 else t("{n} on {side}", n=f"{each}k", side=sides),
                       f"{dozen}k" if dozen else t("skip"), f"{row}k" if row else t("skip"),
                       t("{n} on all {count}" if numbers == many else "{n} on any {count}", n=amount(on_number), count=numbers) if numbers else t("skip"),
                       f"{zero}k" if zero else t("skip"), f"{total(bets)}k"]
        minutes, every = (time.monotonic() - self.opened) / 60, use["break_after"]
        advice, limits, colour = self.wallet.advice(), self.wallet.limits(), "#eeeeee"
        if advice == "stop":
            amounts = ["-"] * 6                 # no more bets to recommend
            rule = t("No chips left") if have == 0 else t("You lost {p}", p=f"{use['loss_limit']}%"), t("STOP for today") if use["loss_limit"] else ""
            colour = "#ff8a80"
        elif advice == "goal":
            rule, colour = (t("You won {p}", p=f"{use['win_goal']}%"), t("GOAL: time to leave")), "#81c784"
        elif every and minutes >= every and minutes % every < 5:      # shown for 5 minutes each time
            rule, colour = (t("Open for {n} minutes", n=f"{minutes:.0f}"), t("Take a short break")), "#90caf9"
        else:
            step = self.wallet.level() + 1
            rule = (t("Paroli: bet {n} of 3", n=step), t("Double after a win")) if use["bet_style"] == "paroli" else \
                (t("D'Alembert: first bet x {n}", n=step), t("Loss: 1 more, win: 1 less")) if use["bet_style"] == "dalembert" else \
                (t("Same bet every spin"), t("Never more after a loss"))
            if limits and use["loss_limit"] and use["win_goal"]:
                rule = rule[0], t("Stop at {low}, goal {high}", low=amount(limits[0]), high=amount(limits[1]))
        columns = ((192, t(self.learner.METHODS[m]), t(self.learner.ABOUT[m])), (90, t("Sides"), amounts[0]),
                   (72, t("Dozen"), amounts[1]), (52, t("Row"), amounts[2]), (92, t("Numbers"), amounts[3]), (44, "0", amounts[4]),
                   (58, t("Total"), amounts[5]), (146, *rule))
        self.tk.Frame(self.guide, bg=self.BG).place(x=1, y=1, width=GUIDE_WIDTH - 2, height=GUIDE_HEIGHT - 2)
        x = 9
        for i, (width, top, bottom) in enumerate(columns):
            money = 0 < i < 7
            self.label(self.guide, top, 11, fg="#ffb74d" if i == 0 else "#81c784" if top == "0" else "#999999", pady=0, bd=0).place(x=x, y=3, height=16)
            self.label(self.guide, bottom, 13 if money else 11, fg=colour if i == 7 else "#eeeeee", pady=0, bd=0).place(x=x, y=19, height=17)
            x += width

    def toggle_menu(self):
        if self.menu:
            self.close_menu()
        else:
            self.menu = self.tk.Toplevel(self.root, bg="#777777")
            self.menu.overrideredirect(True)
            self.menu.attributes("-topmost", True)
            rows = 1 + len(self.learner.METHODS) - len(self.learner.off)          # auto too
            tall = (rows + 1) // 2 * MENU_ROW + 2
            x, y = self.beside(MENU_WIDTH, tall)
            # at the bottom it ends above the row of chips, so that can still be read. At the top it is under the guide
            y = y + GUIDE_HEIGHT + 2 if y == LEFT else self.root.winfo_screenheight() * EYE[1] // 1080 - 6 - tall
            self.menu.geometry(f"{MENU_WIDTH}x{tall}+{x}+{y}")
        self.draw_progress()

    def close_menu(self):
        if self.menu:
            self.menu.destroy()
            self.menu = None

    def draw_menu(self):
        """Auto first, then top average and the other methods, the one with the most points first. Orange = in the vote now."""
        for w in self.menu.winfo_children():
            w.destroy()
        learner = self.learner
        rows, order = [(None, t("auto: the highest"), "")], np.lexsort((-learner.rates(), -learner.points)).tolist()
        order.sort(key=lambda m: m != learner.TOP)          # top average right under auto
        voters = learner.voters if learner.used() == learner.TOP else []
        rows += [(int(m), t(learner.METHODS[m]), f"{learner.right[m] / GUESSES:.0%}" if learner.bets[m] else "-")
                 for m in order if m not in learner.off]
        half = (len(rows) + 1) // 2
        height, width = MENU_ROW, (MENU_WIDTH - 2) // 2
        self.tk.Frame(self.menu, bg=self.BG).place(x=1, y=1, width=MENU_WIDTH - 2, height=half * MENU_ROW)
        for i, (choice, name, rate) in enumerate(rows):
            colour = self.PAINT["pick"] if choice == learner.choice else self.BG
            row = self.tk.Frame(self.menu, bg=colour, cursor="hand2")
            row.place(x=1 + i // half * width, y=1 + i % half * height, width=width, height=height)
            parts = [row, self.label(row, name, 13, fg="#ffb74d" if choice in voters else "#eeeeee", bg=colour, pady=0, bd=0), self.label(row, rate, 13, bg=colour, pady=0, bd=0)]
            parts[1].pack(side="left", padx=(8, 0))
            parts[2].pack(side="right", padx=(0, 8))
            if choice is not None and learner.bets[choice]:                     # its points, until a spin with 4 or more wrong
                points = learner.points[choice]
                parts.append(self.label(row, f"+{points}" if points else "0", 13, fg="#81c784" if points else "#ff8a80", bg=colour, pady=0, bd=0))
                parts[-1].place(x=width - 50, y=height // 2, anchor="e")
            for part in parts:
                part.bind("<Button-1>", lambda e, choice=choice: self.choose_method(choice))

    def choose_method(self, choice):
        self.learner.use(choice)
        self.close_menu()
        self.draw()

    def change_spin(self, id_, number):
        """Correct a spin, or delete it with None."""
        self.log.answer(id_, number)
        self.draw()
        save_record(self.learner.new_record())

    def close(self):
        self.stop.set()
        if self.log.unsaved:
            self.log.save()
        self.root.destroy()
