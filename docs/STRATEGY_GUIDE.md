# Building a strategy

How to add a strategy to the engine, try it, and see it in the app. Everything here was checked
on 30 Nov 2026 by adding two throwaway strategies, one of each kind below, and running them
through the pipeline and every page of the app. One was a momentum signal on three pairs, the
other a breakout with its own stop.

## In short

1. Add a module to `fxsim/strategies/` that defines the strategy and calls `register(...)`.
   It is found and registered automatically; no other file needs editing.
2. List the pairs it trades in `pairs=`.
3. Start the app (`python run_fxapp.py`). The strategy appears on the Strategies menu, ticked;
   untick the others to try it alone, then press "Run with these strategies". A run of all
   strategies takes about a minute (a few the first time each day).
4. Read its results on Strategy trades, Tuning and Estimation.
5. Only for the built exe: add the module to `hiddenimports` in `FXPortfolio.spec`, and import
   it in `fxapp/compute.py` next to the other three.

## A signal strategy

Most strategies only need a position for every bar:

```python
"""Time-series momentum."""
from dataclasses import dataclass

import numpy as np

from .base import SignalStrategy, register


@dataclass(frozen=True)
class Momentum(SignalStrategy):
    def signal(self, frame, pair, params, rates):
        (lookback,) = params
        return np.sign(frame["close"].pct_change(lookback).fillna(0)).to_numpy().astype(np.int8)


register(Momentum(
    key="mom",
    name="Momentum (time-series)",
    short="Mom",
    description="Long after the close has risen over the lookback, short after it has fallen.",
    param_names=("lookback",),
    grid=((24,), (72,), (168,)),
    default=(72,),
    pairs=("EURUSD", "GBPUSD", "USDJPY"),
))
```

**`signal(frame, pair, params, rates)` gets:**
- `frame`: the pair's hourly candles, a DataFrame with `open, high, low, close, volume` on a UTC
  index. Only the hours every pair has are kept, so all pairs share one clock. Weekends and
  holidays have no rows.
- `pair`: the pair's name, such as `"EURUSD"`.
- `params`: one tuple from `grid`.
- `rates`: each currency's central bank policy rate, in % a year, as one value per row of `frame`
  (`rates["USD"][i]` is the rate in effect at row `i`; `ratesdata/policy_rates.csv`, see the
  README). `carry_diff(pair, rates)` gives the pair's gap, base minus quote, row by row. A script
  may pass constants instead, so treat a value as a number or an array (`fxsim.rates.per_bar`).

**It returns:**
- One `int8` per row: +1 long, −1 short, 0 flat. It is the position wanted once that bar has
  closed.
- It is computed over the whole history, and the engine then uses the window it needs. A
  window's first signals may use bars before the window, as an indicator's history; that is
  not look-ahead.
- The value at row *i* may use rows up to and including *i* only. The engine trades at the next
  bar's open, so bar *i*'s close is fair to use, and anything from bar *i + 1* on is
  look-ahead.
- Return 0 until the indicators have warmed up.

**What the engine does with the signal** (`fxsim/engine.py`):
- **Fills.** A change of signal fills at the next bar's open:
  - 0 → +1 opens a long;
  - +1 → −1 closes it and opens a short;
  - +1 → 0 closes it.
- **Size.** In a strategy's own backtests every trade is $100,000 of notional. The portfolio
  sizes positions itself later.
- **Stops.** The trailing stop (Settings, 2.5% by default) and the take-profit (off by default)
  apply to every signal strategy.
  - The stop trails the best price since entry, using earlier bars only.
  - It fills at the stop price, or at the open when a bar gaps past it.
  - After a stop, the strategy stays flat until its signal changes.
- **Costs.** Every fill pays a transaction cost of 0.01% of the notional, plus slippage:
  - slippage is 0.05 × the volatility expected for that hour;
  - that volatility is the standard deviation of the last 24 hourly returns, times an hour-of-day
    factor from that hour's last 20 occurrences.
- **Carry and currency.** Open positions accrue carry for the clock time held. CAD and JPY
  profits convert to USD at the current rate.

## The fields of `register(...)`

