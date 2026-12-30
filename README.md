![Sanfor RR Roulette: the app window over the game's table](docs/images/cover.png)

<img src="docs/images/logo.png" alt="The logo: a roulette wheel with the ball in the top pocket" width="96">

# Sanfor RR Roulette Community

A Windows desktop app that reads the roulette table in the game ROB RUN from the screen, logs every spin and shows the real odds of each bet.
It is a small computer vision project in plain Python: OpenCV, NumPy and Tkinter, with no machine learning and no game files.
This is the Community edition: free and open source.

**This is luck. The app is a pro guide, not a hack and not a cheat.**

- **A guide:** it shows the real chance of every bet, works out bet sizes from your chips, and tells you when to stop.
- **For players who know the game:** it helps you play with a plan, keep to your limits and see what each betting system really does.
- **Based on books:** the guide and the betting systems come from reading about roulette and gambling maths. [The list is here](best_roulette.md).
- **Honest about the odds:** nobody can predict the next number. Every bet loses 2.7% on average, and no method changes that. The 11 methods
  only choose where to bet, and the app checks all of them against pure luck.

**Start here**

- [Download for Windows](https://github.com/sanfor2004/RR_Roulette_Community/releases/latest) (no Python needed)
- [Player guide](docs/guide.md): every button, setting and tab
- [Books, maths and betting systems](best_roulette.md)

> [!WARNING]
> ROB RUN uses Easy Anti-Cheat, and there is no clear rule on screen readers. The app only takes pictures of the screen: it never clicks,
> types or touches the game's memory. There is still some risk of a ban, and you use it at your own risk.

## Run it from the code

You need Windows and Python 3.12 or newer.

```powershell
git clone https://github.com/sanfor2004/RR_Roulette_Community.git
cd RR_Roulette_Community
python -m pip install -r requirements.txt
python rr_roulette.py
```

Or double-click `start.bat`. Reading your chips and drawing on the table need a 16:9 screen.

## What it does

![Picks marked on the game's table](docs/images/table.jpg)

- Reads the winning number and your chips from the screen
- Marks the picks on the game's own table, in a window that clicks go through
- Works out bet sizes, with a loss limit and a win goal
- Tests the saved spins for bias and patterns, against 4,000 random wheels
- Simulates betting plans, including Martingale, Paroli and D'Alembert
- Speaks 7 languages, Arabic included

## How the reading works

1. `mss` takes a picture of the screen, and `vision.py` cuts out the diamond above the wheel.
2. A mask keeps only the white pixels, and they are split into digits.
3. Each digit is compared with the saved pictures in `digits/` (template matching).
4. The same reading 3 times in a row counts as one spin.

A thread reads the screen. The Tkinter window takes the new spins from it, saves them, and asks the player if a number can't be read.

## The code

| File | What it does |
|---|---|
| `rr_roulette.py` | starts the app |
| `vision.py` | reads the winning number and the chips |
| `methods.py` | the 11 methods, their points, and the check against luck |
| `patterns.py` | eight pattern checks on all saved spins |
| `money.py` | bet sizes, limits, and the plan and goal simulations |
| `table.py` | the marks on the game's table |
| `storage.py` | the saved spins |
| `settings.py` | the list of options; the settings window is built from it |
| `window.py`, `settings_window.py` | the two windows |
| `language.py`, `languages/` | the translations |

Your spins and settings stay on your PC, in `spins/` and `settings.json`. Git ignores both.

## Change something

- **Add an option:** add one line to `OPTIONS` in `settings.py`. It appears in the settings window by itself.
- **Add a method:** add its name to `METHODS` and a short text to `ABOUT` in `methods.py`, then its picks in `learn()`, in the same order.
- **Fix a translation:** edit the right side in `languages/<code>.json`. Keep the parts in `{braces}`.
- **Add a language:** copy one of those files, and add its code to `LANGUAGES` in `settings.py`.

## Tests

```powershell
python test_rr_roulette.py    # reading, methods, money, saving
python test_language.py       # every text has a translation
python test_table.py          # the marks on the table
python test_window.py         # opens the real window for a moment
```

They use a temporary folder, never your real spins. `test_window.py` also checks that every text fits, so run it on Windows.

## Build the exe

```powershell
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --icon icon.ico --distpath output/0.1 --name "Sanfor RR Roulette" rr_roulette.py
Copy-Item digits, languages, icon.ico -Destination "output/0.1/Sanfor RR Roulette" -Recurse
```

Each version has its own folder in `output/`, which git ignores. The version number is `VERSION` in `settings.py`.

GitHub does the same for every version tag, like `v0.1`: it runs the tests, builds the exe and adds the zip to a new release.

## Contributing

Issues and pull requests are welcome. Please run the tests first, and add one for anything new.
Changes that click, type, or read the game's memory won't be accepted.

## License

[MIT](LICENSE). Made by [Sanfor](https://sanfor2004.com).

This is a fan project. It isn't connected to the makers of ROB RUN, and the game's name and pictures belong to them.
The game uses virtual money.
