"""Run with: python test_window.py     Opens the real window for a moment, in a temporary folder. Never your real spins."""
import json
import tempfile
import threading
import time
import tkinter
import tkinter.font
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import language
import settings
import storage
import window
from methods import Learner
from vision import Reader


class Test(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        f = Path(folder.name)
        for patch in (mock.patch.multiple(storage, SPINS=f, LOG_FILE=f / "spins.json", RECORD_FILE=f / "methods.json"),
                      mock.patch.multiple(settings, SETTINGS_FILE=f / "settings.json", OLD_CONFIG=f / "config.json")):
            patch.start()
            self.addCleanup(patch.stop)
        old = storage.Log("screen_1")
        old.add("2026-12-01 10:00:00", 5, None)
        storage.save_record({"spins": 216, "methods": {"hot": [377, 840]}})
        self.settings = settings.load_settings()
        self.settings["language"] = "en"
        self.app = window.Window(Reader(), storage.Log("screen_2"), iter(()), threading.Event(), self.settings, storage.load_record())
        self.addCleanup(self.app.close)
        self.addCleanup(language.use, "en")
        self.app.root.report_callback_exception = lambda *e: self.fail(e)
        for n in (9, 30, 8):
            self.app.log.add("2026-12-02 10:00:00", n, None)
        self.app.draw()

    def find(self, words, where=None):
        """The label with these words."""
        def walk(w):
            yield w
            for child in w.winfo_children():
                yield from walk(child)
        for w in walk(where or self.app.options.window):
            if isinstance(w, tkinter.Label) and str(w.cget("text")).startswith(words):
                return w
        self.fail(f"no {words!r}")

    def click(self, widget):
        self.app.root.update()                  # events only reach windows that are already on the screen
        widget.event_generate("<Button-1>")
        self.app.root.update()

    def open(self, tab):
        if not self.app.options:
            self.click(self.app.gear)
        self.click(self.find(tab))

    def labels(self, where):
        for w in where.winfo_children():
            if isinstance(w, tkinter.Label):
                yield w
            yield from self.labels(w)

    def test_everything_fits_in_every_language(self):
        app, wrong = self.app, []

        def fits(w, width, what):
            if w.winfo_reqwidth() > width:
                wrong.append((code, what, w.cget("text"), w.winfo_reqwidth() - width))

        app.wallet.update(0, 112)
        for i in range(25):
            app.log.add("2026-12-02 11:00:00", i, None)
        app.draw()
        app.simulated = 20
        self.settings.update(settings.PLANS["Balanced"])
        self.open("Betting")
        for code in settings.LANGUAGES:
            self.settings["language"] = code
            app.options.changed()
            for tab in app.options.TABS:
                app.options.open(tab)
                if tab == "My spins":
                    app.options.select(1)
                if tab == "Simulator":
                    for m in range(18):
                        app.options.choose(m)
                        app.root.update()
                        fits(app.options.chooser, app.options.chooser.winfo_width(), "chooser")
                        self.assertLessEqual(app.options.chooser.master.winfo_reqwidth(), app.options.page.winfo_width(), (code, m))
                    app.options.choose(None)
                    app.options.toggle_list()
                    app.root.update()
                    for row in app.options.listed.winfo_children():
                        if sum(w.winfo_reqwidth() for w in row.winfo_children()) + 20 > row.winfo_width() > 20 and row.winfo_children():
                            wrong.append((code, "list", row.winfo_children()[0].cget("text")))
                    app.options.toggle_list()
                app.root.update()
                page = app.options.page
                if page.winfo_reqheight() > page.winfo_height():
                    wrong.append((code, tab, "height", page.winfo_reqheight() - page.winfo_height()))
                for part in (page, app.options.tabs):
                    if part.winfo_reqwidth() > part.winfo_width():
                        wrong.append((code, tab, "width", part.winfo_reqwidth() - part.winfo_width()))
                for w in self.labels(page):                     # nothing is cut off or outside the page
                    x = w.winfo_rootx() - page.winfo_rootx()
                    if w.winfo_width() < w.winfo_reqwidth() or w.winfo_height() < w.winfo_reqheight() or x < 0 \
                            or x + w.winfo_width() > page.winfo_width() + 1:
                        wrong.append((code, tab, w.cget("text"), w.winfo_reqwidth() - w.winfo_width(), x))
                if tab in ("Betting", "Window", "Reading"):     # the words don't reach the arrows
                    for row in page.winfo_children():
                        words = [w for w in row.winfo_children() if isinstance(w, tkinter.Label)]
                        if row.winfo_height() == 40 and len(words) == 6:
                            fits(words[0], 405, tab), fits(words[1], 405, tab)
            for m in (None, *range(len(app.learner.METHODS))):
                app.choose_method(m)
                app.root.update()
                parts = sorted((w.winfo_x(), w.winfo_y(), w) for w in app.guide.winfo_children() if isinstance(w, tkinter.Label))
                for x, _, w in parts:
                    after = [other for other, *_ in parts if other > x] or [window.GUIDE_WIDTH]
                    fits(w, min(after) - x - 2, "guide")
                button = [w for w in self.labels(app.progress)][0]
                fits(button, 296, "method")
                bold = tkinter.font.Font(font=app.box.cget("font"))
                self.assertLess(bold.measure(app.box.cget("text")), 305, (code, m))
            self.assertLess(tkinter.font.Font(font=app.progress.cget("font")).measure(app.progress.cget("text")), 308, code)
            for state in ((0, 80), (0, 140), (0, 0)):           # stop, goal, no chips
                with mock.patch.object(app.wallet, "top", state[1]):
                    app.draw_guide()
                    for w in list(app.guide.winfo_children())[-1:]:
                        fits(w, 140, "guide end")
                    fits(list(app.guide.winfo_children())[-2], 140, "guide end")
            for w, english in app.fixed[:3]:
                fits(w, 90, "chips")
            for w in self.labels(app.box):
                if w.winfo_x() == 8 and w.winfo_y() < 60:
                    fits(w, 64, "box")
            app.toggle_menu()
            app.root.update()
            for row in app.menu.winfo_children():
                need = sum(w.winfo_reqwidth() for w in row.winfo_children()) + 20
                if row.winfo_children() and need > row.winfo_width():
                    wrong.append((code, "menu", row.winfo_children()[0].cget("text"), need - row.winfo_width()))
            app.close_menu()
        self.assertEqual(wrong, [], "\n" + "\n".join(map(str, wrong)))
        self.click(app.gear)
        self.assertIsNone(app.options)

    def test_simulator(self):
        self.settings.update(settings.PLANS["Balanced"])
        for i in range(30):
            self.app.log.add("2026-12-02 11:00:00", i, None)
        self.app.draw()
        self.open("Simulator")
        o = self.app.options
        self.assertIsNone(o.method)                                 # like the app: on auto

        def calculate(money, count):
            for box, words in ((o.money_box, money), (o.count_box, count)):
                box.delete(0, "end")
                box.insert(0, words)
            self.click(self.find("Calculate"))
            return o.money, self.app.simulated, len(o.results[None]), bool(o.note)

        self.assertEqual(calculate("250", "25"), (250, 25, 25, False))
        self.assertEqual(calculate("90k", "500"), (90, 500, 32, False))     # only 32 spins have a pick
        self.assertTrue(self.find("Spins with a pick so far: 32"))
        for wrong in (("abc", "500"), ("", "500"), ("90", "0"), ("90", "501"), ("90", "x")):
            self.assertEqual(calculate(*wrong), (90, 500, 32, True), wrong)
        self.assertEqual(calculate("90", "25"), (90, 25, 25, False))
        for shown in ("16 - 25", "6 - 15", "1 - 5"):                # the newest first, then back
            self.assertTrue(self.find(shown))
            self.click(self.find("\u25c0", o.page))
        self.assertTrue(self.find("1 - 5"))                         # stays on the last page
        self.click(o.chooser)
        self.assertTrue(o.listed)
        self.click(self.find("cold", o.listed))
        self.assertEqual((Learner.METHODS[o.method], o.listed), ("cold", None))
        self.assertTrue(self.find("16 - 25"))
        self.click(o.chooser)
        self.click(self.find("auto", o.listed))
        self.assertIsNone(o.method)
        self.assertIsNone(self.app.learner.choice)                  # the simulator never changes what the app uses

    def test_simulator_without_spins(self):
        self.app.reset()
        self.app.reset()
        self.open("Simulator")
        self.assertTrue(self.find("Play a few spins first"))
        self.click(self.app.options.chooser)
        self.click(self.find("hot", self.app.options.listed))
        self.click(self.find("Calculate"))

    def test_options_change_the_app_and_are_saved(self):
        self.open("Betting")
        self.click(self.find("Play longest"))
        self.assertEqual(self.settings["sides"], 1)
        self.open("Window")
        arrows = [w for row in self.app.options.page.winfo_children() for w in row.winfo_children() if w.cget("text") == "\u25b6"]
        self.click(arrows[1])                                       # bottom right
        self.app.root.update()
        self.assertEqual(self.app.root.winfo_x(), self.app.root.winfo_screenwidth() - window.WIDTH - window.LEFT)
        self.assertLess(self.app.guide.winfo_x(), self.app.root.winfo_x())
        self.assertEqual(settings.load_settings()["place"], "bottom right")
        self.settings["guide"] = False
        self.app.options.changed()
        self.assertEqual(self.app.guide.state(), "withdrawn")
        self.app.draw()
        self.assertEqual(self.app.guide.state(), "withdrawn")       # stays hidden after a spin
        self.click(self.find("Use everything recommended"))
        self.assertEqual((self.app.guide.state(), self.settings["place"]), ("normal", "bottom left"))

    def test_correct_and_delete_a_spin(self):
        self.open("My spins")
        o = self.app.options
        for id_, value, want in ((2, "99", [5, 9, 30, 8]), (2, "17", [5, 17, 30, 8]), (1, "0", [0, 17, 30, 8])):
            o.select(id_)
            o.entry.insert(0, value)
            o.correct()
            self.assertEqual(self.app.log.numbers(), want)
        self.assertEqual(self.app.learner.seen, [17, 30, 8])
        o.select(4)
        o.delete()
        self.assertEqual((self.app.log.numbers(), self.app.learner.seen), ([0, 17, 30], [17, 30]))
        self.assertEqual(storage.load_record()["spins"], 218)

    def test_set_the_place_of_the_number(self):
        self.open("Reading")
        o = self.app.options
        o.pick(np.zeros((1080, 1920, 3), np.uint8))
        self.app.root.update()
        canvas = next(w for w in o.picker.winfo_children() if isinstance(w, tkinter.Canvas))
        self.app.root.update()
        canvas.event_generate("<Button-1>", x=700, y=300)
        canvas.event_generate("<B1-Motion>", x=650, y=250)
        canvas.event_generate("<ButtonRelease-1>", x=600, y=200)    # dragged from the bottom right to the top left
        self.assertIsNone(o.picker)
        np.testing.assert_allclose(settings.load_settings()["box"], [600 / 1280, 200 / 720, 100 / 1280, 100 / 720])
        self.click(self.find("Use the normal place"))
        self.assertIsNone(settings.load_settings()["box"])

    def test_reset_deletes_all_past_spins(self):
        self.open("My spins")
        self.app.reset()
        self.assertEqual(len(self.app.log.numbers()), 4)            # one click only asks
        self.app.reset()
        self.assertEqual((json.loads(storage.LOG_FILE.read_text()), storage.load_record()["spins"]), ([], 0))
        self.assertEqual((self.app.learner.spins(), self.app.learner.bets.sum()), (0, 0))

    def test_guide(self):
        words = lambda: " | ".join(w.cget("text") for w in self.app.guide.winfo_children() if isinstance(w, tkinter.Label))
        w = self.app.wallet
        w.update(0, 100)
        self.app.draw_guide()
        self.assertIn("Stop at 80k, goal 120k", words())
        with mock.patch.object(self.app, "opened", time.monotonic() - 31 * 60):
            self.app.draw_guide()
            self.assertIn("Take a short break", words())
            w.spin()
            w.update(1, 80)
            self.app.draw_guide()
            self.assertIn("STOP for today", words())                # more important than the break
        self.settings["chips"] = False
        self.app.apply_settings()
        self.assertIn("1% on each", words())


if __name__ == "__main__":
    unittest.main()
