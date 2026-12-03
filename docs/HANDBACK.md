# Handback: what changed since the handover

For Neel, 30 Nov 2026. Your handover of 25 Nov (commit `bca0cdc`) is in
`docs/Team_Handover.pdf`. This is the short version of what changed since. `docs/CHANGES.md` has
every change in depth, entries 1–35.

The next step is yours: building strategies on top of this. Start with
[`docs/STRATEGY_GUIDE.md`](STRATEGY_GUIDE.md).

## In short

- **The app is a desktop app** on Plotly Dash (`fxapp/`), not Streamlit.
  - Run it with `python run_fxapp.py`, or build `dist/FXPortfolio/FXPortfolio.exe`.
  - The Streamlit page is gone. So are Nelstein1, its robustness study and the seasonality
    models. All of it is in the git history (last in commit `1d6c8f1`).
- **Latest default run** (entry 43): all eleven strategies on all nine pairs, $100,000.00 →
  $82,412.54 (−17.59%), Sharpe −1.76, max drawdown 27.24%, 1,189 trades.
- **The original default run** was SMA, MACD, SMA x MACD and Carry on the five pairs, with the real
  policy rates (entry 34):
  - $127,895.91 (+27.90%), Sharpe 0.77, max drawdown 11.18%;
  - 242 trades, 607 fills, $14,144.17 in costs.
  - Only SMA x MACD and Carry on USD/JPY send signals to the portfolio. Every other strategy–pair's
    expected return, after costs and the cash its margin gives up, is below zero, and a
    strategy–pair like that sends no signals at all (entry 25). Carry on EUR/USD misses by
    0.4 bp a trade, and it lost $18,319.64 in the simulation when it qualified, so most of the
    gain over the placeholder rates is that one strategy–pair dropping out.
- **Your handover's default** (all four strategies) ended at $79,706 (−20.3%). The app can't
  reproduce that number, because Nelstein1 is gone and the rules below changed. To compare
  against your code, run commit `bca0cdc`.

## Rule changes that moved the results

These are in order. Each row is the default run once that change was in, still with all four
strategies; the last row is the desktop app's default (three strategies).

| Change | Default run after it |
|---|---|
| Your handover | $79,706 (−20.29%) |
| The 30-minute check interval removed: on hourly data it checks the same bars as 1 hour (entry 4) | unchanged |
| New signals can enter between checks, taking capital an exit freed, at the next bar's open; on by default (entry 5) | $77,104 (−22.90%) |
| Expected returns are measured after costs (they were before costs). The two other objectives charge the cost of resizing only on positions already held (entry 6) | $78,150 (−21.85%) |
| Slippage follows the hour of the day: 0.05 × the last 24 hours' volatility × an hour-of-day factor (entry 7) | $77,919 (−22.08%) |
| Tuning freezes walk-forward's next pick, the best over the last 12 months of tuning. It was the best mean K-fold score, which was the in-sample best. MACD now freezes 24/26/18, and its expected return is below zero on every pair (entry 8) | $99,799 (−0.20%) |
| The desktop app's default: SMA, MACD and Carry (entries 9–23) | $99,839.92 (−0.16%) |
| Strategy–pairs with an expected return at or below zero send no signals, so they no longer set off rebalances that resize the held positions (entry 25) | $99,665.06 (−0.33%) |
| SMA x MACD added; it qualifies on USD/JPY (entry 32) | $99,696.20 (−0.30%) |
| Real interest rates: each central bank's policy rate, day by day, for carry; idle cash earns the USD rate, which is also the cash hurdle in the estimates and in Sharpe and Sortino (entry 34). Carry on EUR/USD no longer qualifies | $127,895.91 (+27.90%) |

## Code changes that matter when building strategies

- **Pairs.** There is no list of pairs.
  - Every 5-minute file in `currencydata_raw/5m` (or `<PAIR>_1h_*.csv` file) is a pair, and its
    currencies are read from its six-letter name (`fxsim.data.currencies`). The hourly candles are
    built from the 5-minute files: nine pairs, 2015 to Nov 2026 (entry 43).
  - Every strategy trades `fxsim.strategies.base.PAIRS`, all nine.
  - `load_available()` now returns just the frames.
- **Strategies list their pairs.** `pairs=` is a required field of `register(...)`. The app runs
  a strategy on the pairs it lists that have data and are selected in Settings.
- **One frozen parameter set per strategy,** shared by its pairs. Per-pair tuning went with
  Nelstein1, and `tune_stage` returns its report as `"report"`.
- **The fields `per_pair`, `own_stops` and `stop_note` are gone.** A strategy with its own stops
  writes its own `backtest()`; the strategy guide has an example.
- **Packages.** `streamlit`, `numba` and `statsmodels` are no longer needed. `requirements.txt`
  is numpy, pandas, scipy, plotly, dash and pywebview.
