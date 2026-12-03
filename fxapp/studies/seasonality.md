# Seasonality: does the clock matter?

Does a pair's hourly return, or the size of its moves, follow the time of day or the day of the week?

## Returns: no

For seven of the nine pairs the best model of the average hourly return is "no seasonality". USD/HKD and USD/SGD pick an hour-of-day model, and it holds after 2024 (about 1.5% of the variance), but it comes from the New York close: their price dips around 20:00 UTC and comes back by 23:00 (up to about 2 bp for USD/SGD), the hours when spreads are widest. That is the daily rollover in the quotes, not a move you can trade. There is no hour-of-day or day-of-week effect to trade.

## Size of moves: yes, strongly

Moves are largest in the London and New York sessions and smallest outside them; for EUR/USD the quietest hours are around 04:00 and 21:00 UTC. Seasonal models explain 2–7% of the variation in move size out of sample, the least for USD/SGD and USD/HKD, whose moves are small at every hour.

| Pair | Best model for returns | Best model for move size | Move size explained out of sample |
| --- | --- | --- | --- |
| EUR/USD | No seasonality | Hour of day, day of week and weekly cycle | 6.6% |
| GBP/USD | No seasonality | Hour of day, day of week and weekly cycle | 7.0% |
| AUD/USD | No seasonality | Hour of day, day of week and weekly cycle | 5.2% |
| USD/CAD | No seasonality | Hour of day, day of week and weekly cycle | 4.9% |
| USD/JPY | No seasonality | Hour of day, day of week and weekly cycle | 4.1% |
| USD/CHF | No seasonality | Hour of day and weekly cycle | 6.7% |
| USD/HKD | Hour of day | Hour of day and weekly cycle | 4.1% |
| USD/SGD | Hour of day and day of week | Hour of day, day of week and weekly cycle | 2.4% |
| EUR/JPY | No seasonality | Hour of day, day of week and weekly cycle | 4.0% |

EUR/USD, 2024–25: the average move in each UTC hour, relative to the day's average (1.00 = average).

| Hour | 00 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Move | 0.94 | 0.83 | 0.64 | 0.62 | 0.58 | 0.68 | 1.02 | 1.44 | 1.28 | 1.11 | 0.97 | 1.13 |

| Hour | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Move | 1.61 | 1.64 | 1.74 | 1.50 | 1.16 | 0.95 | 0.93 | 0.80 | 0.62 | 0.55 | 0.67 | 0.64 |

## What it means for the project

There is no timing edge in returns, but the cost of trading depends on the hour. Slippage now follows the hour of the day, so an order in a busy hour pays more than one in a quiet hour.

## Method

For each pair and each question (the hourly return, and its size), 16 candidate regressions are fitted on 2015–2023: every mix of hour-of-day dummies, weekday dummies, a daily cycle and a weekly cycle (three sine and cosine pairs each), from none of them to all four. The one with the lowest BIC is chosen and checked on 2024 onward: the share of that period's variance it explains, against the 2015–2023 average.
