# Sharp moves: which candle length, and which side?

Longer candles hide the small moves, so fewer, bigger swings are left to pay the costs. For each pair we tried candles from 1 to 96 hours, found the swings with a trailing reversal, and traded only the sharp ones: against the move (reversal) or with it (follow), each with its own stop.

Settings were picked on 2003–2012 and checked on 2013–2019 (USD/HKD and USD/SGD from September 2008), on hourly bars built from 5-minute HistData; the app's own periods (July 2020 on) were not used to pick anything. All nine pairs were tested. USD/HKD found no setting with the 30 trades needed to judge it, because the peg keeps it inside about 1%, so it is left out of the charts below and the app gives it the mildest setting tried. The two strategies are on the Strategies menu as **Sharp-move reversal** and **Sharp-move follow**, on by default.

## Longer candles hide the small moves

One year of EUR/USD. Press play or drag the slider: as each candle covers more hours, the wiggles inside it disappear and only the big swings are left.

<!-- chart: anim_candles -->

The same idea as counts: EUR/USD's swings (0.5% reversal) at each candle length. Longer candles leave fewer swings, and the small ones go first.

<!-- chart: anim_swing_hist -->

## The rule, bar by bar

The follow rule on EUR/USD daily candles, 2022–23. The blue line joins the swings found so far; the dashed red line is the trailing line, the running peak (or bottom) moved back by the reversal size. A close past it ends the swing. A star marks a swing big enough to count as sharp, and a triangle is the trade it opens: up for a long, down for a short.

<!-- chart: anim_swings -->

## Fewer swings, bigger swings

Each pair at each candle length, on the app's data: how many swings a year against how big they are. The slider changes the reversal size that ends a swing. Longer candles move each pair down and to the left: fewer swings, and a round trip (about 0.03%) costs a smaller share of each one. Hover over a point for that share.

<!-- chart: tradeoff_bubbles -->

## Which candle length worked

The median Sharpe, after costs, of every reversal size, sharp-move size and stop at each candle length, in the check years (2013–2019). The buttons switch between follow and reversal.

<!-- chart: heatmap_bar_length -->

- **Follow:** about half of all settings made money in the check years (47%, median Sharpe 0.00).
- **Reversal:** a fifth did (22%, median −0.17). After a sharp move has peaked, the price has more often gone back the way it was going than reversed.
- **No candle length wins everywhere.** Each pair's best length differs, and it moves from one period to the next.

## The stop, for each pair

The app tunes one parameter set per strategy, shared by all its pairs, so each pair's stop was tuned here, with its candle length and sizes. The chart shows the Sharpe in the picking years for each stop, at each pair's picked settings; a star is the stop picked.

<!-- chart: stop_lines -->

- **Follow does better with wider stops.** Median check Sharpe is −0.25 at 1.5% and about zero from 3% up (+0.02 at 4%).
- **Reversal barely breaks even at its best** (+0.01 at 1.5%) and loses at every wider stop.
- **In the app,** the Tuning page tunes a scale on these stops: ×0.75, ×1 or ×1.5. Each pair's stop % is in the table below.

The stop at work on the best EUR/USD follow trade. The dotted line is the best price since entry and the red line the stop under it: it only moves up with the price (down, for a short), and the trade ends when a bar trades through it or the next swing ends.

<!-- chart: anim_stop -->

## How sharp is sharp?

The follow strategy's Sharpe in the picking years over the reversal size and the sharp-move size, at each pair's picked candle length and stop. Pick a pair from the menu, and drag to turn the surface.

<!-- chart: surface_thresholds -->

- **Smaller "sharp" thresholds trade more but earn less.** At 1% a pair makes about 45 trades a year, with median check Sharpe −0.10 (follow). At 6% it makes about 2.5 a year, at +0.03.
- **So milder moves are not the fix.** The edge, where there is one, is in the rarer, bigger moves.

