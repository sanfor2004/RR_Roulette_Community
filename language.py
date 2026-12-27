"""The languages of the app. Every text is written in English in the code; languages/<code>.json has the translations.

Table labels (RED, ODD, 1-18, 1st 12...) and numbers stay the same in every language, like on the game's table.
"""
import json
import locale
import sys

from settings import HERE, LANGUAGES

FOLDER = HERE / "languages"
now = {"code": "en", "texts": {}}


def windows_language():
    """The language of Windows, or English if the app doesn't have it."""
    try:
        if sys.platform == "win32":
            import ctypes
            name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "en")
        else:
            name = locale.getlocale()[0] or "en"
    except (OSError, ValueError, AttributeError):
        return "en"
    return name[:2].lower() if name[:2].lower() in LANGUAGES else "en"


def use(code):
    """Change the language. "auto" = the language of Windows."""
    code = windows_language() if code == "auto" else code
    try:
        texts = {} if code == "en" else json.loads((FOLDER / f"{code}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        code, texts = "en", {}                  # a missing or damaged file: English still works
    now.update(code=code, texts=texts)


def t(english, **values):
    """This text in the chosen language, with the values filled in."""
    text = now["texts"].get(english, english)
    try:
        return text.format(**values) if values else text
    except (KeyError, IndexError, ValueError):  # a mistake in the translation
        return english.format(**values)


def right_to_left():
    return now["code"] == "ar"


def amount(k):
    """12 -> 12k. Inside an Arabic sentence a Latin k would put the words in the wrong order."""
    return f"{k}\u0643" if right_to_left() else f"{k}k"
