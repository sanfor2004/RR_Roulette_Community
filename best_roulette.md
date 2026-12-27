# Best roulette books and techniques

For ROB RUN roulette: 37 numbers (0-36), 1k minimum chip, about 200k maximum per spot.

## The short answer

- **Nobody can predict the next number in ROB RUN.** Guides report that the server picks each result, and betting closes before the wheel spins.
- **Every bet loses 2.7% on average.** A betting system changes how your wins and losses are spread out, not the average.
- **To lose slowest:** make small, equal bets.
- **To double your chips once:** one single bet on red or black gives the best chance (48.6%).

## Books worth reading

| Book | Author | What it teaches | Useful in ROB RUN? |
|---|---|---|---|
| The Eudaemonic Pie (UK title: The Newtonian Casino), 1985 | Thomas Bass | True story of physics students who hid a computer in a shoe to predict real wheels | No, but the best read for a developer |
| The Mathematics of Gambling, 1984 | Edward Thorp | How timing the ball and wheel can give an edge | Only the maths |
| The Perfect Bet | Adam Kucharski | How maths and science are used in betting | Good for ideas |
| Beating the Wheel | Russell Barnhart | Finding worn, biased real wheels | Only the idea of testing for bias |
| The Theory of Gambling and Statistical Logic | Richard Epstein | Full probability theory of casino games | Yes, for the maths (advanced) |
| How to Gamble If You Must | Dubins and Savage | The best way to bet when the odds are against you | Yes, see "Bold play" (very advanced) |

Be careful with books that promise a "secret winning system" for a fair wheel. The maths below shows why they can't work.

## Techniques that beat real wheels

These worked on **physical** wheels. They used physics, not number patterns.

1. **Timing the ball.** Measure the speed of the ball and wheel, then predict which part of the wheel it lands in. In one study, a simple version picked the correct half in 13 of 22 spins, about +18% by the authors' calculation. That is a very small test.
2. **Biased wheels.** Record thousands of spins on one worn wheel and find numbers that hit too often.

**Why they don't work here:** timing needs bets placed after the ball is moving, and ROB RUN closes betting first. Bias comes from worn parts, and a server has none. Your spin log can still check for bias, but it needs thousands of spins, not dozens.

## Betting systems, tested with ROB RUN limits

100,000 simulated players each. Start with 500k, base bet 5k on red, up to 200 spins, 200k maximum bet.

| System | How it works | Ended ahead | Lost everything | Average result |
|---|---|---|---|---|
| Flat | Same bet every time | 33% | 0% | -27k |
| Paroli | Double after a win, reset after 3 wins | 36% | 0% | -46k |
| Fibonacci | Move up 1, 1, 2, 3, 5... after a loss, back two after a win | 62% | 32% | -60k |
| Martingale | Double after a loss | 48% | 44% | -73k |
| D'Alembert | Add 5k after a loss, take 5k off after a win | 41% | 53% | -125k |

**What this shows**
- Every system loses about 2.7% of the total money bet. The ones that bet more lose more.
- Fibonacci and Martingale win often, but about 1 player in 3 (Fibonacci) or more (Martingale) loses everything.
- With a 5k start, Martingale passes the 200k limit after 6 losses in a row. That happened to 84% of players within 200 spins.

## Bold play: the best chance to double

Goal: turn 100k into 200k, betting on red.

| Size of each bet | Chance to reach 200k before losing it all |
|---|---|
| 100k (one bet) | 48.6% |
| 25k | 44.6% |
| 10k | 36.8% |
| 5k | 25.3% |
| 1k | 0.5% |

Each extra spin gives the house another chance to take its 2.7%.

## Myths

- **"Red is due after 5 blacks."** No. In millions of simulated spins, red came next 48.6% of the time, the same as always.
- **"Bet the hot number."** No. The most common number of the last 100 spins hit 2.7% of the time, the same as any other.
- **"Cover more numbers to be safe."** You win more often but win less each time. The average loss is still 2.7%.

## Simple plan for a beginner

1. Decide how many chips you can lose before you start. Stop there.
2. Bet 1-2% of your chips each time, on red/black, odd/even or low/high.
3. Never raise your bet to win back a loss.
4. Set a win goal, and leave when you reach it.

This doesn't beat the house. It keeps you playing longer and avoids losing everything.

## Sources

- Small and Tse, Predicting the outcome of roulette: https://arxiv.org/pdf/1204.6412
- Thorp, The Mathematics of Gambling, chapter 4: https://gwern.net/doc/statistics/decision/1984-thorp-themathematicsofgambling-ch4.pdf
- The Eudaemonic Pie: https://en.wikipedia.org/wiki/The_Eudaemonic_Pie
- Beating the Wheel: https://www.lybrary.com/beating-the-wheel-p-926773.html
- Another test of five systems, where all five also lost: https://gambling911.com/five-roulette-strategies-tested-across-100000-sessions-each-and-none-beat-the-house
- ROB RUN roulette rules (fan guide): https://games.gg/rob-run/guides/rob-run-roulette-strategy-best-bets-odds-and-can-you-always-win/
- ROB RUN round timing and limits (fan site): https://metaforge.app/rob-run/roulette

The system, bold play and myth numbers come from simulations and calculations made for this file.