| Field | What it is |
|---|---|
| `key` | Unique id, such as `"mom"`; settings and code use it |
| `name` | Shown in the app, such as "Momentum (time-series)" |
| `short` | Names its assets, such as "Mom · EUR/USD"; keep it short and unique |
| `description` | One or two sentences; shown on Strategy trades and About |
| `param_names` | The parameters' names, in order |
| `grid` | Every parameter set the tuner tries, as tuples in `param_names` order |
| `default` | One set from the grid. Nothing reads it at the moment: the tuner's pick is what runs |
| `pairs` | The pairs it trades. It runs on those of them that have a data file and are selected in Settings |
| `notes` | Optional `(topic, rule)` pairs; their text is added to its description on About |
| `no_trade_hint` | Optional; shown on Strategy trades when a pair has no trades (Carry: "the interest-rate gap is under 0.5 percentage points") |
| `order` | Optional position in lists: SMA 10, MACD 15, Carry 20 |

## A strategy with its own logic

When the shared engine isn't enough, subclass `Strategy` and write `backtest()` yourself. This
covers strategies with their own stops, their own state, or their own exits. The simplest way is
still to build a signal and hand it to `run_backtest` with your own options. This one replaces
the shared trailing stop with a stop from its parameters:

```python
"""Range breakout with its own stop."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..engine import run_backtest
from .base import PAIRS, Strategy, carry_diff, register


@dataclass(frozen=True)
class Breakout(Strategy):
    def backtest(self, market, frames, pair, params, rates, i0, i1, **options):
        lookback, stop_pct = params
        f = frames[pair]
        high = f["high"].rolling(lookback).max().shift(1)   # the range of earlier bars only
        low = f["low"].rolling(lookback).min().shift(1)
        side = np.where(f["close"] > high, 1.0, np.where(f["close"] < low, -1.0, np.nan))
        sig = pd.Series(side, index=f.index).ffill().fillna(0).to_numpy().astype(np.int8)
        shared = {k: options[k] for k in ("notional", "commission_pct", "slip_vol_mult") if k in options}
        return run_backtest(market, pair, sig, i0, i1, trail_pct=stop_pct,
                            carry_diff_pct=carry_diff(pair, rates), **shared)


register(Breakout(
    key="brk", name="Range breakout", short="Brk",
    description="Long on a close above the last N bars' high, short below their low.",
    param_names=("lookback", "stop %"), grid=((48, 1.0), (48, 2.0), (120, 1.0), (120, 2.0)),
    default=(120, 2.0), pairs=PAIRS,
))
```

- `backtest()` returns a `BacktestResult`, which `run_backtest` builds. If you build one
  yourself, match its columns (`TRADE_COLUMNS` in `fxsim/engine.py`, and the hourly frame
  below). The break-even columns (`avg_cost` per trade, `breakeven` per bar) are optional: the
  Strategy trades chart leaves the break-even line out without them.
- `options` carries the shared settings: `notional`, `trail_pct`, `target_pct`, `commission_pct`
  and `slip_vol_mult`. Pass on the ones you honour. Always pass notional and the two costs, so
  your strategy is charged like the others.
- Tuning calls `returns()` for every parameter set. By default that runs `backtest()` and takes
  its hourly returns. Override it only to make tuning faster.

## How a strategy is judged

1. **Tuning** (the Tuning page).
   - Every set in `grid` is backtested over the tuning period (2020-07-01 to 2022-12-31) on the
     strategy's pairs, pooled at equal notional, with all costs and the stop.
   - Each set is scored by the tuning measure, Sharpe by default.
   - The frozen set is walk-forward's next pick: the best over the last 12 months of the tuning
     period. One set is shared by all the strategy's pairs.
   - The earlier walk-forward windows (12-month training, 3-month test) and 5-fold
     cross-validation (48-bar embargo) show how that choice holds up out of sample. You can pick
     another set on the page and re-run.
2. **Estimation** (the Estimation page). Each strategy–pair gets two numbers from its trades in
   the estimation period (2023):
   - **Expected return per trade:** the mean per-trade return after costs, minus the cash
     interest its margin gives up: 1 ÷ the leverage cap × what a dollar of cash earned at the USD
     policy rate while each trade was open, on average.
   - **Risk:** the standard deviation of the per-trade returns before costs.
   - **Downside:** the downside deviation of the per-trade returns after costs and cash, which the
     best-Sortino objective uses in place of the standard deviation.
   - They stay fixed for the simulation. **Only strategy–pairs with an expected return above
     zero send signals to the portfolio.** The others' signals never reach it: they get no money
     and can't trigger a rebalance, so they don't change the results at all.