Every follow setting at once, one line each. Drag along an axis to keep a range: the "Sharpe 2013-19" axis starts filtered to the settings that made money in the check years. The ones that stay lean toward big sharp moves: 63% of the settings at 6% made money, against 30% of those at 1%. Candle length makes little difference on its own.

<!-- chart: parallel_grid -->

## On the app's data, July 2020 to June 2025

Every pair under both strategies at the picked settings, with costs, carry and each pair's stop. This is data the settings never saw. Press play for the race; the second chart shows the same returns as lines.

<!-- chart: equity_race -->

<!-- chart: equity_lines -->

Where the money went: each box is a strategy and pair, sized by trades and colored by what it made in all.

<!-- chart: pnl_treemap -->

## The trades

Each trade: the size of the sharp swing before it, against what it made after costs. Then all trades by strategy, pair and how they ended (click a ring to zoom in), and how long they lasted.

Every EUR/USD trade on daily candles, both strategies: drag the handles of the slider under the chart to zoom in on a stretch.

<!-- chart: candles_trades -->

From swings to trades, follow strategy, all pairs: most swings are too small to trade, and most trades end at the next swing rather than at the stop.

<!-- chart: sankey_funnel -->

<!-- chart: leg_vs_return -->

<!-- chart: trades_sunburst -->

<!-- chart: hold_violins -->

## When sharp moves happen

Sharp swings by month, all pairs, at the follow settings: 2022 had the most. Then the hour of the day when peaks and bottoms come, on hourly closes with a 0.5% reversal: most fall between 12:00 and 15:00 UTC, when London and New York are both open, and few in the Asian night.

<!-- chart: calendar_heat -->

<!-- chart: peak_clock -->

## The settings for each pair

| Pair | Follow: candle, reversal, sharp, stop | Reversal: candle, reversal, sharp, stop |
| --- | --- | --- |
| EUR/USD | 24 h, 1%, 4%, 4% | 36 h, 0.5%, 1.5%, 1.5% |
| GBP/USD | 1 h, 1.5%, 4%, 6% | 16 h, 1.5%, 2%, 6% |
| AUD/USD | 24 h, 1%, 6%, 1.5% | 36 h, 3%, 4%, 3% |
| USD/CAD | 12 h, 0.5%, 2%, 3% | 48 h, 1%, 2%, 2% |
| USD/JPY | 96 h, 0.5%, 3%, 1.5% | 72 h, 0.5%, 1.5%, 3% |
| USD/CHF | 72 h, 1.5%, 6%, 3% | 6 h, 1%, 3%, 6% |
| USD/HKD | 24 h, 0.5%, 1%, 1.5% (no setting qualified) | 24 h, 0.5%, 1%, 1.5% (no setting qualified) |
| USD/SGD | 2 h, 0.5%, 1.5%, 4% | 96 h, 0.5%, 1%, 1.5% |
| EUR/JPY | 24 h, 0.5%, 4%, 1.5% | 8 h, 1.5%, 2%, 2% |

On average across the eight pairs with picks, the settings had a Sharpe of 0.74 (follow) and 0.37 (reversal) in the picking years. In the check years they had −0.02 and −0.16, and from 2020 on, −0.06% and −1.26% a year. The picks do not hold up out of sample, so treat these strategies as research, not as an edge.

## How it was tested

- **Swings.** A swing ends when a candle closes the reversal size past its peak (or bottom). A swing that moved at least the sharp size opens a trade, held until the next swing ends.
- **Execution.** The project's engine fills at the next hour's open, with 0.01% per fill, slippage that scales with volatility, carry at the policy-rate gap, and the trailing stop.
- **Grid.** Candles of 1, 2, 4, 6, 8, 12, 16, 24, 36, 48, 72 and 96 hours. Reversal 0.5–3%, sharp move 1–6%, stop 1.5–6%. Nine pairs, both sides: 21,600 settings in all.
- **Picks.** For each pair, the candle length with the best median Sharpe over its settings, then the best settings at that length; settings with fewer than 30 trades in 2003–2012 were skipped.
