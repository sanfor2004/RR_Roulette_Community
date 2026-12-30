# Player guide

How to use every part of Sanfor RR Roulette Community. For the code, see the [README](../README.md).

Reads the winning number in ROB RUN roulette with OpenCV and logs every spin in a side window.
It only looks at images. It never clicks or touches the game's memory.

## Start
- **The exe:** unzip the folder and open `Sanfor RR Roulette.exe`. Your spins and settings are saved in the same folder.
- **From the code:** double-click `start.bat`. The first time, it installs what is needed.

Then open the roulette in the game: the app reads the live screen. There are no commands: everything is in the window.

If it can't read a number, it shows you the picture and asks. Type the number and press Enter (or press "It isn't a number").
White shapes that look nothing like a digit are ignored.

## Settings (the gear button)
Every option has a short explanation and a recommended value. Changes work at once and are saved in `settings.json`.
- **Betting:** four ready-made plans, how much to put on each kind of bet, the loss limit, the win goal and a break reminder (each can be "never").
  "What to expect" plays your plan 4000 times and shows how often it reaches the goal before the loss limit.
- **Window:** the language, which corner it sits in, how solid it is, and the betting guide on or off.
  "Mark the picks on the table" puts a ring around every pick on the game's own table. Where picks touch, small circles show
  spots for one bet: blue = on the line between 2 numbers (17 to 1), red = on a corner of 4 (8 to 1). For 25 and 28 the red one is the
  corner with 26 and 29. Both show different ways to bet the same picks, so use one of them. The setting shows either or both.
  "Mark the sides on the table" frames the chosen colour, odd/even, low/high, dozen and row. Every pick has one. If it
  has no amount, your plan puts no chips on it (or your chips can't be read).
  "How solid the marks are" makes all these lines lighter or stronger.
  When your chips are read, every mark that is in your plan shows how much to bet on it. A number, and a circle that covers it, are two
  ways to make the same bet, so use only one of them. Kinds of bets on "skip" have no amount.
  The marks hide while the wheel spins. At the loss
  limit or the goal they stay, with a message above the table and no amounts. Every click goes through them. This needs a 16:9 screen.
- **Methods:** a switch for every method. Only the ones that are on show in the list.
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
- **Goal:** type your chips, your goal and your first bet, and see how often six ways to bet get you there before every chip is gone: the same
  bet, Paroli, two dozens, D'Alembert, Martingale and the biggest bet the table takes. Each is played 4000 times. You can type 4700 or 4.7m.
  No system can do better than your chips divided by your goal. To play Paroli or D'Alembert, choose it in Betting, "How the bet moves".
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
- **Dozen, 32%:** the lit one is the pick. 1st = 1 to 12, 2nd = 13 to 24, 3rd = 25 to 36. A hit pays 2 to 1.
- **Row, 32%:** one of the three "2 to 1" boxes at the end of the table. 34 is the box beside the 34 (1, 4, 7 ... 34), 35 the one beside the 35
  and 36 the one beside the 36. A hit pays 2 to 1. The amount is in the settings, "Chips on the row", and starts on skip.
- **Numbers, 41%:** 15 single numbers, lowest first. One of the 15 hits on about 41% of spins.
  Betting 1k on each costs 15k: a hit wins 21k, a miss loses 15k. "How many numbers" in the settings goes from 6 to 35.
  More numbers win more often, but each win is smaller and each loss is bigger. The house takes 2.7% of the bet every time.
  When more numbers than that are equally good for a method, it draws among them at random after every spin.

**Spins read** counts all spins the methods were checked on, from earlier too. The bar is green from 6 spins on.
The picks show from the first spin after opening, because most methods need a last number.

The picks change after every spin. There are 11 methods:
- **hot**: numbers that came up most overall
- **recent**: numbers that came up most in the last 20 spins
- **due**: numbers that haven't come up for longest
- **wheel area**: numbers close to the last five results on the wheel
- **last 10**: numbers that came up most in the last 10 spins
- **cold**: numbers that came up least overall
- **repeat last** / **opposite last**: the same sides, dozen and row as the last result, or the other ones
- **all mid**: always the middle of the table, 13 to 24, and the 2nd 12
- **hot mix**: the average of hot, recent and last 10. In the first 10 spins after opening those three are the same, so it is close to hot
- **top average**: after every spin, the 3 methods with the highest percentage vote on the colour, odd/even, low/high, dozen, row and numbers.
  Between equal ones the points decide. It only uses methods that are on. While you use it, those three have orange names in the list

Martingale, Paroli and similar systems aren't methods: they set how much to bet, not what to bet on. The Goal tab compares them.

**Percentage and points:** every method makes 6 guesses for each spin: colour, odd/even, low/high, dozen, row and the single numbers.
The percentage says how many of the 6 were right on the last spin, so 3 of 6 is 50%. Every right guess is also one point. The points add up
during a winning streak: as long as at least 3 of the 6 are right. With 4 or more wrong the streak is lost and they go back to 0. They go on after you close the app.

**Choosing the method:** click the blue button under the bar. A list opens on the right with the points and the percentage of every method, the
most points first, with top average right under auto. Click one to use it; the picks change at once and it stays until you choose another. On **auto**
the app uses the one with the most points.
It starts on auto every time you open it.

**Turning methods off:** open Settings, Methods, and click a method to turn it on or off. Methods that are off disappear from the list,
the statistics and the simulator, and auto doesn't use them. They still keep their score, so nothing is lost when you turn
them on again. If you turn off the one you are using, the app goes to auto. One method always stays on.

Points show who had a good run, not who will be right next: every method has the same chance on every spin.
With 11 methods, one is nearly always far ahead by luck alone. The app also counts all bets on sides and dozens so far (luck gives 45%).
The line above the bar says "all still luck" until a method is further ahead there than luck can reasonably explain.

**Last spin** shows the result, and a box for each pick you had for it: light green = right, light red = wrong. NUMBER is green if one of the
numbers hit. It is only about that one spin; there is no total.
When you choose another method, the boxes change to what that method had picked for the last spin. On auto they show the picks auto had.

On a random wheel no method can beat the normal odds (48.6%, and 32.4% for a dozen, a row or 12 numbers), so this is not a prediction.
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
- **Paroli and D'Alembert:** also in "How the bet moves". The first bet is the one of your plan. Paroli doubles it after a win and starts again after
  3 wins in a row or a loss. D'Alembert adds one first bet after a loss and takes one off after a win. The app looks at what your chips really
  won or lost, so "Read my chips" must be on, and a spin without a bet changes nothing. No spot goes over 200k. They don't win more than the same bet.
- **How the bet moves:** "same bet" is flat betting, what good players do: the bet comes from the chips you started with and stays
  the same, win or lose. Only when half of them are gone it gets smaller. "Share of chips" follows your chips up and down.
- The shares come from your plan in the settings. "Like a pro" is 2% on one side, always the same. "Balanced" is 1% on each side, 1% on the dozen and 2% on the numbers.
- **0** is a fixed bet that you can turn on in the settings: the same every spin, whatever the method picks. It pays 35 to 1.
- The smallest chip is 1k. With few chips it tells you to make fewer bets, never bigger ones.
- It never says to bet more after a loss (only D'Alembert does, if you choose it), or more than the table's 200k per spot.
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

## Good to know
- ROB RUN uses Easy Anti-Cheat, and there is no clear rule on screen readers. So using this app
  has some ban risk.
- Past spins don't predict the next one. Every bet has a 2.7% house edge.