3. **The portfolio** (the Portfolio, Trades, Optimizer and Rebalancing pages). The simulation
   runs from 2024-01-01 to 2025-06-30.
   - A rebalance check runs every 4 hours of clock time. It does nothing unless, since the
     previous check, a signal opened or closed or leverage drifted above the cap. Then the
     optimizer sets weights over the open signals: best Sharpe, held at the 2× leverage cap, by
     default. Settings also offers best Sortino, highest expected return (the cap goes to the
     best signal), most reward under a risk cap, and least risk above a reward floor.
   - Between checks, a new signal can take capital an exit freed.
   - The account holds one net position per pair. On a pair where strategies disagree, only the
     side with the higher estimate is held.
   - Exits and stops never wait for a check.

### The bar to clear

What a trade must beat, on default settings:

| Pair | Round trip cost |
|---|---|
| EUR/USD | 2.90 bp |
| GBP/USD | 3.02 bp |
| AUD/USD | 3.26 bp |
| USD/CAD | 2.80 bp |
| USD/JPY | 3.02 bp |

The round trip is two fills, each with the average slippage plus the transaction cost; the Data
page has the same table. On top of that comes the cash the margin gives up: about 0.69 bp per
day held at 2023's average USD rate (5.07% × ½ × 24 ÷ 8,766), or 4.9 bp per week.

What the current strategies estimate per trade over 2023, in basis points:

| Strategy–pair | Trades | Before costs | After costs | After costs and cash | Average hours held |
|---|---|---|---|---|---|
| SMA · EUR/USD | 47 | −15.9 | −18.8 | −24.1 | 185 |
| SMA · GBP/USD | 38 | −15.7 | −19.1 | −25.6 | 227 |
| SMA · AUD/USD | 41 | −24.0 | −27.4 | −33.5 | 211 |
| SMA · USD/CAD | 39 | −4.5 | −7.2 | −13.7 | 223 |
| SMA · USD/JPY | 41 | −19.7 | −23.0 | −28.6 | 194 |
| MACD · EUR/USD | 284 | +1.8 | −1.2 | −2.1 | 31 |
| MACD · GBP/USD | 281 | +0.6 | −2.6 | −3.5 | 31 |
| MACD · AUD/USD | 288 | +2.2 | −1.3 | −2.1 | 30 |
| MACD · USD/CAD | 319 | +0.2 | −2.6 | −3.4 | 27 |
| MACD · USD/JPY | 285 | +3.4 | +0.3 | −0.6 | 30 |
| SMAxMACD · EUR/USD | 136 | −2.2 | −5.2 | −5.9 | 24 |
| SMAxMACD · GBP/USD | 145 | −1.9 | −5.1 | −5.8 | 26 |
| SMAxMACD · AUD/USD | 137 | −0.3 | −3.7 | −4.4 | 25 |
| SMAxMACD · USD/CAD | 140 | +0.4 | −2.4 | −3.2 | 25 |
| SMAxMACD · USD/JPY | 136 | +4.7 | +1.5 | **+0.8** | 27 |
| Carry · EUR/USD | 47 | +5.3 | +2.1 | −0.4 | 86 |
| Carry · GBP/USD | 37 | −7.8 | −11.2 | −12.2 | 36 |
| Carry · AUD/USD | 97 | −13.3 | −16.7 | −17.8 | 40 |
| Carry · USD/CAD | 12 | −16.7 | −19.4 | −20.4 | 33 |
| Carry · USD/JPY | 63 | +12.8 | +9.4 | **+6.8** | 91 |

