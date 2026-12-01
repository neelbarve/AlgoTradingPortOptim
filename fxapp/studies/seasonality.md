# Seasonality: does the clock matter?

Does a pair's hourly return, or the size of its moves, follow the time of day or the day of the week?

## Returns: no

For all five pairs the best model of the average hourly return is "no seasonality", and no seasonal model predicts returns out of sample. There is no hour-of-day or day-of-week effect to trade.

## Size of moves: yes, strongly

Moves are largest in the London and New York sessions and smallest outside them; for EUR/USD the quietest hours are around 04:00 and 21:00 UTC. Seasonal models explain 6–13% of the variation in move size out of sample.

| Pair | Best model for returns | Best model for move size | Move size explained out of sample |
| --- | --- | --- | --- |
| EUR/USD | No seasonality | Daily and weekly cycles | 11.8% |
| GBP/USD | No seasonality | Daily and weekly cycles | 12.7% |
| AUD/USD | No seasonality | Daily cycle | 6.8% |
| USD/CAD | No seasonality | Daily and weekly cycles | 9.9% |
| USD/JPY | No seasonality | Hour of day and day of week | 6.0% |

EUR/USD, 2024–25: the average move in each UTC hour, relative to the day's average (1.00 = average).

| Hour | 00 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Move | 0.93 | 0.82 | 0.65 | 0.64 | 0.53 | 0.65 | 0.95 | 1.43 | 1.33 | 1.14 | 0.99 | 1.05 |

| Hour | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Move | 1.57 | 1.67 | 1.75 | 1.51 | 1.15 | 0.92 | 0.97 | 0.82 | 0.61 | 0.57 | 0.69 | 0.65 |

## What it means for the project

There is no timing edge in returns, but the cost of trading depends on the hour. Slippage now follows the hour of the day, so an order in a busy hour pays more than one in a quiet hour.

## Method

For each question, 16 candidate regressions (none, hour and weekday dummies, daily and weekly cycles) are fitted on data before 2024, the one with the lowest BIC is chosen, and it is checked on the data after. The code that fitted them, `fxsim/seasonality.py`, was removed with the old Streamlit page on 30 Nov 2026; it is in the git history (commit `1d6c8f1` and earlier).
