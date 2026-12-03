# AlgoTradingPortOptim

Simulated FX strategy portfolio: trading strategies' open signals on hourly
currency data are treated as portfolio assets. Exits and stop-losses close at
once; the portfolio checks whether to rebalance every 4 hours by default, and again
on the first bar after each US CPI release. Between checks, a new signal can take the
capital an exit freed (a Settings switch, on by default).

Work in progress. This is a basic working version of the whole pipeline.

**Building a strategy?** Start with [`docs/STRATEGY_GUIDE.md`](docs/STRATEGY_GUIDE.md). What
changed since the 25 Nov 2026 team handover is in [`docs/HANDBACK.md`](docs/HANDBACK.md).

## Run

```bash
pip install -r requirements.txt
```

The desktop app (Plotly Dash, in its own window):

```bash
python run_fxapp.py
```

`python run_fxapp.py --no-window --port 8071` runs the server only; open
http://127.0.0.1:8071/ in a browser.

### Build the standalone app

```bash
pip install -r requirements-build.txt
python -m PyInstaller --noconfirm FXPortfolio.spec
```

Put the data in `currencydata_raw/` first: the hourly pair files and the `extra` and `macro` folders are
bundled. The spec's exclude list keeps optional packages your Python may have (pyarrow, Pillow, Jupyter and so on)
out of the app.