Only SMA x MACD and Carry on USD/JPY send signals, so the default portfolio holds nothing else.
Carry on EUR/USD earns 2.1 bp a trade after costs but falls short once the cash its margin gave
up is taken off (2.5 bp at 2023's USD rates). Carry trades a pair only while the two policy rates
are at least 0.5 points apart. In 2023 that held all year for EUR/USD, AUD/USD and USD/JPY, but
for GBP/USD only until late June and for USD/CAD only from 4 May to 7 June.
MACD earns 0.2 to 3.4 bp a trade before costs, about what a round trip costs, so nothing is left
after costs and cash.

A strategy that doesn't qualify leaves the portfolio exactly as it was. With two throwaway
strategies added (the Momentum and range breakout examples above), neither of which qualified, the default run still
ended exactly as without them ($99,665.06, 356 fills, 251 rebalances, before SMA x MACD was added). So you can try a strategy in the full run
without it disturbing anything until its estimate clears zero.

## Trying it out

**From Python,** one strategy on one pair:

```python
from fxsim.data import align, build_market, load_available
from fxsim.rates import policy_rates
from fxsim.runner import backtest

frames = align(load_available()); market = build_market(frames)
rates = policy_rates(market)   # each currency's policy rate at each bar
i0, i1 = market.window("2024-01-01", "2025-06-30")
res = backtest(market, frames, "mom", "EURUSD", (72,), rates, i0, i1)
res.trades   # one row per trade
res.hourly   # one row per bar
```

- **`res.trades`:** entry and exit times and prices, `hours_held`, `price_pnl`, `carry`,
  `slippage`, `commission`, `net_pnl`, `ret_gross` and `ret_net` (÷ notional), `exit_reason`
  and `avg_cost`. The reason is `signal`, `trailing stop`, `target`, or `end` for a trade still
  open when the window ends. `avg_cost` is the break-even price just before the exit, with the
  entry cost and carry in it.
- **`res.hourly`:** `pnl` (USD, after costs), `ret` (pnl ÷ notional), `position`, `stop`,
  `breakeven` (the open trade's break-even at each close) and `equity`.

**The whole pipeline** without the app is the README's example, with your key added to
`strategies`.

**In the app**, after a run:
- **Strategy trades:** the strategy on its own, on each of its pairs, over the tuning, estimation
  or simulation period, with every trade. Its chart shows the price, the trailing stop, the
  break-even and each entry and exit; hover a day for each exit's P&L, and zoom in under 45 days
  for every hour.
- **Tuning:** every parameter set's score, the walk-forward windows and the folds; at the end,
  the validation report trades every set over the unseen simulation period and shows where
  tuning's pick ranks on each pair.
- **Estimation:** where each of its pairs lands against the zero line, and why.
- **Portfolio and Trades:** whether it was held, and what it did there. Each trade shows its
  average cost (its break-even price).
- **Optimizer:** once it qualifies, its signals in the portfolio against a blind book that follows
  them without the optimizer (the leverage cap split equally among the signals open). The table of
  every signal gives each one's P&L in both books; click a row for its chart, with each book's
  buys, sales and average cost.
- **Data:** which strategies trade each pair, and each currency's policy rate over the data.

## Before you share it

- **Look-ahead.** Delay the signal by one bar and run again. A strategy that collapses was
  probably using information it wouldn't have had.
- **Warm-up.** Return 0 until the indicators are valid.
- **Grid size.** Each set is one full backtest per pair, and every app run tunes every selected
  strategy, so a large grid slows every run.
- **Names.** `key` and `short` must be unique; `register` refuses a duplicate key.
- **Pairs.** Pairs without a data file are skipped silently. The data holds nine pairs (EUR/USD,
  GBP/USD, AUD/USD, USD/CAD, USD/JPY, USD/CHF, USD/HKD, USD/SGD, EUR/JPY), one hourly file each
  (`tools/build_hourly.py`); `pairs=PAIRS` (from `.base`) trades all of them. A new pair needs its hourly
  file in `currencydata_raw/`; its currencies are read from its name. A strategy that works on days should
  use `fxsim.tradingday` (days end at the 5 pm New York close) and count months as calendar months.

## Where things are

| File | What it holds |
|---|---|
| `fxsim/strategies/base.py` | The interface: `Strategy`, `SignalStrategy`, `register`, `carry_diff` |
| `fxsim/strategies/sma.py`, `macd.py`, `carry.py` | The three strategies, as examples |
| `fxsim/engine.py` | The execution rules and `run_backtest` |
| `fxsim/runner.py` | `backtest()`: any registered strategy by key |
| `fxsim/tuning.py`, `estimation.py` | Tuning, and the per-trade estimates |
| `fxsim/optimizer.py`, `portfolio.py` | The weights, and the margin-account simulation |
| `fxsim/pipeline.py` | The stages; `strategy_pairs` picks a strategy's pairs |
