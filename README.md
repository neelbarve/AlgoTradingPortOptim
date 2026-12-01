# AlgoTradingPortOptim

Simulated FX strategy portfolio: trading strategies' open signals on hourly
currency data are treated as portfolio assets. Exits and stop-losses close at
once; the portfolio checks whether to rebalance every 4 hours by default. Between
checks, a new signal can take the capital an exit freed (a sidebar switch, on by
default).

Work in progress. This is a basic working version of the whole pipeline.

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

The original Streamlit page, until the desktop app replaces it:

```bash
streamlit run app.py
```

### Build the standalone app

```bash
pip install -r requirements-build.txt
python -m PyInstaller --noconfirm FXPortfolio.spec
```

This makes `dist/FXPortfolio/FXPortfolio.exe`. Keep the folder together, since the exe
needs the `_internal` folder beside it: an exe moved or copied out of it fails with
"python314.dll not found". For a desktop icon, make a shortcut to it instead. (The
build deletes PyInstaller's working copy in `build/` for the same reason.) The candle files are bundled; a
`currencydata_raw` folder placed next to the exe is used instead. The exe takes
the same `--no-window --port` options. Its icon is the app's logo,
`fxapp/assets/favicon.ico`; `python tools/make_logo.py` redraws that and
`fxapp/assets/logo.svg` (the header's) from one set of numbers.

The app's pages are Home, Portfolio, Trades, Optimizer, Rebalancing, Strategy
trades, Tuning, Estimation, Data and Studies, plus the Settings and About menus.
It runs SMA, MACD and Carry; Nelstein1 is not part of the app. Settings apply
when you press "Run with these settings". A run takes about half a minute and
is kept, so switching pages is instant. The study write-ups are the markdown
files in `fxapp/studies/`. The Light | Dark switch in the header sets the theme
(dark until you pick one); the choice is kept in `%APPDATA%\FXPortfolio\prefs.json`.
Settings' number boxes take any typed value; their − and + move by each field's
step. The ƒx button beside a metric opens the formula behind it; the formulas are
in `fxapp/formulas.py`, written from the code that computes each number.

## Data

The data is not in this repository. Put the 1-hour candle files in
`currencydata_raw/`, named like `EURUSD_1h_2020-07-01_to_2025-06-30_UTC.csv`
with columns `timestamp, open, high, low, close, volume`.

Pairs: EUR/USD, GBP/USD, AUD/USD, USD/CAD, USD/JPY, and EUR/JPY once its file
is added.

Gaps are not filled in. Weekends and holidays (Christmas, New Year's Day) have
no bars, so nothing is signalled or traded then. An hour missing from any pair
is dropped from every pair, so all pairs run on one clock; the page's Data tab
shows how many hours were dropped. Across a gap, the next bar's return runs
from the last close, carry and cash interest accrue for the clock time that
passed, and a stop that the price gaps past fills at the open.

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
changes. A signal strategy only needs a position per bar:

```python
from dataclasses import dataclass
import numpy as np
from .base import SignalStrategy, register

@dataclass(frozen=True)
class Momentum(SignalStrategy):
    def signal(self, frame, pair, params, rates):
        (lookback,) = params
        return np.sign(frame["close"].pct_change(lookback).fillna(0)).to_numpy().astype(np.int8)

register(Momentum(key="mom", name="Momentum", short="Mom", description="Long after rises, short after falls.",
                  param_names=("lookback",), grid=((24,), (72,), (168,)), default=(72,)))
```

A strategy with its own state or stops subclasses `Strategy` and implements `backtest()` instead
(see `fxsim/strategies/nelstein.py`).

### Running it without the page

```python
from fxsim.data import align, build_market, load_available
from fxsim.pipeline import PipelineConfig, run_pipeline
from fxsim.config import PLACEHOLDER_RATES

raw, _ = load_available(); frames = align(raw); market = build_market(frames)
cfg = PipelineConfig(strategies=("sma", "carry", "nelstein"), pairs=tuple(frames),
                     rates=tuple(PLACEHOLDER_RATES.items()), tune_range=("2020-07-01", "2022-12-31"),
                     est_range=("2023-01-01", "2023-12-31"), sim_range=("2024-01-01", "2025-06-30"))
result = run_pipeline(market, frames, cfg)
```

## Layout

```
run_fxapp.py         starts the desktop app
FXPortfolio.spec     builds it into dist/FXPortfolio/FXPortfolio.exe
app.py               the original Streamlit page, until the desktop app replaces it
fxapp/               the desktop app (Plotly Dash)
fxsim/               the engine: data, strategies, tuning, estimation, optimizer, portfolio
docs/                the working documents below, the team handover, and the plan (kept local)
research/            What Moves FX (HTML and PDF) and the news sources behind it
tools/               make_logo.py
currencydata_raw/    the candle files (kept local)
build/, dist/        build output (kept local)
```

The working documents:

| File | What it holds |
|---|---|
| `docs/CHANGES.md` | Every change since the handover, in depth: what changed, why, the files, the effect on results, and how it was checked |
| `docs/OPEN_ITEMS.md` | Open questions and known problems, and the ones settled |
| `docs/APP_MAP.md` | The section-by-section review of the original page, and the design of the desktop app |

The code:

| File | What it does |
|---|---|
| `app.py` | Streamlit page: one tab per pipeline stage |
| `fxsim/data.py` | Loads the candle files and aligns the pairs on one time grid |
| `fxsim/pipeline.py` | The stages and their replaceable pieces; `run_pipeline` chains them |
| `fxsim/strategies/` | Strategy blocks (SMA crossover, MACD crossover, trend-filtered carry, Nelstein1), registered automatically |
| `fxsim/runner.py` | Backtests any registered block by key |
| `fxsim/seasonality.py` | Seasonal models per pair (hour, day, weekly cycles; SARIMA), chosen by AIC/BIC |
| `fxsim/study.py` | Nelstein1 robustness study: holdout, bias checks, benchmarks, overfitting |
| `fxsim/engine.py` | Backtest engine: next-open fills, trailing stop, transaction cost, volatility-scaled slippage, carry, USD conversion |
| `fxsim/measures.py` | Return, risk and ratio measures, drawdown, trade statistics |
| `fxsim/tuning.py` | Grid search with walk-forward optimization and K-fold cross-validation |
| `fxsim/estimation.py` | Per-trade expected return and risk for each asset |
| `fxsim/optimizer.py` | Portfolio weights over open signals; efficient frontier |
| `fxsim/portfolio.py` | Margin-account simulation: scheduled rebalance checks, immediate exits, entries between checks into freed capital, one net position per pair, trade and fill logs |
| `fxapp/` | The desktop app (Plotly Dash): `app.py` routing, `compute.py` background runs and derived figures, `settings.py`, `theme.py`, `components.py`, one module per page in `pages/`, `assets/style.css`, and the study write-ups in `studies/` |
| `run_fxapp.py` | Starts the desktop app in its own window (or `--no-window --port N`) |
| `FXPortfolio.spec` | PyInstaller build of the standalone app (`dist/FXPortfolio/FXPortfolio.exe`) |
| `tools/make_logo.py` | Draws the app's logo: `fxapp/assets/logo.svg` and `fxapp/assets/favicon.ico` (tab, window and exe icon) |
| `research/What_Moves_FX.html` | Research report: which news moves FX, when, in which direction, with checks on our hourly data. Download it and open it in a browser; `What_Moves_FX.pdf` is a printable copy, and `news_research_sources.txt` lists the papers and links behind it |

The page's Methodology tab has a block diagram and every rule.

Execution defaults (0.01% transaction cost per fill, 2.5% trailing stop,
slippage proportional to the volatility expected for each hour of the day,
rebalance check every 4 hours)
are in `fxsim/config.py` and can
be changed in the page's sidebar. Interest rates there are placeholders, not
data.