This makes `dist/FXPortfolio/FXPortfolio.exe`. Keep the folder together, since the exe
needs the `_internal` folder beside it: an exe moved or copied out of it fails with
"python314.dll not found". For a desktop icon, make a shortcut to it instead. (The
build deletes PyInstaller's working copy in `build/` for the same reason.) The candle files are bundled; a
`currencydata_raw` folder placed next to the exe is used instead. The exe takes
the same `--no-window --port` options. A `ratesdata` folder next to the exe
likewise replaces the bundled rates file. Its icon is the app's logo,
`fxapp/assets/favicon.ico`; `python tools/make_logo.py` redraws that and
`fxapp/assets/logo.svg` (the header's) from one set of numbers.

The app's ten numbered steps sit on one line: Data, Tuning, Strategy trades, Estimation,
Optimizer, Portfolio, Rebalancing, GARCH book, Stress test and Trades, after the Overview.
Architecture and Studies are on the line below, and Settings, Strategies and About are
the menus. Every strategy is on by default and trades all nine pairs: SMA, MACD, SMA x MACD, Carry,
the two sharp-move strategies (reversal and follow, `fxsim/strategies/sharp_moves.py`, each pair on
its own bar length from `research/sharp_moves/study.py`), the research strategies, pairs trading
(`fxsim/strategies/pairs.py`: each quarter's cointegrated spreads, their legs netted into one
position per pair) and day-open bands. The Tuning page also draws, for SMA, MACD and SMA x MACD, a
3-D surface of the mean test-fold score over a finer fast × slow grid, with a slider for K (2 to 10
folds). The Strategies
menu is the one place to switch them on and off; Settings holds everything else, for every
strategy alike, and its Run keeps the Strategies pick and the Tuning page's parameter picks. Settings
apply when you press "Run with these settings". A run takes about a minute (a few the first time
each day) and is kept, so switching pages is instant.

Always on, from the research note (`docs/FX_Strategy_Research.pdf`): carry goes flat while the
pair's 20-day volatility is above the 80th percentile of its past year; the GARCH book fits
Student-t errors, refits monthly on a trailing window, uses DCC correlations, shrinks noisy mean
forecasts and takes each pair's side from the strategy portfolio (GARCH only sizes); the portfolio
also checks for rebalancing after each US CPI release; and the Tuning page ends with a validation
report (every parameter set traded over the unseen simulation period). Settings warns when the periods overlap and marks changes not yet run. The
Trades page's tables filter and download as CSV, and clicking a day with trades on a chart
opens them in their list. The study write-ups are the markdown files in `fxapp/studies/`. The
Light | Dark switch in the header sets the theme (dark until you pick one); the
choice is kept in `%APPDATA%\FXPortfolio\prefs.json`. Settings' number boxes take
any typed value; their − and + move by each field's step. The ƒx button beside a
metric opens the formula behind it; the formulas are in `fxapp/formulas.py`,
written from the code that computes each number. The About page's two diagrams
are drawn from the current settings by `fxapp/diagrams.py`.

## Data

The data is not in this repository. Each pair is one hourly candle file in `currencydata_raw/`
(named like `EURUSD_1h_2015-01-01_to_2026-11-01_UTC.csv`, columns `timestamp, open, high, low,
close, volume, source`); nothing finer than an hour is kept or needed. `tools/build_hourly.py`
builds them from HistData's finer bars and draws in the hours HistData is missing (see below);
`source` says where each candle came from. Every day in the project, from daily closes to the
daily model and the GARCH book's check, ends at the 5 pm New York close (`fxsim/tradingday.py`).

There is no list of pairs to edit: every file is a pair, and the pair's two
currencies are read from its six-letter name. A strategy trades the pairs its
file lists (below). The data holds EUR/USD, GBP/USD, AUD/USD, USD/CAD, USD/JPY,
USD/CHF, USD/HKD, USD/SGD and EUR/JPY from 2015 to Nov 2026, and every strategy
lists all nine (`fxsim.strategies.base.PAIRS`).

Interest rates are each central bank's policy rate, day by day as it was, in
`ratesdata/policy_rates.csv` (kept in the repository): one row per change, with
the currency, the date it took effect and the new rate in % a year. A rate holds
from 00:00 UTC on its date until the next change. Carry accrues at the gap
between a pair's two rates, and idle cash earns the USD rate. The file covers
USD, EUR, GBP, JPY, CHF, AUD, NZD, CAD, SEK, NOK and HKD (the HKMA base rate)
from 2000. Singapore has no policy rate and no free SORA series could be fetched,
so SGD takes the USD rate for now (`fxsim.rates.PROXIES`); any other currency not
in it counts as 0%. `python tools/fetch_rates.py` rebuilds it from the BIS central
bank policy rates (the Fed's target-range midpoint, Bank Rate, the RBA cash rate,
the BoC overnight target, the BoJ policy rate and the others) and the ECB's
deposit facility rate for EUR. Only that tool goes online; a run reads the file.

HistData's missing hours are drawn in when the hourly files are built (see Research
data below); weekends and holidays (Christmas, New Year's Day) have no bars, so
nothing is signalled or traded then. An hour still missing from any pair is dropped
from every pair, so all pairs run on one clock; the app's Data page shows how many
hours were drawn in and dropped. Across a gap, the next bar's return runs
from the last close, carry and cash interest accrue for the clock time that
passed, and a stop that the price gaps past fills at the open.

### Research data and the news engine

Like the candles, everything below is written into `currencydata_raw/` and stays off GitHub.
These tools need a few extra packages: `pip install histdata yfinance`.

- `python tools/fetch_histdata.py`: HistData's 1-minute bars (EUR/USD, GBP/USD, AUD/USD, USD/CAD,
  USD/JPY, USD/CHF, USD/HKD, USD/SGD, EUR/JPY), then `tools/build_hourly.py`, which writes the hourly
  files (1 Jan 2015 to 1 Nov 2026 in the current data). HistData misses whole hours, above all
  mid-February to July 2023 between 10:00 and 23:00 UTC, so each missing hour is drawn in, real data
  first: the course's hourly candle where a course file has it (put the course files in
  `currencydata_raw/course/`), EUR/JPY from EUR/USD x USD/JPY, and otherwise a straight line in price
  across the gap. The Data page counts the drawn-in hours per pair.
- `python tools/fetch_extra.py`: daily VIX and the CME futures volumes into `currencydata_raw/extra`.
- `python tools/fetch_macro.py`: CPI for the ten currencies and the date of every US CPI release
  into `currencydata_raw/macro`. Its first run takes a few hours, since it finds the old release
  dates one request at a time.