- **What the simulation returns (entry 26).** Besides equity, trades and fills, `simulate` now
  returns `signals` (one row per signal of a qualifying strategy–pair: how the account took it,
  its average cost and its P&L), `positions_log` (every buy and sale of each position, with what
  a sale realized) and `position_paths` (each position's average cost and size, hour by hour).
  Trades have an `avg_cost` column. `fxsim.pipeline.optimizer_steps` runs the blind book and the
  steps from it to the portfolio.
- **Two more objectives (entry 28):** best Sortino and highest expected return. Each asset now
  carries `downside` (the per-trade downside deviation after costs and cash), and the optimizer
  receives it as `downside=`; a replacement optimizer should accept extra keyword arguments.
- **The engine's own trades (entry 29)** have `avg_cost`, and `res.hourly` has `breakeven`.
  Optional for a strategy that writes its own `backtest()`.
- **Interest rates are data (entry 34).** `ratesdata/policy_rates.csv` holds each central
  bank's policy rate changes since 2000 (`tools/fetch_rates.py` rebuilds it). The `rates` a
  strategy receives are now one value per bar (`rates["USD"][i]`), and `carry_diff(pair, rates)`
  returns the gap bar by bar; constants still work. `PLACEHOLDER_RATES` and the cash-rate
  setting are gone: idle cash earns the USD rate (`fxsim.rates.cash_rate`), and
  `PortfolioSettings`, `TuningSettings` and `PipelineConfig` no longer take `cash_rate` or
  `rates`. `run_pipeline` loads the history unless you pass `rates=`.
- **Files moved.**
  - Your handover is in `docs/`.
  - What Moves FX (HTML and PDF) and the news sources are in `research/`.
  - The October plan is in `docs/`, kept local.

## The app

- **Pages:** Overview and ten numbered steps on one line (Data, Tuning, Strategy trades,
  Estimation, Optimizer, Portfolio, Rebalancing, GARCH book, Stress test, Trades); Signals, Pairs,
  News, Architecture and Studies below; Settings, Strategies and About as menus.
- **Strategies** (menu) is where strategies are switched on and off; all ten start on. The
  research note's kept improvements are always on (`CHANGES.md` entry 42).
- **Settings** apply when you press "Run with these settings", to every strategy alike. Interest rates aren't a setting
  any more; the Data page charts them. Settings warns when the periods overlap (so does every
  results page) and marks changes not yet run. A run takes about a minute
  and is kept, so moving between pages is instant.
- **About** has two diagrams of how a run works and states every rule once.
- **Gains are green and losses red** in tiles, tables, notes and chart hovers; the sign stays in the number. In the tables, buy and long are blue, sell and short amber.
- **Charts with trades on them** (Home, Optimizer, Strategy trades) share one look: triangles for
  buys, circles for sales, crosses for stops; hover a day for its trades and what each sale
  realized; daily when zoomed out, hourly when zoomed in under 45 days.
- **Optimizer** starts with what the optimizer was worth: the portfolio against a blind book that
  follows the same signals with the leverage cap split equally ($127,895.91 against $121,870.05
  on the default run), split by cause, with every signal's P&L in both books.
- **Clicks and downloads.** Click a day with trades on a chart to open them in their list. The
  Trades page's tables have filters and a CSV download; the Optimizer has links to its sections.
- **Formulas.** The ƒx button beside every metric opens the formula behind it, filled in with
  this run's numbers.
- **Studies** has the Seasonality and What Moves FX write-ups (markdown in `fxapp/studies/`).
- **Light | Dark** switch in the header.
- **Data.** The candle files are not in the repo: the nine 5-minute files go in `currencydata_raw/5m`.
  The policy rates are in the repo, in `ratesdata/`.

## Open items worth knowing

The full list is in `docs/OPEN_ITEMS.md`.
- **The currency cap does nothing on these pairs (P4).** Every pair has USD on one side, so each
  other currency is in a single pair. At 2× the cap equals the leverage cap, and the dollar
  itself is exempt. What to do with it is under discussion.
- **Per-trade estimates mix holding times (P6).** MACD trades last hours and Carry trades last
  days. The most-reward and least-risk objectives add their per-trade numbers as if they were
  comparable.
- **Carry and cash use policy rates.** A broker's overnight financing adds its own spread,
  which isn't modelled.
- **The October plan's open decisions,** D4–D8 and D10–D12, each have a working rule in the
  code, listed there.

## Working in parallel

We are still editing the app and the engine after this push. To keep merges easy:
- **Pull before you start,** and work on a branch of your own.
- **Put each strategy in a new file** under `fxsim/strategies/`; that is all a strategy needs. For
  the exe it also takes one line in `FXPortfolio.spec` and one in `fxapp/compute.py` (see the
  guide).
- **Ask Austin before changing anything outside `fxsim/strategies/`** (the engine, tuning, the
  optimizer, the app or the docs), since those files are still changing.
