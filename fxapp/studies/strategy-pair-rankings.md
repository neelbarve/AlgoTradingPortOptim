# Pair rankings: drawdown and turnover

For each strategy, which pairs are the safest and cheapest to run? Each strategy was tuned the app's default way, on July 2020 to December 2022, and each of its pairs was then run on its own over January 2023 to June 2025, at $100,000 notional, with the app's default costs and stops.

- **Max drawdown:** the deepest fall from a peak, as % of the notional. Smaller is better.
- **Turnover:** notional traded a year ÷ notional. Each trade trades the notional twice, in and out. Lower is better: fewer fills, less cost.
- **Rank:** each pair is ranked on both, and the combined rank is the mean of the two (ties go to the smaller drawdown). Return is shown but not ranked on.

## The rankings

Pick a strategy from the menu.

<!-- chart: rank_table -->

<!-- chart: rank_heatmap -->

- **The quiet pairs rank first for SMA.** USD/HKD (pegged) and USD/SGD barely move, so their drawdowns are the smallest: 4.8% and 6.9%, against 31% for AUD/USD. Every pair lost money under SMA. Under MACD only USD/JPY broke even (+0.3%); under SMA x MACD it is the only pair that made money (+8.3%), and it ranks first.
- **Carry is the calmest strategy:** drawdowns of 3–9% on six pairs, though AUD/USD fell 24%. USD/JPY made 20.6%. USD/HKD and USD/SGD never traded.
- **Within a strategy, turnover barely differs between pairs** for SMA, MACD and SMA x MACD (111–136×, 377–415× and 310–340× a year), so drawdown decides most of their ranks. MACD trades about three times as much as SMA.
- **Day-open bands trades only the six pairs the model covers.** USD/CAD ranks first (2.9% drawdown); USD/CHF traded most (387× a year) and lost 23%.
- **Sharp-move follow's USD/HKD is first only because it traded three times.** Read a rank from a handful of trades as luck, not as a finding.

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
