"""Run with: python test_rr_roulette.py     Uses a temporary folder, never your real spins."""
import itertools
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

import methods
import money
import settings
import storage
import vision


def curve():
    """A curved line, like the one that was once saved as a 1."""
    img = np.zeros((64, 48), np.uint8)
    cv2.ellipse(img, (12, 16), (10, 14), 0, -90, 0, 255, 3)
    cv2.line(img, (22, 16), (22, 63), 255, 3)
    return img


class Test(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        spins = Path(folder.name)
        patch = mock.patch.multiple(storage, SPINS=spins, LOG_FILE=spins / "spins.json", RECORD_FILE=spins / "methods.json")
        patch.start()
        self.addCleanup(patch.stop)
        patch = mock.patch.multiple(settings, SETTINGS_FILE=spins / "settings.json", OLD_CONFIG=spins / "config.json")
        patch.start()
        self.addCleanup(patch.stop)
        self.settings = settings.Settings()
        self.picture = (vision.Reader().originals[:1], np.zeros((108, 108, 3), np.uint8))

    def saved(self):
        return [r["number"] for r in json.loads(storage.LOG_FILE.read_text(encoding="utf-8"))]

    def test_reads_every_digit(self):
        reader = vision.Reader()
        for label, d in reader.originals:
            self.assertEqual(reader.read([d]), int(label))
            self.assertTrue(reader.are_digits([d]))

    def test_curved_line_is_ignored_and_never_learned(self):
        reader = vision.Reader()
        self.assertFalse(reader.are_digits([curve()]))
        before = len(reader.known)
        with mock.patch.object(cv2, "imwrite") as write:
            reader.learn(1, [curve()])
        write.assert_not_called()
        self.assertEqual(len(reader.known), before)

    def test_only_one_window(self):
        lock = storage.one_at_a_time()
        with self.assertRaises(SystemExit):
            storage.one_at_a_time()
        lock.close()
        storage.one_at_a_time().close()

    def test_blocked_save_keeps_spins(self):
        log = storage.Log("a")
        log.add("t", 5, None)
        with mock.patch.object(os, "replace", side_effect=PermissionError):
            log.add("t", 6, None)
            self.assertTrue(log.unsaved)
        self.assertEqual(self.saved(), [5])
        self.assertEqual([r["number"] for r in storage.load_spins()], [5, 6])   # a restart would find both
        log.save()
        self.assertFalse(log.unsaved)
        self.assertEqual(self.saved(), [5, 6])

    def test_unread_spin_waits_for_an_answer(self):
        log = storage.Log("a")
        log.add("t", None, self.picture)
        log.answer(log.pending()[0]["id"], 17)
        self.assertEqual((log.pending(), self.saved()), ([], [17]))

    def test_screen_reading_survives_a_failed_picture(self):
        class Grabber:
            calls = 0
            monitors = [None, "main"]
            __enter__ = lambda self: self
            __exit__ = lambda self, *_: False

            def grab(self, _):
                Grabber.calls += 1
                if Grabber.calls == 2:
                    raise OSError("the screen is locked")
                return np.zeros((4, 4, 4), np.uint8)

        stop = threading.Event()
        with mock.patch.dict("sys.modules", mss=mock.Mock(MSS=Grabber)), mock.patch.object(stop, "wait"):
            frames = vision.screen_frames(stop, self.settings)
            seen = [next(frames)[1] is not None for _ in range(4)]
        self.assertEqual(seen, [True, False, True, True])

    def test_damaged_save_does_not_stop_the_window(self):
        for text in ("{broken", '{"a": 1}', "[1]"):
            storage.LOG_FILE.write_text(text)
            log = storage.Log("a")
            log.add("t", 7, None)
            self.assertEqual(self.saved(), [7])
            kept = list(storage.SPINS.glob("spins.damaged_*"))
            self.assertEqual([p.read_text() for p in kept], [text])     # set aside, not deleted
            kept[0].unlink()

    def test_spins_are_kept_after_reopening(self):
        for session, n in (("screen_1", 4), ("video_x", 5), ("screen_2", 6)):
            log = storage.Log(session)
            self.assertEqual(log.rows, [])                              # the list on the screen starts empty
            log.add("t", n, None)
        self.assertEqual((self.saved(), log.numbers()), ([4, 5, 6], [4, 6]))
        self.assertEqual(len({r["id"] for r in storage.load_spins()}), 3)

    def test_replay(self):
        rows = [storage.Log.record(i, "a", "t", n) for i, n in enumerate((7, 7, 0))]
        learner = methods.Learner()
        learner.learn(7)
        spins, won = methods.replay(rows)
        self.assertEqual(spins, 2)
        m = methods.Learner.METHODS.index("repeat last")                     # wins 3 sides and the dozen, then 0 loses all
        self.assertEqual(won[m, 0], 5 - 4)
        spun = [storage.Log.record(i, "a", "t", int(n)) for i, n in enumerate(np.random.default_rng(4).integers(0, 37, 4000))]
        spins, won = methods.replay(spun)
        self.assertTrue(np.all(abs(won[:, 0] / spins + 4 / 37) < .12), won)     # everyone loses about 2.7% of 4k

    def test_simulator(self):
        rows = [storage.Log.record(i, s, "t", n) for i, (s, n) in enumerate((("a", 1), ("a", 8), ("b", 7), ("b", 7), ("b", 0), ("b", 20)))]
        spins = methods.past_picks(rows, self.settings["numbers_count"])
        self.assertEqual([n for n, *_ in spins], [8, 7, 0, 20])          # the first spin of a session has no pick
        self.assertEqual(methods.past_picks([]), [])
        m = methods.Learner.METHODS.index("repeat last")
        lines = money.simulate(spins[1:3], m, 1200, self.settings)      # 12k on 3 sides, the dozen and 0, 1k on 15 numbers
        n, bets, total, change, after = lines[0]
        spots = len(spins[1][1][m][2])
        self.assertEqual((n, total, after), (7, 5 * 12 + spots, 1200 + change))
        self.assertEqual(bets[:5], [("RED", True), ("ODD", True), ("1-18", True), ("1st 12", True), ("0", False)])
        self.assertEqual(change, 3 * 12 + 2 * 12 - 12 + (36 * bets[5][1] - spots))
        self.assertEqual([right for _, right in lines[1][1][:5]], [False] * 4 + [True])      # 0 loses every side and the dozen
        self.settings.update(settings.PLANS["Play longest (recommended)"], zero_share=0)
        self.assertEqual([line[2:5] for line in money.simulate(spins[1:3], m, 1, self.settings)], [(1, 1, 2), (1, -1, 1)])
        self.assertEqual(money.simulate(spins[2:], m, 1, self.settings)[1][2:5], (0, 0, 0))      # no money left: no bet

    def test_simulator_agrees_with_the_replay(self):
        rows = [storage.Log.record(i, "a", "t", int(n)) for i, n in enumerate(np.random.default_rng(6).integers(0, 37, 40))]
        self.settings.update(sides=3, side_share=1, dozen_share=1, numbers_share=0, zero_share=0)
        won = methods.replay(rows)[1]
        spins = methods.past_picks(rows)
        for m in range(len(methods.Learner.METHODS)):                                             # with 100-199k every bet is 1k, like in the replay
            self.assertEqual(money.simulate(spins, m, 150, self.settings)[-1][4] - 150, won[m, 0])

    def test_luck_is_not_called_skill(self):
        false_alarms = 0
        for seed in range(30):
            learner = methods.Learner()
            for n in np.random.default_rng(seed).integers(0, 37, 200).tolist():
                learner.learn(n)
            false_alarms += learner.beats_luck()
        self.assertEqual(false_alarms, 0)
        learner = methods.Learner()
        self.assertFalse(learner.beats_luck())
        learner.follow([7] * 60)                                        # a wheel that always gives 7
        self.assertTrue(learner.beats_luck())

    def test_bias(self):
        self.assertEqual(methods.bias([1] * 10), "Bias check 10/185")
        self.assertEqual(methods.bias(list(range(37)) * 5), "Wheel looks fair")
        self.assertEqual(methods.bias(list(range(37)) * 5 + [7] * 30), "Maybe biased!")

    def test_stop_and_goal(self):
        w = money.Wallet(self.settings)
        self.assertEqual((w.limits(), w.advice()), (None, None))
        w.update(0, 100)
        self.assertEqual((w.limits(), w.advice()), ((80, 120), None))
        for total, advice in ((81, None), (80, "stop"), (119, None), (120, "goal"), (0, "stop")):
            w.spin()
            w.update(0, total)
            self.assertEqual(w.advice(), advice, total)

    def test_correct_and_delete_a_spin(self):
        storage.Log("screen_1").add("t", 1, None)
        log = storage.Log("screen_2")
        for n in (2, 3):
            log.add("t", n, None)
        log.answer(1, 30)                                               # from an earlier day
        log.answer(2, None)
        self.assertEqual((self.saved(), log.numbers()), ([30, 3], [30, 3]))

    def test_older_spins_from_the_backup(self):
        folder = storage.SPINS / "backup" / "one"
        folder.mkdir(parents=True)
        rows = [storage.Log.record(i, "screen_1", f"2026-12-0{i}", i) for i in (1, 2)]
        (folder / "spins.json").write_text(json.dumps(rows))
        log = storage.Log("screen_9")
        log.add("2026-12-09", 9, None)
        self.assertEqual((log.add_older(), log.add_older()), (2, 0))    # never twice
        self.assertEqual(self.saved(), [1, 2, 9])
        self.assertEqual(len({r["id"] for r in storage.load_spins()}), 3)
        path, count = log.export()
        self.assertEqual((count, len(path.read_text().splitlines())), (3, 4))

    def test_settings(self):
        s = settings.load_settings()                                    # no file: bets as before
        self.assertEqual((s.plan(), money.stakes(1200, s)), ("Balanced", (3, 12, 12, 15, 1, 12, 0)))
        s.step("opacity", 1)
        s["box"] = [.1, .2, .3, .4]
        self.assertTrue(s.save())
        self.assertEqual(settings.load_settings(), s)
        for bad in ('{"opacity": 7, "sides": "3", "guide": 1, "box": [0, 0, 0, 0]}', "[1]", "{broken"):
            settings.SETTINGS_FILE.write_text(bad)
            self.assertEqual(settings.load_settings(), settings.Settings(), bad)
        for key, option in settings.OPTIONS.items():
            self.assertIn(option[4], option[3], key)
            for by in (1, -1):                                          # the ends of every list are safe
                for _ in range(20):
                    s.step(key, by)
                self.assertEqual(s[key], list(option[3])[-1 if by > 0 else 0])
        s.recommend()
        self.assertEqual(s.plan(), "Play longest (recommended)")
        self.assertEqual(s["box"], [.1, .2, .3, .4])                    # your own place for the number stays

    def test_old_number_place_is_kept(self):
        settings.OLD_CONFIG.write_text('{"box": [0.1, 0.2, 0.3, 0.4]}')
        self.assertEqual(settings.load_settings()["box"], [.1, .2, .3, .4])

    def test_bets_never_go_over_the_plan(self):
        choice = {k: list(settings.OPTIONS[k][3]) for k in ("sides", "side_share", "dozen_share", "numbers_share", "zero_share", "row_share")}
        for values in itertools.product(*choice.values()):
            self.settings.update(zip(choice, values))
            sides, side, dozen, numbers, zero, row = values
            total = sides * side + dozen + numbers + zero + row
            for have in (1, 7, 60, 112, 999, 50_000):
                n, each, on_dozen, spots, on_number, on_zero, on_row = money.stakes(have, self.settings)
                bet = n * each + on_dozen + spots * on_number + on_zero + on_row
                self.assertLessEqual(bet, max(1, have * total // 100) if total else 0, (values, have))
                self.assertLessEqual(max(each, on_dozen, on_number, on_zero, on_row), 200)
                self.assertFalse((n and not sides) or (on_dozen and not dozen) or (spots and not numbers)
                                 or (on_zero and not zero) or (on_row and not row))
                self.assertTrue(bet or not total, (values, have))

    def test_plan_check_agrees_with_the_maths(self):
        self.settings.update(settings.PLANS["Play longest (recommended)"], zero_share=0)
        r = 19 / 18
        won, lost, spins, cost = money.plan_check(100, self.settings)
        self.assertAlmostEqual(won, (r ** 20 - 1) / (r ** 40 - 1), delta=.03)       # the exact answer
        self.assertAlmostEqual(cost, 1 / 37)
        self.settings.update(settings.PLANS["One big bet"])
        won, lost, spins, cost = money.plan_check(100, self.settings)
        self.assertAlmostEqual(won, 18 / 37, delta=.03)
        self.assertEqual(spins, 1)
        self.settings.update(sides=0)
        self.assertIsNone(money.plan_check(100, self.settings))

    def test_reset_deletes_everything(self):
        storage.Log("a").add("t", 8, None)
        log = storage.Log("b")
        log.add("t", None, self.picture)
        log.reset()
        self.assertEqual((self.saved(), log.pending()), ([], []))
        self.assertEqual([p for p in storage.SPINS.rglob("*") if p.is_file()], [storage.LOG_FILE])
        log.add("t", 7, None)
        self.assertEqual(self.saved(), [7])

    def test_last_result_uses_the_picks_shown_before_the_spin(self):
        learner = methods.Learner()
        learner.follow([5])                         # nothing was picked before the first spin
        self.assertIsNone(learner.result())
        shown = learner.sides, learner.dozen, learner.numbers, learner.row
        learner.follow([5, 22])
        self.assertEqual(learner.result(), (22, *shown))

    def test_points_add_up_until_the_streak_is_lost(self):
        learner = methods.Learner()
        points = np.zeros(len(methods.Learner.METHODS), int)
        for n in np.random.default_rng(1).integers(0, 37, 300).tolist():
            for m, (sides, dozen, numbers, row) in enumerate(learner.options):
                right = sum(side in methods.facts(n) for side in sides) + (n in numbers)
                right += (n in range(dozen * 12 + 1, dozen * 12 + 13)) + (n in range(row + 1, 37, 3))
                points[m] = points[m] + right if right >= methods.KEEP else 0       # 4 or more wrong: back to 0
            learner.learn(n)
            np.testing.assert_array_equal(learner.points, points)
            self.assertEqual(points[learner.best], points.max())                    # auto uses the one with the most points

    def test_ready_after_the_warm_up(self):
        learner = methods.Learner()
        learner.follow([7] * (methods.WARM_UP - 1))
        self.assertFalse(learner.ready())
        learner.follow([7] * methods.WARM_UP)
        self.assertTrue(learner.ready())

    def test_methods_that_are_off_are_never_used(self):
        off = ("hot", "due", "cold")
        learner = methods.Learner(off=off)
        for n in np.random.default_rng(1).integers(0, 37, 200).tolist():
            learner.learn(n)
            self.assertNotIn(learner.method, off)
            self.assertFalse({methods.Learner.METHODS[m] for m in learner.voters} & set(off))
        self.assertGreater(learner.bets[0], 0)                                      # but they keep their score
        self.assertEqual(methods.Learner(off=methods.Learner.METHODS).off, [])      # one always stays on

    def test_new_methods_do_what_they_say(self):
        learner = methods.Learner()
        learner.follow([7, 7, 7, 20, 27])                       # 27 = red, odd, 19-36, 3rd 12
        option = lambda name: learner.options[learner.METHODS.index(name)]
        self.assertEqual(len(learner.options), len(learner.METHODS))
        self.assertEqual(option("repeat last")[:2], (["red", "odd", "19-36"], 2))
        self.assertEqual(option("repeat last")[3], 2)          # 27 is in the row that ends with 36
        self.assertEqual(option("opposite last")[0], ["black", "even", "1-18"])
        self.assertEqual((option("all mid")[1], set(option("all mid")[2]) <= set(range(13, 25))), (1, True))
        for sides, dozen, numbers, row in learner.options:
            self.assertEqual((len(sides), dozen in (0, 1, 2), row in (0, 1, 2), len(set(numbers))), (3, True, True, 12))
        for n in range(37):                                     # every result works, zero included
            learner.learn(n)

    def test_last_spin_follows_the_chosen_method(self):
        learner = methods.Learner()
        learner.follow([5, 9, 30, 22, 8])
        before, auto = learner.options, learner.best
        learner.follow([5, 9, 30, 22, 8, 17])
        for m in range(len(learner.METHODS)):
            learner.use(m)
            self.assertEqual(learner.result(), (17, *before[m]))
        learner.use(None)
        self.assertEqual(learner.result(), (17, *before[auto]))

    def test_percentages_go_on_after_reopening(self):
        spins = np.random.default_rng(3).integers(0, 37, 60).tolist()
        first = methods.Learner(record=storage.load_record())                 # no file yet
        first.follow(spins[:40])
        storage.save_record(first.new_record())
        second = methods.Learner(record=storage.load_record())
        self.assertEqual((second.spins(), second.ready()), (40, True))
        self.assertEqual((second.best, list(second.points)), (first.leading(), list(first.points)))     # starts from the best one
        np.testing.assert_array_equal(second.rates(), first.rates())
        second.follow(spins[40:])
        alone = methods.Learner()
        alone.follow(spins[40:])
        np.testing.assert_array_equal(second.wins, first.wins + alone.wins)
        self.assertEqual(second.bets[0], 4 * (39 + 19))
        second.follow(spins[40:50])                                 # a correction doesn't lose or double the old record
        self.assertEqual(second.bets[0], 4 * (39 + 9))
        storage.RECORD_FILE.write_text("broken")
        self.assertEqual(storage.load_record()["spins"], 0)

    def test_tied_numbers_change_after_every_spin(self):
        learner, cold = methods.Learner(), methods.Learner.METHODS.index("cold")
        learner.follow([5, 9, 30, 22])
        before = learner.options[cold][2]
        learner.learn(17)
        after = learner.options[cold][2]
        self.assertGreater(len(set(after) - set(before)), 3)
        self.assertFalse(set(after) & {5, 9, 30, 22, 17})          # still only numbers that never came up
        self.assertNotEqual(sorted(after), sorted(set(range(37)) - {5, 9, 30, 22, 17})[:12])

    def test_player_can_choose_the_method(self):
        spins = [5, 9, 30, 22, 8, 17, 31, 0, 14, 3]
        learner = methods.Learner()
        learner.follow(spins)
        for m, name in enumerate(methods.Learner.METHODS):
            learner.use(m)
            self.assertEqual((learner.method, learner.sides), (name, learner.options[m][0]))
        learner.use(methods.Learner.METHODS.index("recent"))
        shown = learner.sides, learner.dozen, learner.numbers, learner.row
        learner.follow(spins + [12])
        self.assertEqual((learner.method, learner.result()), ("recent", (12, *shown)))
        learner.follow([1, 2])                      # an old spin was corrected: the choice stays
        self.assertEqual(learner.method, "recent")
        learner.use(None)
        self.assertEqual(learner.method, methods.Learner.METHODS[learner.best])

    def test_guide_never_risks_too_much(self):
        self.assertEqual(money.stakes(0, self.settings)[0], 0)
        self.assertEqual(money.stakes(12, self.settings), (1, 1, 0, 0, 1, 0, 0))          # few chips: a single 1k bet
        self.assertEqual(money.stakes(100, self.settings), (3, 1, 1, 2, 1, 1, 0))
        self.assertEqual(money.stakes(1200, self.settings), (3, 12, 12, 15, 1, 12, 0))
        self.assertEqual(money.stakes(1_000_000, self.settings), (3, 200, 200, 15, 200, 200, 0))   # never over the table limit
        for have in range(1, 5000):
            total = money.total(money.stakes(have, self.settings))
            self.assertTrue(1 <= total <= max(1, have * .07), (have, total))

    def test_every_method_is_explained(self):
        self.assertEqual(len(methods.Learner.ABOUT), len(methods.Learner.METHODS))

    def test_wallet(self):
        w = money.Wallet(self.settings)
        for t, total in ((0, 50), (5, 45), (6, 50), (9, 40)):          # bets 5, cancels, bets 10
            w.update(t, total)
        self.assertEqual((w.have, w.last_spin(), w.session()), (40, None, 0))
        w.spin()
        w.update(40, 40)                                               # lost
        self.assertEqual((w.last_spin(), w.session()), (-10, -10))
        w.update(45, 35)                                               # bets 5
        w.spin()
        w.update(80, 35)
        w.update(82, 45)                                               # won: paid two seconds later
        self.assertEqual((w.last_spin(), w.session()), (5, -5))
        w.update(95, 145)                                              # bought 100
        self.assertEqual((w.have, w.last_spin(), w.session()), (145, 5, -5))

    def test_reads_chip_counts(self):
        """Draws the row with every digit, small like in the game, on wood of changing brightness."""
        reader = vision.ChipReader(vision.Reader().originals)
        digits = dict(reader.known)
        rng = np.random.default_rng(2)
        for chosen in range(6):                                        # which button is selected
            for counts in ((0, 0, 0, 0, 0), (7, 1, 0, 0, 0), (12, 3, 4, 0, 1), (90, 28, 6, 5, 10), (134, 9, 8, 77, 2)):
                frame = np.full((1080, 1920, 3), (84, 130, 176), np.uint8)
                self.assertIsNone(reader.read(frame))                  # no row on the screen
                for i, (x, y, w, h) in enumerate((vision.EYE, *vision.CHIP_BOXES)):
                    number = counts[i - 1] if i else 0
                    ink, paper = ((20, 40, 30), (50, 251, 197)) if i == chosen else ((235,) * 3, (38, 53, 69))
                    if number or i == chosen:
                        frame[y:y + h, x:x + w] = paper
                    if i and (number or i == chosen):
                        pictures = [digits[d][:, digits[d].max(axis=0) > 0] for d in str(number)]
                        pictures = [cv2.resize(p, (max(3, round(p.shape[1] * 17 / 64)), 17), interpolation=cv2.INTER_AREA)
                                    for p in pictures]
                        at = x + 78 - sum(p.shape[1] + 2 for p in pictures) // 2
                        for p in pictures:
                            area = frame[y + 21:y + 38, at:at + p.shape[1]]
                            area[:] = area + (np.array(ink) - area.astype(float)) * p[..., None] / 255
                            at += p.shape[1] + 2
                frame = np.clip(frame + rng.normal(0, 3, frame.shape), 0, 255).astype(np.uint8)
                want = sum(n * v for n, v in zip(counts, vision.CHIP_VALUES))
                self.assertEqual(reader.read(frame), want, (chosen, counts))


if __name__ == "__main__":
    unittest.main()