The app reads these into one feature store (`fxsim/research_data.py`), built once a day and kept
on disk; its model's daily bias drives the day-open strategy, and the Data page charts inflation by
economy. The news engine (`fxnews/`) starts with the app and logs eight news
feeds and GDELT into a small database in your user folder, shown live in the News study; `python -m fxnews` reads the feeds once and prints the top words (`--watch` keeps it running).

`python tools/make_architecture.py` draws the Architecture page's picture, and
`python tools/make_project_report.py` builds `docs/FX_Project_Report.pdf` (both need matplotlib;
the report also needs reportlab).

## Pipeline

```
data -> strategy blocks -> tuning -> estimation -> portfolio (optimizer + rebalance schedule) -> results
```

Every stage is a function in `fxsim/pipeline.py`, and each replaceable piece is a parameter:

| Piece | Default | Replace by |
|---|---|---|
| Strategy | blocks in `fxsim/strategies/` | adding a module there (below) |
| Tuner | `fxsim.tuning.tune` | `run_pipeline(..., tuner=...)` |
| Estimator | `fxsim.estimation.estimate_asset` | `estimator=...` |
| Optimizer | `fxsim.optimizer.optimize_weights` | `optimizer=...` |
| Rebalance schedule | `fxsim.portfolio.clock_schedule` | `schedule=...` |

### Adding a strategy

Drop a module into `fxsim/strategies/`. It is found and registered automatically; nothing else
changes. A signal strategy only needs a position per bar and the pairs it trades (the full
walk-through, with a strategy that has its own stops, is `docs/STRATEGY_GUIDE.md`):

```python
from dataclasses import dataclass
import numpy as np
from .base import PAIRS, SignalStrategy, register

@dataclass(frozen=True)
class Momentum(SignalStrategy):
    def signal(self, frame, pair, params, rates):
        (lookback,) = params
        return np.sign(frame["close"].pct_change(lookback).fillna(0)).to_numpy().astype(np.int8)

register(Momentum(key="mom", name="Momentum", short="Mom", description="Long after rises, short after falls.",
                  param_names=("lookback",), grid=((24,), (72,), (168,)), default=(72,),
                  pairs=PAIRS))   # the nine pairs
```

Each strategy is tuned once, with its pairs pooled, and the frozen parameters are shared by
those pairs. A strategy with its own state or stops subclasses `Strategy` and implements
`backtest()` instead, returning a `BacktestResult` as `SignalStrategy.backtest` does
(`fxsim/strategies/base.py`). For the built app, also add the module to `hiddenimports` in
`FXPortfolio.spec` and import it in `fxapp/compute.py` next to the others.

### Running it without the app

```python
from fxsim.data import align, build_market, load_available
from fxsim.pipeline import PipelineConfig, run_pipeline

frames = align(load_available()); market = build_market(frames)
cfg = PipelineConfig(strategies=("sma", "macd", "sma_macd", "carry"), pairs=tuple(frames),
                     tune_range=("2020-07-01", "2022-12-31"), est_range=("2023-01-01", "2023-12-31"),
                     sim_range=("2024-01-01", "2025-06-30"))
result = run_pipeline(market, frames, cfg)
```

The rates are the policy-rate history by default. `run_pipeline(..., rates={"USD": 4.33, "EUR": 2.0, ...})`
runs on constants instead (% a year; one value per bar also works), and idle cash then earns the USD one.

## Layout

```
run_fxapp.py         starts the desktop app
FXPortfolio.spec     builds it into dist/FXPortfolio/FXPortfolio.exe
fxapp/               the desktop app (Plotly Dash)
fxsim/               the engine: data, strategies, tuning, estimation, optimizer, portfolio
docs/                the working documents below, the team handover, and the plan (kept local)
research/            What Moves FX (HTML and PDF) and the news sources behind it
tools/               make_logo.py, fetch_rates.py
ratesdata/           policy_rates.csv: each central bank's policy rate changes since 2000
currencydata_raw/    the candle files (kept local)
build/, dist/        build output (kept local)
```

The working documents:

