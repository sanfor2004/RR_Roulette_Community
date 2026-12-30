"""Run with: python test_table.py     Opens the real window for a moment, in a temporary folder. Never your real spins."""
import unittest

import numpy as np

import table
from methods import colour_of
from money import Wallet
from test_window import Test as WindowTest


def betting_view(w=1920, h=1080):
    """A simple drawing of the table, with the numbers in the right places."""
    import cv2
    frame = np.full((h, w, 3), (60, 100, 20), np.uint8)
    for n in range(1, 37):
        paint = (30, 30, 220) if colour_of(n) == "red" else (20, 25, 30)
        cv2.fillPoly(frame, [table.ring(table.spot(n), .42, .43, w, h).astype(np.int32)], paint)
    return frame


class Test(unittest.TestCase):
    def test_places(self):
        """Measured in the game, on a 1920x1080 screen."""
        for n, x, y in ((1, 275, 528), (3, 373, 226), (17, 900, 366), (34, 1643, 526), (36, 1544, 226), (0, 214, 363)):
            px, py = table.on_screen([table.spot(n)], 1920, 1080)[0]
            self.assertLess(abs(px - x) + abs(py - y), 24, (n, px, py))

    def test_corners(self):
        groups = lambda numbers: sorted(group for _, group in table.corners(numbers))
        self.assertEqual(table.corners([25, 28]), [((9, 2), [25, 28])])     # the corner of 25, 26, 28 and 29
        self.assertEqual(table.corners([1, 5]), [((1, 2), [1, 5])])
        self.assertEqual(table.corners([5, 6, 9]), [((2, 1), [5, 6, 9])])   # the corner of 5, 6, 8 and 9
        self.assertEqual(table.corners([33, 36]), [((11, 1), [33, 36])])    # the last column
        self.assertEqual(groups([1, 2, 4, 5, 9]), [[1, 2, 4, 5]])
        self.assertEqual(groups([3, 4]), [])                    # next to each other as numbers, not on the table
        self.assertEqual(groups([0, 1, 36]), [])
        self.assertEqual(groups([1, 4, 7, 10]), [[1, 4], [7, 10]])
        for n in range(1, 33):
            if n % 3:                                           # the position is the middle of the four numbers
                (x, y), group = table.corners(table.square(n))[0]
                self.assertEqual(group, sorted(table.square(n)))
                np.testing.assert_allclose((x, y), np.mean([table.spot(k) for k in group], axis=0))
        rng = np.random.default_rng(1)
        for _ in range(500):
            picks = [int(n) for n in rng.choice(37, 12, replace=False)]
            used = [n for group in groups(picks) for n in group]
            self.assertEqual(len(used), len(set(used)))
            self.assertLessEqual(set(used), set(picks))

    def test_pairs(self):
        self.assertEqual(table.pairs([25, 28]), [((9, 2.5), [25, 28])])
        self.assertEqual(table.pairs([1, 2]), [((.5, 2), [1, 2])])
        self.assertEqual(table.pairs([1, 5, 0, 36]), [])
        self.assertEqual(table.pairs([3, 4]), [])
        self.assertEqual(sorted(two for _, two in table.pairs([1, 4, 7, 10])), [[1, 4], [7, 10]])

    def test_only_in_the_betting_view(self):
        self.assertTrue(table.in_view(betting_view()))
        self.assertTrue(table.in_view(betting_view(2560, 1440)))
        for paint in (0, 90, 255):
            self.assertFalse(table.in_view(np.full((1080, 1920, 3), paint, np.uint8)))
        self.assertFalse(table.in_view(np.zeros((5, 5, 3), np.uint8) + 128))


    def test_frame_above_a_window(self):
        whole = table.frame(table.BOXES["even"], 1920, 1080)
        short = table.above(whole, (4, 778, 624, 1024))
        self.assertLess(short[:, 1].max(), 778)
        self.assertGreater(short[2:, 1].min(), short[:2, 1].max() + 20)
        np.testing.assert_allclose(short[:2], whole[:2])
        for other in (4, 1002, 234, 1024), (4, 4, 624, 250), (1296, 778, 1916, 1024):      # minimized, at the top, at the right
            np.testing.assert_allclose(table.above(whole, other), whole)


