"""Every option of the app. The settings window is built from this list, and saves to settings.json."""
import json
import os
import sys
from pathlib import Path

TITLE = "Sanfor RR Roulette"
EDITION = "Community"
VERSION = "0.1"      # the build and the output folder use it too
HERE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent      # the exe keeps its files beside itself
DIGITS, SPINS = HERE / "digits", HERE / "spins"
SETTINGS_FILE, OLD_CONFIG = HERE / "settings.json", HERE / "config.json"

LANGUAGES = {"en": "English", "ru": "\u0420\u0443\u0441\u0441\u043a\u0438\u0439", "es": "Espa\u00f1ol", "pt": "Portugu\u00eas (BR)",
             "de": "Deutsch", "fr": "Fran\u00e7ais", "ar": "\u0627\u0644\u0639\u0631\u0628\u064a\u0629"}
ON_OFF = {True: "on", False: "off"}


def percent(*values, zero="0%"):
    return {v: f"{v}%" if v else zero for v in values}


# key: (tab, name, what it does, {value: how it is shown}, recommended value)
OPTIONS = {
    "sides": ("Betting", "Sides to bet on", "Colour, odd/even, low/high. More sides = more chips lost to the house",
              {0: "none", 1: "1", 2: "2", 3: "3"}, 1),
    "side_share": ("Betting", "Chips on each side", "Share of your chips. Small bets keep you in the game longer",
                   percent(1, 2, 3, 5, 10, 20), 1),
    "dozen_share": ("Betting", "Chips on the dozen", "Wins 32% of the time and pays 2 to 1",
                    percent(0, 1, 2, 3, 5, 10, zero="skip"), 0),
    "row_share": ("Betting", "Chips on the row", "One of the three 2 to 1 boxes. Wins 32% of the time and pays 2 to 1",
                  percent(0, 1, 2, 3, 5, 10, zero="skip"), 0),
    "numbers_share": ("Betting", "Chips on the numbers", "Split over the numbers. The bet wins when one of them comes",
                      percent(0, 1, 2, 3, 5, 10, zero="skip"), 0),
    "numbers_count": ("Betting", "How many numbers", "More numbers win more often, but each win is smaller",
                      {n: str(n) for n in (6, 9, 12, 15, 18, 24, 30, 35)}, 15),
    "zero_share": ("Betting", "Chips on 0, every spin", "A fixed bet, whatever the method picks. Pays 35 to 1, hits 2.7% of the time",
                   percent(0, 1, 2, 3, 5, zero="skip"), 0),
    "bet_style": ("Betting", "How the bet moves", "Same is best. Paroli: double after a win. D'Alembert: one more after a loss",
                  {"same": "same bet", "share": "share of chips", "paroli": "Paroli", "dalembert": "D'Alembert"}, "same"),
    "loss_limit": ("Betting", "Stop when you lose", "The guide then says STOP and shows no more bets",
                   percent(0, 5, 10, 15, 20, 30, 50, zero="never"), 20),
    "win_goal": ("Betting", "Leave when you win", "The guide then says it's time to leave",
                 percent(0, 5, 10, 15, 20, 30, 50, 100, zero="never"), 20),
    "break_after": ("Betting", "Remind me to take a break", "Tired players break their own rules",
                    {0: "never", 15: "15 min", 30: "30 min", 45: "45 min", 60: "60 min"}, 30),
    "language": ("Window", "Language", "Table labels and numbers stay in English, like in the game",
                 {"auto": "same as Windows", **LANGUAGES}, "auto"),
    "place": ("Window", "Place on the screen", "Bottom left keeps the game's key hints and chips free",
              {"bottom left": "bottom left", "bottom right": "bottom right", "top left": "top left", "top right": "top right"},
              "bottom left"),
    "opacity": ("Window", "How solid it is", "Lower lets you see the game through it",
                percent(50, 60, 70, 75, 80, 85, 90, 95, 100), 85),
    "guide": ("Window", "Betting guide", "The strip beside the window: how much to bet and when to stop", ON_OFF, True),
    "table": ("Window", "Mark the picks on the table", "Blue circle = one bet on 2 numbers, red circle = on 4",
              {"off": "off", "numbers": "numbers", "between 2": "between 2", "corners of 4": "corners of 4", "2 and 4": "2 and 4"}, "2 and 4"),
    "table_sides": ("Window", "Mark the sides on the table", "A frame around every pick. An amount means it is in your plan", ON_OFF, True),
    "table_opacity": ("Window", "How solid the marks are", "Lower makes the lines on the table lighter",
                      percent(30, 40, 50, 60, 70, 80, 90, 100), 100),
    "screen": ("Reading", "Screen with the game", "Only matters if you have more than one monitor",
               {1: "1", 2: "2", 3: "3", 4: "4"}, 1),
    "chips": ("Reading", "Read my chips", "Needed for exact bet sizes, the loss limit and the win goal", ON_OFF, True),
}
# how the app bets until you change it
START = {"sides": 3, "dozen_share": 1, "numbers_share": 2, "zero_share": 1, "bet_style": "share"}
PLANS = {
    "Play longest (recommended)": {"sides": 1, "side_share": 1, "dozen_share": 0, "row_share": 0, "numbers_share": 0, "bet_style": "same"},
    "Like a pro": {"sides": 1, "side_share": 2, "dozen_share": 0, "row_share": 0, "numbers_share": 0, "zero_share": 0, "bet_style": "same"},
    "Balanced": {"sides": 3, "side_share": 1, "dozen_share": 1, "row_share": 0, "numbers_share": 2, "bet_style": "share"},
    "One big bet": {"sides": 1, "side_share": 20, "dozen_share": 0, "row_share": 0, "numbers_share": 0, "loss_limit": 20, "win_goal": 20},
}


