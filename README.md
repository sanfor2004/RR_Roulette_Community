# Sanfor RR Roulette

Reads the winning number in ROB RUN roulette with OpenCV and logs every spin in a side window.
It only looks at images. It never clicks or touches the game's memory.

## Start
Double-click `start.bat`. The first time, it installs what is needed. Then open the roulette in the game: the app reads the live screen.
There are no commands: everything is in the window.

If it can't read a number, it shows you the picture and asks. Type the number and press Enter (or press "It isn't a number").
White shapes that look nothing like a digit are ignored.

## Settings (the gear button)
Every option has a short explanation and a recommended value. Changes work at once and are saved in `settings.json`.
- **Betting:** three ready-made plans, how much to put on each kind of bet, the loss limit, the win goal and a break reminder.
  "What to expect" plays your plan 4000 times and shows how often it reaches the goal before the loss limit.
- **Window:** the language, which corner it sits in, how solid it is, and the betting guide on or off.
- **Reading:** which monitor, reading your chips on or off, and the place of the winning number.
- **My spins:** click a spin to correct or delete it, save all spins as a table (CSV), or add older spins from `spins/backup`.
- **Statistics:** totals, the bias check, and what every method would have won or lost on your last 500 spins.
- **Patterns:** eight checks on all saved spins (from 100 spins on): a number, a side or a part of the wheel that comes up too often, fixed
  jumps around the wheel, and colours, dozens or numbers that repeat too often or too rarely. Each is compared with 4000 random wheels.
- **Simulator:** type how much money you start with and how many of your last spins to play (1 to 500), and choose a method from
  the list. It uses the picks each method had at that time and the bet sizes of your plan, and shows the bet, the result and
  your money after every spin. The list shows what every method would have won or lost.
- **Win calculator:** type your bet and a number (like 0) and see what every bet wins, gives back, and does with that number. The rules
  of the game are under it.
- **Pro guide:** what every bet pays, and the rules good players follow.

**Every spin is kept** in `spins/spins.json` until you press Reset. The list in the window starts empty each time you open it, but
the bias check and the statistics use all of them.
A damaged file is renamed to `spins.damaged_...json`, never deleted.

**The methods keep their percentages:** `spins/methods.json` remembers how often each one was right. The app starts from the best
one and updates the percentages after every spin. Reset clears them.

Only one window can be open at a time, so two can't overwrite each other's spins.
If another program blocks `spins.json`, the window says so, keeps your spins and tries again every 2 seconds.

**Reset** (top bar, click twice) permanently deletes all past spins: the list, the "Spins read" total and every method's percentage.
It also clears the picks and chip results. There is no backup.
Your settings stay.
It then waits for the next result and saves from there.

## Languages
English, Russian, Spanish (Spain), Portuguese (Brazil), German, French and Arabic. The app starts in the language of Windows; change it
in Settings, Window. Table labels (RED, ODD, 1st 12) and numbers stay in English, like on the game's table.

To correct a translation, edit the text on the right side in `languages/<code>.json` and open the app again. Keep the parts in
`{braces}`. Keep the text about as long as the
English one, so it fits.

## The "Next spin" box
Each line is a different kind of bet. The percentage on the right is its real chance to win.

- **Sides, 49%:** a colour, odd/even and low/high. Each one is a separate bet with a 49% chance.
- **Dozen, 32%:** the lit one is the pick. 1st 12 = 1 to 12, 2nd 12 = 13 to 24, 3rd 12 = 25 to 36. A hit pays 2 to 1.
- **Numbers, 32%:** 12 single numbers, lowest first. Each one has a 2.7% chance, so one of the 12 hits on about 32% of spins.
  Betting 1k on each costs 12k: a hit wins 24k, a miss loses 12k. That is the same as betting 12k on a dozen.
  When more than 12 numbers are equally good for a method, it draws among them at random after every spin.

**Spins read** counts all spins behind the percentages, from earlier too. The bar is green from 6 spins on.
The picks show from the first spin after opening, because most methods need a last number.