| File | What it holds |
|---|---|
| `docs/STRATEGY_GUIDE.md` | How to build a strategy, try it, and what it must beat to get money |
| `docs/HANDBACK.md` | What changed since the team handover, in short, and how we work in parallel |
| `docs/CHANGES.md` | Every change since the handover, in depth: what changed, why, the files, the effect on results, and how it was checked |
| `docs/OPEN_ITEMS.md` | Open questions and known problems, and the ones settled |
| `docs/APP_MAP.md` | The section-by-section review of the original Streamlit page, and the design of the desktop app |

`docs/Team_Handover.pdf` is Neel's handover of 25 Nov 2026, kept as he wrote it. Its results
are for his code at commit `bca0cdc` with all four strategies (SMA, MACD, Carry and Nelstein1),
except the "Rebalance interval" row, which is for SMA, Carry and Nelstein1: the default before
MACD was added. `docs/CHANGES.md` entries 4 and 19 give both versions. The app's results today
differ from both (entries 5–8). The Streamlit page and Nelstein1 it describes were removed on
30 Nov 2026 (entry 20); they are in the git history.

The code:

| File | What it does |
|---|---|
| `fxsim/data.py` | Finds the pairs from the candle files' names, loads them and aligns them on one time grid |
| `fxsim/rates.py` | Reads the policy-rate history and puts each currency's rate on the bar clock; the cash rate (USD) and its averages |
| `fxsim/pipeline.py` | The stages and their replaceable pieces; `run_pipeline` chains them; `optimizer_steps` compares the portfolio with a blind book that follows the same signals without the optimizer |
| `fxsim/strategies/` | Strategy blocks (SMA crossover, MACD crossover, SMA x MACD, trend-filtered carry), registered automatically; each lists the pairs it trades |
| `fxsim/runner.py` | Backtests any registered block by key |
| `fxsim/engine.py` | Backtest engine: next-open fills, trailing stop, transaction cost, volatility-scaled slippage, carry at each hour's rate gap, USD conversion |
| `fxsim/measures.py` | Return, risk and ratio measures, drawdown, trade statistics |
| `fxsim/tuning.py` | Grid search with walk-forward optimization and K-fold cross-validation |
| `fxsim/estimation.py` | Per-trade expected return and risk for each asset |
| `fxsim/optimizer.py` | Portfolio weights over open signals (best Sharpe, best Sortino, highest expected return, most reward under a risk cap, least risk above a reward floor); efficient frontier; the blind book's equal split |
| `fxsim/portfolio.py` | Margin-account simulation: scheduled rebalance checks, immediate exits, entries between checks into freed capital, one net position per pair, trade and fill logs, each position's average cost and what each sale realized |
| `fxapp/` | The desktop app (Plotly Dash): `app.py` routing, `compute.py` background runs and derived figures, `settings.py`, `theme.py`, `components.py`, `formulas.py` (the ƒx overlays), `diagrams.py` (the About page's diagrams), `charts.py` (the charts with trades on them, shared by Home, Optimizer and Strategy trades: daily when zoomed out, hourly when zoomed in), one module per page in `pages/`, `assets/style.css`, and the study write-ups in `studies/` |
| `run_fxapp.py` | Starts the desktop app in its own window (or `--no-window --port N`) |
| `FXPortfolio.spec` | PyInstaller build of the standalone app (`dist/FXPortfolio/FXPortfolio.exe`) |
| `tools/make_logo.py` | Draws the app's logo: `fxapp/assets/logo.svg` and `fxapp/assets/favicon.ico` (tab, window and exe icon) |
| `tools/fetch_rates.py` | Rebuilds `ratesdata/policy_rates.csv` from the BIS and the ECB |
| `research/What_Moves_FX.html` | Research report: which news moves FX, when, in which direction, with checks on our hourly data. Download it and open it in a browser; `What_Moves_FX.pdf` is a printable copy, and `news_research_sources.txt` lists the papers and links behind it |

The app's About page has two diagrams of how a run works and states every rule once.

Execution defaults (0.01% transaction cost per fill, 2.5% trailing stop,
slippage proportional to the volatility expected for each hour of the day,
rebalance check every 4 hours)
are in `fxsim/config.py` and can
be changed in the app's Settings. Interest rates are not a setting: they are the
policy-rate history above, charted on the app's Data page.
