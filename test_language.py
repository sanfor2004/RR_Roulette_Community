"""Run with: python test_language.py     Checks that every text of the app has a translation in every language."""
import ast
import re
import unittest
from unittest import mock

import language
import money
import settings
import settings_window
from language import amount, t
from methods import Learner


def literals():
    """Every piece of text in the code. A translation of anything else is left over from an older version."""
    code = [p.read_text(encoding="utf-8") for p in settings.HERE.glob("*.py") if not p.name.startswith("test_")]
    return {part.value for source in code for part in ast.walk(ast.parse(source)) if isinstance(part, ast.Constant) and isinstance(part.value, str)}


def texts():
    """Every English text the app can show: the ones inside t("..."), and the lists."""
    found = {"Can't see the screen, trying again", "auto"}
    for path in settings.HERE.glob("*.py"):
        if path.name.startswith("test_"):
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and node.args and getattr(node.func, "id", getattr(node.func, "attr", "")) in ("t", "fix"):
                for part in ast.walk(node.args[-1] if getattr(node.func, "attr", "") == "fix" else node.args[0]):
                    if isinstance(part, ast.Constant) and isinstance(part.value, str) and len(part.value) > 1:
                        found.add(part.value)
    found |= {"You have", "Last spin", "Since opening", *Learner.METHODS, *Learner.ABOUT, *settings.PLANS, *settings_window.SettingsWindow.TABS}
    found |= {"Spins read: {n} / one may beat luck", "Spins read: {n} / all still luck", "Spins read: {n}",
              "Method: {name}", "Method: {name} {rate}", "Method: {name} {rate} (auto)"}
    found |= {"Only change it if spins aren't found", "Press the button about 5 seconds before the wheel shows the number",
              "Then drag a box on the picture, around the dark diamond above the wheel"}
    found |= {*settings_window.GAME, *money.SYSTEMS, *money.SYSTEMS.values(), "strong", "unusual"}
    for words in settings_window.RULES:
        found |= set(words)
    for key, (_, name, why, choices, _) in settings.OPTIONS.items():
        found |= {name, why}
        found |= {c for c in choices.values() if re.search("[a-z]", c) and c not in settings.LANGUAGES.values()}
    return found


class Test(unittest.TestCase):
    def tearDown(self):
        language.use("en")

    def test_every_text_is_translated(self):
        wanted = texts()
        for code in settings.LANGUAGES:
            if code == "en":
                continue
            language.use(code)
            self.assertEqual(language.now["code"], code)
            have = language.now["texts"]
            self.assertEqual((wanted - have.keys(), have.keys() - wanted - literals()), (set(), set()), code)
            for english, text in have.items():
                blanks = lambda s: sorted(re.findall(r"{\w+}", s))
                self.assertEqual(blanks(english), blanks(text), (code, english))
                self.assertTrue(text.strip(), (code, english))

    def test_arabic_keeps_its_order(self):
        """Windows draws a line from left to right unless all of it is Arabic, so no Latin letters, and an Arabic start and end."""
        language.use("ar")
        for english, text in language.now["texts"].items():
            if text in ("{side} {n}", "{n}"):       # only numbers and table labels
                continue
            for line in text.split("\n"):
                self.assertNotRegex(re.sub(r"{\w+}", "", line), "[A-Za-z]", english)
                self.assertRegex(line, "^[\u0621-\u064a]", english)
                self.assertRegex(line, "([\u0621-\u064a\u061f0-9]|{(n|need|low|high|name|h)})$", english)
        self.assertNotRegex(amount(12), "[A-Za-z]")

    def test_problems_fall_back_to_english(self):
        with mock.patch.dict(language.now["texts"], {"Total {n}": "Oops {x}"}):
            self.assertEqual(t("Total {n}", n=3), "Total 3")
        language.use("xx")                          # no such file
        self.assertEqual((language.now["code"], t("Reset")), ("en", "Reset"))
        with mock.patch.object(language.locale, "getlocale", return_value=("pt_BR", "x")), mock.patch.object(language.sys, "platform", "linux"):
            language.use("auto")
        self.assertEqual(language.now["code"], "pt")


if __name__ == "__main__":
    unittest.main()