class InTheWindow(WindowTest):
    def test_marks(self):
        marks, app = self.app.marks, self.app
        self.settings["table_sides"] = False
        shapes = lambda: len(marks.canvas.find_all())
        marks.look(betting_view())
        marks.update()
        rings = 2 * len(app.learner.numbers)                    # a line and its dark edge
        spots = 2 * (len(table.corners(app.learner.numbers)) + len(table.pairs(app.learner.numbers)))
        self.assertEqual(shapes(), rings + spots)               # no amounts while the chips are unknown
        app.wallet.update(0, 2000)
        marks.update()
        self.assertEqual(shapes(), 2 * rings + 2 * spots)       # an amount on every number and circle
        self.settings["table"] = "numbers"
        marks.update()
        self.assertEqual(shapes(), 2 * rings)
        self.settings["table"] = "2 and 4"
        marks.look(np.zeros((1080, 1920, 3), np.uint8))         # the wheel spins
        marks.update()
        self.assertEqual(shapes(), 0)
        marks.look(betting_view())
        marks.update()
        self.assertGreater(shapes(), 0)
        app.wallet.spin()
        app.wallet.update(50, 1000)                             # at the loss limit: the marks stay, with a message and no amounts
        marks.update()
        self.assertEqual(shapes(), rings + spots + 2)
        texts = [marks.canvas.itemcget(i, "text") for i in marks.canvas.find_all() if marks.canvas.type(i) == "text"]
        self.assertEqual(texts, ["You lost 20% - STOP for today"])
        self.settings.update(loss_limit=0, win_goal=0)          # no limits: never a message, however the game goes
        for chips in (500, 90, 9000, 0):
            app.wallet.spin()
            app.wallet.update(100, chips)
            marks.update()
            app.draw_guide()
            words = [marks.canvas.itemcget(i, "text") for i in marks.canvas.find_all() if marks.canvas.type(i) == "text"]
            words += [label.cget("text") for label in self.labels(app.guide)]
            self.assertFalse([w for w in words if "STOP" in w or "GOAL" in w or "%" in w or "inf" in w], chips)
            self.assertGreaterEqual(shapes(), rings)
        self.open("Betting")
        self.assertFalse([w for w in self.labels(app.options.window) if "inf" in str(w.cget("text"))])
        app.options.close()
        self.settings.update(loss_limit=20, win_goal=20)
        app.wallet = Wallet(self.settings)
        app.wallet.update(0, 0)                                 # no chips bought yet
        marks.update()
        self.assertGreater(shapes(), 0)
        self.settings["table"] = "off"
        marks.look(betting_view())
        marks.update()
        self.assertEqual(shapes(), 0)

    def test_opacity(self):
        solid = lambda: float(self.app.marks.window.attributes("-alpha"))
        self.assertAlmostEqual(solid(), 1, 1)
        self.settings["table_opacity"] = 40
        self.app.apply_settings()
        self.assertAlmostEqual(solid(), .4, 1)

    def test_sides(self):
        marks, app = self.app.marks, self.app
        self.settings["table"] = "off"
        shapes = lambda: len(marks.canvas.find_all())
        marks.look(betting_view())
        marks.update()
        self.assertEqual(shapes(), 2 * 5)                       # three sides, a dozen and a row
        app.wallet.update(0, 1000)
        marks.update()
        self.assertEqual(shapes(), 2 * 5 + 2 * 4)               # amounts on all but the row: it is on skip
        self.settings["sides"] = 1
        self.settings["dozen_share"] = 0
        marks.update()
        self.assertEqual(shapes(), 2 * 5 + 2)                   # only one side is in the plan now
        self.settings["table_sides"] = False
        marks.look(betting_view())
        marks.update()
        self.assertEqual(shapes(), 0)


for name in dir(WindowTest):                                    # only its setup is wanted here, not its tests
    if name.startswith("test_"):
        setattr(InTheWindow, name, None)
del WindowTest

if __name__ == "__main__":
    unittest.main()
