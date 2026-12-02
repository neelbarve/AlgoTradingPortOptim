# Pair rankings: drawdown and turnover

For each strategy, which pairs are the safest and cheapest to run? Each strategy was tuned the app's default way, on July 2020 to December 2022, and each of its pairs was then run on its own over January 2023 to June 2025, at $100,000 notional, with the app's default costs and stops.

- **Max drawdown:** the deepest fall from a peak, as % of the notional. Smaller is better.
- **Turnover:** notional traded a year ÷ notional. Each trade trades the notional twice, in and out. Lower is better: fewer fills, less cost.
- **Rank:** each pair is ranked on both, and the combined rank is the mean of the two (ties go to the smaller drawdown). Return is shown but not ranked on.

## The rankings

Pick a strategy from the menu.

<!-- chart: rank_table -->

<!-- chart: rank_heatmap -->

- **USD/JPY ranks first for SMA, MACD and SMA x MACD:** the smallest drawdown under MACD and SMA x MACD, and the lowest turnover under SMA. It is the only pair that made money under all three.
- **Carry is the calmest strategy:** drawdowns of 5–9% on four pairs, though AUD/USD fell 25%.
- **Within a strategy, turnover barely differs between pairs** for SMA and MACD (78–87× and 580–623× a year), so drawdown decides their ranks. MACD trades about seven times as much as SMA.
- **Sharp-move follow's AUD/USD is first only because it traded once.** Read a rank from a handful of trades as luck, not as a finding.

## Drawdown against turnover

Bottom left is best: small falls, few fills. Press play to go through the strategies; bubble size is the number of trades.

<!-- chart: rank_scatter_anim -->

## The two ranks side by side

Where the lines cross, a pair that is calm is also busy, or the other way round. Flat lines mean both measures agree.

<!-- chart: rank_slope -->

## Under water

How far below its last peak each pair was, day by day, for the strategy picked in the menu. A long stretch under water hurts as much as a deep one.

<!-- chart: rank_underwater -->

## Does trading more pay?

Every strategy-pair: turnover against return, bubble size = max drawdown. The busiest strategies are not the ones that made money.

<!-- chart: rank_bubbles -->