class Settings(dict):
    """settings["opacity"] and so on. Anything missing or wrong in the file gets its normal value."""

    def __init__(self, saved=None):
        saved = saved if isinstance(saved, dict) else {}
        super().__init__({key: START.get(key, option[4]) for key, option in OPTIONS.items()})
        for key, option in OPTIONS.items():
            value = saved.get(key)
            if any(value == choice and type(value) is type(choice) for choice in option[3]):
                self[key] = value
        off = saved.get("methods_off")
        self["methods_off"] = [m for m in off if isinstance(m, str)] if isinstance(off, list) else []      # hidden from the list
        self["box"] = self.good_box(saved.get("box"))       # where the number shows. None = the normal place

    @staticmethod
    def good_box(box):
        ok = (isinstance(box, list) and len(box) == 4 and all(type(v) in (int, float) and 0 <= v <= 1 for v in box)
              and box[2] > 0 and box[3] > 0)
        return box if ok else None

    def step(self, key, by):
        """The next or previous choice. Stays at the ends."""
        choices = list(OPTIONS[key][3])
        self[key] = choices[min(len(choices) - 1, max(0, choices.index(self[key]) + by))]

    def shown(self, key):
        return OPTIONS[key][3][self[key]]

    def recommend(self):
        self.update({key: option[4] for key, option in OPTIONS.items() if key not in ("screen", "language")})

    def plan(self):
        """The name of the ready-made plan these settings match, or None."""
        return next((name for name, plan in PLANS.items() if all(self[k] == v for k, v in plan.items())), None)

    def save(self):
        """False if Windows blocks the file. The settings still work until the app closes."""
        temp = SETTINGS_FILE.with_suffix(".tmp")
        try:
            temp.write_text(json.dumps(self, indent=1), encoding="utf-8")
            os.replace(temp, SETTINGS_FILE)
            return True
        except OSError:
            return False


def load_settings():
    for path in (SETTINGS_FILE, OLD_CONFIG):                # the old file only knew the box
        try:
            return Settings(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return Settings()