The picks change after every spin. There are 18 methods:
- **balance**: sides that are furthest below their normal 48.6%
- **hot**: numbers that came up most overall
- **recent**: numbers that came up most in the last 20 spins
- **due**: numbers that haven't come up for longest
- **after colour**: what usually came after the last colour
- **wheel area**: numbers close to the last five results on the wheel
- **last 10**: numbers that came up most in the last 10 spins
- **cold**: numbers that came up least overall
- **one hit**: numbers that came up exactly once
- **last digit**: endings that came up most (7, 17 and 27 share one)
- **repeat last** / **opposite last**: the same sides and dozen as the last result, or the other ones
- **after dozen**: what usually came after the last dozen
- **after 2 colours**: what usually came after the last two colours
- **neighbours** / **across wheel**: numbers next to the last result on the wheel, or on the far side
- **random**: picks by pure chance, to compare the others with
- **all together**: the bets most of the other methods agree on

Martingale, Fibonacci and similar systems aren't here: they set how much to bet, not what to bet on.

**Choosing the method:** click the blue button under the bar. A list opens on the right with every method and how often it was
right over all spins read, the highest first. Click one to use it; the picks change at once and it stays until you choose another. On **auto**
the app uses the highest one. On **trend** it uses the one that is climbing the most, but isn't on top: right more often in the last 5 spins than in
the 5 before them. The + and − numbers in the list show that change, from 6 spins on. The ± shows how far a percentage can be off by luck: 40.3% ±9 means
about 31% to 49%. When two methods overlap, neither is really better. It gets smaller with more spins. After a Reset, trend is the same as auto for the first 5 spins.
It starts on auto every time you open it.

The percentage counts four bets per spin (colour, odd/even, low/high, dozen). Pure luck gives 45%, and a higher percentage so far
doesn't mean the method will do better next.
With 18 methods, one is nearly always well above 45% by luck alone. The line above the bar says "all still luck" until a method is
further ahead than luck can reasonably explain.

**Last spin** shows the result, and a box for each pick you had for it: light green = right, light red = wrong. NUMBER is green if one of the 12
numbers hit. It is only about that one spin; there is no total.
When you choose another method, the boxes change to what that method had picked for the last spin. On auto they show the picks auto had.

On a random wheel no method can beat the normal odds (48.6%, and 32.4% for a dozen or 12 numbers), so this is not a prediction.
The bias check needs 185 spins (all live sessions together), and says if your log looks unusual.

## The "Your chips" box
It reads the row of chips at the bottom of the game (1k, 5k, 25k, 50k, 100k), which only shows while you can bet.
- **You have:** the chips in the row now. Chips on the table aren't in it.
- **Last spin:** what the last spin won or lost. It appears when the next betting round starts.
- **Since opening:** the total since you opened the window or pressed Reset.

Chips you buy more than 8 seconds into a round don't count as a win. Changing chips back into money does look like a loss.
It needs a 16:9 screen. If a count can't be read, the last values stay.

## The betting guide
The strip to the right of the window says what the method does and how much to put on each kind of bet, worked out from the chips
you had at the start of the round:
- The shares come from your plan in the settings. "Balanced" is 1% on each side, 1% on the dozen and 2% on the numbers.
- **0** is a fixed bet that you can turn on in the settings: the same every spin, whatever the method picks. It pays 35 to 1.
- The smallest chip is 1k. With few chips it tells you to make fewer bets, never bigger ones.
- It never says to bet more after a loss, or more than the table's 200k per spot.
- **Stop / goal:** at your loss limit it says STOP, and at your win goal it says it's time to leave. Changing chips back into money
  looks like a loss.

Small bets make your chips last longer. They can't make you win: every one of these bets loses 2.7% on average.

## If it finds no spins
The number's position is preset for a 16:9 screen. For another shape, open Settings, Reading, and press "Set the place" about
5 seconds before the wheel shows the number. Then drag a box around the dark diamond, from corner to corner.

## How it works
1. Cut out the diamond above the wheel, where the winning number appears for about 2 seconds.
2. Keep only the white pixels, and split them into digits.
3. Compare each digit with the saved pictures in `digits/` (template matching).
4. The same reading 3 times in a row counts as one spin.

## The code
| File | What it does |
|---|---|
| `rr_roulette.py` | starts the app |
| `vision.py` | reads the winning number and your chips from the screen |
| `methods.py` | the 18 methods and the luck checks |
| `patterns.py` | the pattern check |
| `money.py` | bet sizes, limits, and the plan check |
| `storage.py` | the saved spins |
| `settings.py` | the list of options |
| `window.py`, `settings_window.py` | the two windows |
| `language.py`, `languages/` | the translations |

## Good to know
- ROB RUN uses Easy Anti-Cheat, and there is no clear rule on screen readers. So using this app
  has some ban risk.
- Past spins don't predict the next one. Every bet has a 2.7% house edge.
