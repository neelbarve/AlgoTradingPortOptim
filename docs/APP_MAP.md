# App map

A section-by-section review of the app: the sidebar and the 12 tabs. For each section, the map
records what it does now and the changes Austin decides. Once the map is final, the app moves
out of Streamlit onto Plotly Dash, the package LiquidityPred's app runs on, with a very different
design.
Changes that get made are logged in `CHANGES.md`; open questions stay in `OPEN_ITEMS.md`.

**Which run the figures describe.** Sections 1–4 and the Optimizer page counts were measured on
Neel's code, before entries between checks (`CHANGES.md` entry 5), after-cost estimates
(entry 6), hour-following slippage (entry 7) and walk-forward tuning (entry 8). They describe
his behaviour, which the app can no longer reproduce. The current default (1 Dec, `CHANGES.md`
entry 34, on the real policy rates) gives $127,895.91 (+27.90%), Sharpe 0.77, 242 trades, 607 fills and $14,144.17
in costs, and holds 2 of the 20 strategy–pairs (SMA x MACD and Carry on USD/JPY), the only two that send
signals. Figures from section 5 on are measured as the code
stood when each section was reviewed, on the placeholder interest rates until entry 34.

## Final app

Every section has been reviewed (29 Nov). The two drafts, the About page (section 4) and the
reworked currency section (section 10), were completed by Claude at Austin's request. The app
will be built on Plotly Dash, the package LiquidityPred runs on, with its own design.

**Built (29 Nov): the app itself, for finishing touches.** It's a Dash app in `fxapp/`, started
by `run_fxapp.py` and built as `dist/FXPortfolio/FXPortfolio.exe` (`FXPortfolio.spec`; see the
README and `CHANGES.md` entry 9). Every page and menu below is in it. Its default run (SMA, MACD and
Carry, no Nelstein1) gave $99,840 (−0.16%), Sharpe −0.31, 128 trades and 549 fills; since
entry 25 it gave $99,665 (−0.33%) with 356 fills; with SMA x MACD (entry 32), $99,696 with 975 fills; on the real
policy rates (entry 34), $127,896 (+27.90%) with 607 fills. An earlier
design-canvas mockup on claude.ai was superseded by it and deleted (30 Nov).

**Finishing touches done (30 Nov, `CHANGES.md` entries 10 to 12):**
- The page tabs' labels are centered in their tabs.
- A Light | Dark switch in the header sets the theme and is remembered between launches. The app
  starts dark until a theme is picked.
- Settings' number boxes take any typed value; their − and + still move by each field's step.
- "Run with these settings" and Tuning picks now apply. Before, they reloaded the page, which put
  the settings back to the defaults.
- A logo (two price lines crossing on a blue tile) in the header, on the browser tab, and as the
  exe's and window's icon.
- Rebalancing's equity chart: your setting in orange, the other intervals as one faint blue group
  (was nine shades of blue too close to tell apart).
- A ƒx button beside every metric (Sharpe, Sortino, Calmar, profit factor, the estimates, the
  tuning scores, the objectives, and the rest) opens its formula, drawn as math, with this run's
  numbers (`CHANGES.md` entry 16). 97 places in all.
- The order blotter is now called **Orders sent to market**, and every dollar figure shows cents
  ($50.00, not $50): tiles, text, tables, chart axes and hovers (`CHANGES.md` entry 17).

**Finalize items done (30 Nov, `CHANGES.md` entries 20 to 22):**
- The Streamlit page (`app.py`) is removed, along with what went with Nelstein1 (`nelstein.py`,
  `study.py`, per-pair tuning, own stops, numba, the study tab) and what only the Streamlit page
  used (`fxsim/seasonality.py`, statsmodels, streamlit). They are in the git history.
- The pairs come from the data folder; `config.PAIRS` is gone, and each strategy file lists its
  pairs (section 11). EUR/JPY was dropped first (entry 18).
- The About page's two diagrams are drawn as SVG (`fxapp/diagrams.py`).

**Home equity chart improved (1 Dec, `CHANGES.md` entry 29).** Austin picked three of the pitched
ideas: comparison lines to switch on (the blind book and idle cash), hourly detail when zoomed in,
and trade markers whose hover gives what each sale realized. He added that the Optimizer chart
should show entries too and the Strategy trades chart should get the same features, "you can
standardize this across all three". All three now use one builder, `fxapp/charts.py`.

**Still to do when finalizing:**
- Austin's finishing touches.

**Pages**

| Page | Built from | Section |
|---|---|---|
| Home | Overview: heading, eight tiles in two rows of four (entry 33), and the equity chart with its trades (hover a day for them), the blind book (with its trades) and idle cash to switch on, daily when zoomed out and hourly when zoomed in. Gains green, losses red, as everywhere (entry 30). Click a day with trades to open them in their list (entry 35). Nothing below the chart. | 1 |
| Portfolio | The account view without its trade and optimizer parts, plus a reworked currency-exposure section (USD and every currency shown). Net P&L by month in place of the equity curve, which is on Home (entry 35) | 2, 10 |
| Trades (new) | Trade and fill statistics: the Portfolio tab's Trades block and order blotter (now "Orders sent to market"), including entries between checks; each trade's average cost (1 Dec). Filters above each table and a CSV download of the rows shown; opens on the trades picked by a click on Home's chart (entry 35) | 2 |
| Optimizer (new) | First, the portfolio against a blind book that follows the same signals without the optimizer (added 1 Dec, below). Then trades opened late or closed by checks, fills sent at a check by cause, signals never held; the rebalance log and efficient frontier. Links to its sections under the title; a click on its chart lists that day's signals in the every-signal table (entry 35) | 2, Optimizer page |
| Rebalancing | The interval comparison, with an average-leverage column and no "Reading it" caption; tiles for best total return, best Sharpe, lowest costs, smallest max drawdown and your setting. Each interval's equity against your setting's, in place of the equity curves (entry 35) | 3 |
| Strategy trades | As it is now, without Nelstein1. A click on its chart lists that day's trades (entry 35) | 5 |
| Tuning | As it is now (walk-forward picks), plus each strategy's walk-forward out-of-sample Sharpe | 8 |
| Estimation | The chart plots the number that decides, with ±2 standard-error bars | 9 |
| Data | As it is now; no source line, no missing-pair list. Since entry 34 also each currency's policy rate over the data, with where it comes from | 11 |
| Studies (new) | Markdown write-ups: Seasonality (kept simple) and What_Moves_FX | 7 |

**Menus**

- **About:** the sidebar's About box, plus the Methodology and Assumptions tabs rethought into one
  page: each rule stated once, and one "Not real yet" list of placeholders (sections 4 and 12).
- **Settings:** every other sidebar control (section 0). Since entry 35 it warns under the dates when the periods
  overlap or the simulation comes first (so does every results page), and marks the form "Changed: not run yet"
  when it differs from the run on screen. The interest-rate boxes and the cash rate
  went with entry 34: rates are the policy-rate history, and idle cash earns the USD rate.

**Across the app**

- **No Nelstein1:** the strategy, its study, numba, and the per-pair tuning and own-stops code all
  go (see "No Nelstein1 in the final app").
- **Pairs come from the data** (section 11): no fixed pair list; each strategy file lists the
  pairs it has a strategy for.
- **The "Replaceable blocks" developer note** moves to the README only (section 12).

## Optimizer page (decided 29 Nov)

All numbers are for the default run. Every trade opens at a check, because entries wait for one.

- **Trades opened by rebalancing:** the 356 trades opened at a later check than the first one
  after their signal, so the optimizer chose when to buy. 292 of them buy back the same signal
  after the optimizer dropped it; 64 are a signal's first holding. The 1,235 trades opened at the
  first check after their signal are not counted; they are on the Trades page. (Decided when the
  count read 588; see the correction note in section 1.)
- **Trades closed by rebalancing:** the 382 trades the optimizer gave zero weight ("rebalanced
  out").
- **Fills:** every fill sent at a check, with what caused it shown. Exits the optimizer chose are
  kept apart from strategy exits that happened to land on a check bar. The 24 trailing stops that
  fill inside a check bar are not sent by the check and are left out.

  | Fill sent at a check | Fills | Costs |
  |---|---|---|
  | Resize only (no trade starts or ends) | 1,614 | $1,359 |
  | Entry only, at the first check after its signal | 494 | $2,299 |
  | Entry only, late (the optimizer's timing) | 29 | $196 |
  | Two entries on one pair, one on time and one late | 211 | $1,352 |
  | Optimizer exit, netted with an entry on the same pair | 297 | $2,196 |
  | Strategy exit that landed on a check, alone | 36 | $124 |
  | Strategy exit that landed on a check, netted with entries or an optimizer exit | 213 | $2,853 |
  | **Total** | **2,894** | **$10,381** |

  The other 954 fills ($5,370) happen away from a check: 863 strategy exits at the open of a bar
  with no check, 86 trailing stops (62 of them in a bar with no check) and 5 closes at the end of
  the simulation.
- **Signals never held:** shown. Of the 2,618 signals, 1,319 were never held. They are counted in
  two groups: 1,146 were open at a check and got zero weight (the optimizer's choice), and 173
  closed before any check came (the schedule's effect).

  Found later (Portfolio review): 1,021 of the 1,146 belong to the 11 strategy–pairs whose
  estimated return is not positive. The optimizer only considers signals with a positive estimate
  (`fxsim/optimizer.py` line 83), so those were never eligible. Only 125 were eligible and still
  got zero weight. Of the 173 that closed before a check, 122 were eligible.

- **Entries between checks** (added 29 Nov; 504 on the default run): not on the Optimizer page,
  which stays about the checks. They go on the Trades page. Their fills are sent away from a
  check, so the fill definition above already leaves them out.

Found while counting: the optimizer never closes a trade for portfolio reasons. Every one of the
382 "rebalanced out" closings is a switch to the other side of the same pair, in the same order,
under the opposite-signal rule (D4 in `OPEN_ITEMS.md`): only the side with the higher estimated
return may be held. The 382 closings appear in 371 fills.

## Optimizer against the blind book (decided 1 Dec)

Austin: positions should have a running cost, "including hypothetical positions, that way the
optimizer tab can show how the optimizer effected P&L over just following strats blindly". By
running cost he means a position's average cost: "price paid at entry in total for the position −
P&L + reentries etc". Decided with him (`CHANGES.md` entry 26):

- **The blind book** trades only the signals the portfolio gets (the qualifying strategy–pairs), in
  the same account with the same costs, carry and interest. Each signal is bought at its own fill;
  the leverage cap is split equally among the signals open and reset whenever one opens or closes.
  No checks, no estimates, no resizing for drift.
- **Average cost** is the break-even price: what was paid, plus adds, minus what sales took out,
  with costs and carry, per unit held. A position is one signal's life, however often it is resized,
  dropped or bought back. A sale realizes the sold units' share of the position's P&L so far.
- **The section, at the top of the Optimizer page:** tiles for each book's P&L, the optimizer's
  effect and each book's costs; both books' equity with a dot at every sale, whose hover gives what
  it realized ("I want charts to show P&L from trades as it happens when hovered over exits and
  sells"); the gap day by day; the gap by cause as a waterfall of runs from the blind book to the
  portfolio, one rule at a time (checks first, weights last); costs by what the position did; a
  table by strategy–pair; a table of every signal; and a chart of one signal (click a row): the
  price, both books' average costs, every buy and sale, and both sizes.
- **Extras:** an average cost column on the Trades page, and the signal chart.

On the default run the blind book ends at $92,328.62 (−7.67%) and the portfolio at $99,665.06, so
the optimizer is worth +$7,336.44: +$873.69 from waiting for checks, −$261.05 from entries between
checks, +$65.79 from resizing on drift and +$6,658.01 from its weights. Adding the weights first
instead makes them +$6,063.45.

## Rebalancing design (settled 29 Nov)

**Decided: keep the scheduled checks** as built (every 4 hours by default, adjustable in Settings).
The question was whether to also rebalance between checks whenever an open position gets an exit
signal or a position that isn't open gets an entry signal, if signals turned out to be few.
They are not few, and rebalancing on every signal is what the 1-hour setting already does.

**Added later (29 Nov):** new signals may now enter between checks, taking the capital that exits
freed (section 3, Decided changes). Checks still run on the clock; only entries into freed
capital stop waiting for them.

**How it works now.** Exits never wait: a strategy exit closes the position at the next bar's
open, and stops close inside the bar. What waits for the next scheduled check is putting the
freed weight back to work and entering new signals.

**Signals generated** (defaults, simulation 2024-01-01 to 2025-06-30: 9,323 hourly bars, 78
weeks). A signal is one strategy position on one pair, from entry to exit.

| Strategy | Signals | Per week | Median hours held | Mean hours held | Under 4 h |
|---|---|---|---|---|---|
| MACD | 1,501 | 19.2 | 29 | 44 | 162 |
| Nelstein1 | 523 | 6.7 | 32 | 103 | 39 |
| SMA | 319 | 4.1 | 154 | 202 | 4 |
| Carry | 275 | 3.5 | 7 | 78 | 111 |
| **All** | **2,618** | **33.6** | | | **316** |

- By pair, MACD is spread evenly (290–315 each) and SMA too (57–71). Nelstein1 is mostly USD/JPY
  (277), then EUR/USD (108) and USD/CAD (80). Carry trades only EUR/USD, USD/CAD and USD/JPY: at
  the placeholder rates, AUD and GBP are within 0.5 points of USD, below the carry threshold.
- The strategies are almost always in the market: 15–16 of the 18 possible signals are open in a
  typical hour (max 18), and there is no hour with none open.
- Entries and exits happen on 2,676 of the 9,323 bars (29%): the median gap between signal events
  is 2 hours, the mean 3.5, the longest 30.
- Of the 2,411 four-hour checks, 1,588 had an entry or exit since the previous check.

**Rebalancing at every entry and exit is close to an existing setting.** With hourly bars, a
1-hour check fires on every bar but only acts when a signal opened or closed (or leverage drifted
above the cap). That is rebalancing on signal events. From the Rebalancing tab:

| Check every | Rebalances | Total return | Sharpe | Costs |
|---|---|---|---|---|
| 1 hour (about every signal event) | 2,606 | −23.75% | −1.93 | $17,581 |
| 4 hours (default) | 1,572 | −20.29% | −1.72 | $15,751 |

## Status

| # | Section | `app.py` lines | Status |
|---|---|---|---|
| 0 | Sidebar | 235–355 | Decided |
| 1 | Overview | 508–541 | Decided |
| 2 | Portfolio | 542–662 | Decided |
| 3 | Rebalancing | 1531–1621 | Decided |
| 4 | Methodology | 663–851 | Decided (About page spec complete) |
| 5 | Strategy trades | 852–969 | Decided |
| 6 | Nelstein1 study | 970–1530 | Dropped (no Nelstein1) |
| 7 | Seasonality | 1622–1709 | Decided |
| 8 | Tuning | 381–485 | Decided |
| 9 | Estimation | 1710–1764 | Decided |
| 10 | Currency risk | 1765–1795 | Decided (spec complete) |
| 11 | Data | 1796–1830 | Decided |
| 12 | Assumptions | 1831–1890 | Decided |

`app.py` is 1,890 lines (line numbers as of the latest `CHANGES.md` entry). Lines 1–234 hold chart styling, formatting helpers and the cached
computations; lines 486–507 run estimation and the simulation that several tabs share. The
Tuning tab is computed first because everything after it uses its frozen parameters. The
Nelstein1 study is the largest section, at about 560 lines.

## 0. Sidebar

### As it stands

Top to bottom:

| Group | Control | Default | Range | Feeds |
|---|---|---|---|---|
| About (collapsed) | Description, a live summary of the settings, founders, affiliation | | | Text only |
| — | Strategies | SMA, MACD, Carry, Nelstein1 (all) | any of the 4 | Every tab |
| — | Pairs | All 5 loaded pairs | any loaded pair | Every tab |
| Periods (open) | Tuning | 2020-07-01 to 2022-12-31 | within the data | Tuning, Nelstein1 study |
| | Estimation | 2023-01-01 to 2023-12-31 | within the data | Estimation, portfolio |
| | Simulation | 2024-01-01 to 2025-06-30 | within the data | Overview, Portfolio, Rebalancing, Currency risk, Nelstein1 holdout |
| Execution and costs (open) | Transaction cost per fill | 0.010% | 0–1%, step 0.005 | Every backtest, tuning included |
| | Slippage (× hourly volatility) | 0.05 | 0–2, step 0.01 | Every backtest |
| | Trailing stop (%, 0 = off) | 2.5 | 0–20, step 0.25 | SMA, MACD, Carry |
| | Take-profit (%, 0 = off) | 0 (off) | 0–20, step 0.25 | SMA, MACD, Carry |
| Tuning (collapsed) | Objective | Sharpe | 9 measures: total and annualized return, std, downside deviation, max drawdown, CVaR, Sharpe, Sortino, Calmar | Tuning, Nelstein1 study |
| | Walk-forward training window | 12 months | 3–36 | Tuning |
| | Walk-forward test block | 3 months | 1–12 | Tuning |
| | K-fold folds | 5 | 2–10 | Tuning |
| | K-fold embargo | 48 bars | 0–500 | Tuning |
| Portfolio (collapsed) | Starting capital | $100,000 | $1,000–$1bn | Portfolio |
| | Leverage cap | 2× | 0.5–50 | Portfolio, estimation |
| | Cash rate on idle equity | 4.00% a year | 0–20 | Portfolio, Sharpe ratios |
| | Objective | Best Sharpe, held at the leverage cap | Sharpe / most reward under a risk cap / least risk above a reward floor | Portfolio |
| | Check for rebalancing every | 4 hours | 1, 2, 4, 6, 8, 12, 24, 30, 48 h | Portfolio |
| | Enter new signals between checks (added 29 Nov) | On | on / off | Portfolio |
| | Risk cap (per-trade std, % of equity) | 1.00 | 0.05–20; active only for "most reward" | Portfolio |
| | Reward floor (per-trade return, % of equity) | 0.020 | 0–5; active only for "least risk" | Portfolio |
| | Max net exposure per currency | equal to the leverage cap | 0.1–50 | Portfolio |
| | Smallest resize worth trading | 1% of equity | 0–20 | Portfolio |
| Interest rates (collapsed) | One constant per currency | USD 4.33, EUR 2.00, GBP 4.25, AUD 3.85, CAD 2.75, JPY 0.50 | −5 to 30 | Carry in every backtest; the Carry strategy's signal |

### Notes on how it works now

- The rebalance help text says checks "fall on UTC clock hours divisible by this number". That is
  true for 1–24 hours. For 30 and 48 hours, checks are counted from midnight UTC on the
  simulation's first day: 30 h gives 00:00, then 06:00 the next day, then 12:00 the day after;
  48 h gives every other midnight. The Assumptions tab words it correctly.
- The currency cap defaults to the leverage cap, so at defaults it never binds (P4).
- There are two USD rates: idle cash earns 4.00% (Portfolio), while carry uses USD 4.33%
  (Interest rates).
- The trailing stop and take-profit don't apply to Nelstein1, which sets its own stops. The
  sidebar says so only inside the About box.
- Streamlit reruns the whole page on any change. Changing a cost, a rate, a period or a tuning
  setting re-tunes every strategy before anything else redraws. A full default run takes about
  50 seconds.
- The founders' one-line descriptions (`FOUNDERS` in `fxsim/config.py`) are empty.
- The rebalance interval and leverage cap can both be changed, but they sit in the Portfolio group,
  which starts collapsed, so they are easy to miss. Every mention of them in the app follows the
  setting. `README.md` (opening paragraph) states "every 4 hours" as if it were fixed.
- The 2× leverage default is written twice, in `app.py` (the sidebar input) and in
  `fxsim/pipeline.py` (`PortfolioSettings`). `fxsim/config.py` has no constant for it, though
  the 4-hour default lives there (`REBALANCE_HOURS`).

### Decided changes

- In the final app, the About box becomes the **About** menu.
- Every other sidebar control (Strategies, Pairs, Periods, Execution and costs, Tuning,
  Portfolio, Interest rates) goes into the **Settings** menu.

## 1. Overview

### As it stands

Above the tabs, on every tab, are the page title, a one-line caption ("…All times are UTC, all
results in USD.") and a warning if the tuning, estimation and simulation periods overlap.

The Overview tab itself, top to bottom:

- **Heading:** "Simulation result", then the simulation period, starting capital and leverage
  cap.
- **Eight tiles in two rows:**
  - Final equity, Total return, Max drawdown, Sharpe.
  - Trades taken, Win rate, Fills sent to market, Costs paid.
- **Portfolio equity chart:** hourly equity with a dotted line at the starting capital.
- **Missing-file notice:** "Not loaded yet: EURJPY…", shown while a pair in `config.PAIRS` has
  no file.
- **Tab guide:** a table naming the other tabs and what each shows.

### Notes on how it works now

- On defaults the tiles read $79,706, −20.29%, 22.36%, −1.72, 1,591 trades, 31%, 3,848 fills
  and $15,751.
- The Sharpe tile subtracts the cash rate (4% by default) from the portfolio's hourly returns.
- The same equity chart appears again on the Portfolio tab.
- The tab guide lists 10 of the other 11 tabs and leaves out Assumptions. Its order differs from
  the tab bar: the guide puts Strategy trades after Nelstein1 study and Seasonality, while the tab
  bar puts it before them.
- The Overview reads from the shared simulation run (`app.py` lines 486–507). Nothing on it is
  computed separately.
- **Trades vs fills.** A trade is one strategy's position on one pair, from entry to exit; win
  rate and P&L per trade are measured on trades. A fill is one order the account sends to market;
  costs are charged per fill. On defaults, the 1,591 trades have 3,182 entries and exits, which
  netting packs into 2,234 fills. Resizes add 1,614 more:

  | Fills | Count | Notional traded | Costs | Share of costs |
  |---|---|---|---|---|
  | Trade exit at a bar's open | 899 | $35.4m | $5,298 | 34% |
  | Trade entry | 734 | $25.1m | $3,848 | 24% |
  | One trade's exit and another's entry on the same pair, netted into one order | 510 | $33.5m | $5,050 | 32% |
  | Trailing stop inside a bar | 86 | $1.0m | $196 | 1% (with the 5 below) |
  | Closed at the end of the simulation | 5 | | | |
  | Resize only: no trade starts or ends | 1,614 | $9.2m | $1,359 | 9% |
  | **Total** | **3,848** | | **$15,751** | |

  Resizes are 42% of fills but 9% of costs, since the average resize is about $5,700 against
  $34,000–$66,000 for the other kinds. Of the 1,591 trades, 382 (24%) were ended by the optimizer
  dropping them ("rebalanced out") rather than by the strategy's own exit.
- **What rebalancing does to trades** (defaults). Every entry waits for a rebalance check, so every
  trade opens at one.

  | Trade opened at | Closed by the optimizer | Closed by the strategy, a stop or the end | All |
  |---|---|---|---|
  | The first check after its signal appeared | 86 | 1,149 | 1,235 |
  | A later check (the optimizer passed at first, or had dropped it) | 296 | 60 | 356 |
  | **All** | **382** | **1,209** | **1,591** |

  Of the 356 later-check openings, 292 buy back the same signal after the optimizer dropped it,
  and 64 are a signal's first holding after the optimizer passed on it at its first check. The 356
  come from just 123 signals. Of the 2,618 strategy signals in the simulation, 1,299 were held at
  some point and 1,319 never were: 1,146 were open at a check but got no weight, and 173 closed
  before any check came.
- **Fills and rebalancing** (defaults). 2,918 of the 3,848 fills are sent at a rebalance check,
  but that count includes strategy exits that happen at a check bar by coincidence. Counting only
  what the optimizer chose gives 2,312 fills: 1,614 resizes plus 698 fills that open a late trade
  or close a trade the optimizer dropped. Those fills cost $7,194 of the $15,751.
- *Counts corrected 29 Nov.* The first script linked a trade to the wrong signal when one signal
  on a strategy–pair exited on the same bar the next one entered. That had given 588 late
  openings, 447 buy-backs and 1,484 signals never held.

### Decided changes

- In the final app, the Overview becomes the **Home** page.
- **Fills stays** on it.
- The equity chart will be improved later.
- The heading and the eight tiles stay as they are.
- **Nothing below the chart carries over:** the missing-file notice and the tab guide are dropped.
  The notice is the only place that lists missing pair files from what is actually loaded
  (`app.py` line 525). The Assumptions tab's EUR/JPY row is fixed text. To revisit with the Data
  tab (section 11).
- Two new pages are added, **Trades** and **Optimizer** (see Final app).

## 2. Portfolio

### As it stands

Top to bottom:

- **Heading and one paragraph:** "Portfolio simulation", the objective, the check interval, and
  the rules in brief (exits and stops close at once, one net position per pair), pointing to the
  Methodology tab.
- **Seven measure tiles:** total return, annualized return, standard deviation, max drawdown,
  Sharpe, Sortino, Calmar.
- **Six money tiles:** final equity, price P&L, carry, interest on idle equity, slippage paid,
  transaction costs paid.
- **Equity curve:** the same chart as the Overview.
- **Drawdown chart** and a caption: the deepest drawdown and its date, the longest stretch below
  a previous peak, and how far below the peak the account ends.
- **Equity curve by pair:** each pair's cumulative net P&L after costs, daily.
- **Position in each pair** (× equity; long positive, short negative), with a caption giving
  average and peak leverage and the hours spent above the cap.
- **Trades:** one sentence, seven tiles (trades, win rate, profit factor, average win, average
  loss, net P&L per trade, average hours held), a table with one row per trade (strategy · pair,
  side, entry and exit time, hours held, entry and exit price, exit reason, largest size, price
  P&L, carry, costs, net P&L), and a caption counting exits by reason.
- **Rebalance log:** the heading counts rebalances and those flagged unreachable. The table has
  time, trigger, open signals, old and new weights, expected return, risk, unreachable, and note.
- **Order blotter** (collapsed): every fill, with time, pair, side, notional, price, slippage,
  transaction cost and reason.
- **Efficient frontier** at the latest rebalance that held a position, with the chosen point
  marked and a caption listing what was held.

### Notes on how it works now

Figures are for the default run.

- **Tiles:** total return −20.29%, annualized −14.09%, standard deviation 10.50%, max drawdown
  22.36%, Sharpe −1.72, Sortino −2.37, Calmar −0.63. Final equity $79,706. Price P&L −$7,175,
  carry +$2,448, interest +$184, slippage $5,328, transaction costs $10,423.
- **Where the loss comes from:** before costs, the account lost $4,543 (price, carry and interest
  together). Costs of $15,751 make up the rest of the $20,294 loss, and two-thirds of the costs
  are transaction costs.
- **Interest is small** ($184) because the account sits near the leverage cap (1.91× on average),
  so almost no equity is idle.
- **Drawdown:** the deepest point is the last day (2025-06-30). The account is below a previous
  peak for 385 of the run's 388 days. The caption calls these "trading days"; each is 24 trading
  hours.
- **Leverage above the cap:** 3,574 of 9,323 hours (38%), peaking at 2.05×, because the cap is
  enforced only at rebalances. The caption says so. Most of it is small: the median overshoot is
  0.005×, and only 326 hours go above 2.02×. That is the point where a check steps in, since
  drift smaller than the smallest resize (1% of equity) is left alone.
- **USD/CAD is never traded.** Its lines in both by-pair charts are flat at zero. The optimizer
  only considers signals whose estimated return is positive (`fxsim/optimizer.py` line 83), and
  every USD/CAD strategy's estimate from 2023 is negative. The same rules out all five SMA pairs
  and Nelstein1 on USD/JPY. 11 of the 20 strategy–pairs are never held. The 9 that are: MACD on
  EUR/USD, GBP/USD, AUD/USD and USD/JPY; Carry on EUR/USD and USD/JPY; Nelstein1 on EUR/USD,
  GBP/USD and AUD/USD. (Carry has no signals on GBP/USD or AUD/USD at all.)
- **By pair at the end:** AUD/USD −$10,728, GBP/USD −$7,925, EUR/USD −$3,014, USD/JPY +$1,189,
  USD/CAD $0.
- **Trades:** 1,591, win rate 31%, profit factor 0.82, average win $186, average loss −$100, net
  P&L per trade −$12.87, 47 hours held on average. Exits: 1,118 by signal, 382 rebalanced out, 86
  trailing stop, 5 end of simulation.
- **Rebalance log:** 1,572 rebalances, none flagged unreachable, and the Note column is blank on
  every row. On average 15.6 signals were open at each one.
- **The frontier is one snapshot:** the last rebalance that held something, 2025-06-30 20:00 UTC,
  the simulation's final day. 15 signals open, 6 held: MACD EUR/USD 0.36×, GBP/USD 0.62×,
  AUD/USD 0.44×, USD/JPY 0.49×; Nelstein1 EUR/USD 0.09×, AUD/USD 0.01×.
- **Overlap with other pages:** final equity, total return, max drawdown, Sharpe and the equity
  curve repeat the Overview (Home). The trade tiles, trade table and order blotter are what the new
  Trades page is for. The rebalance log and the frontier are about the optimizer.
- The paragraph says the account re-optimizes "when they [the open signals] have changed". It also
  re-optimizes when leverage drifts above the cap.
- Every order sent at a bar's open is logged in the blotter with reason "rebalance", including
  strategy exits and new entries, because they are netted into one order per pair
  (`fxsim/portfolio.py`, `market_fill(..., "rebalance")`). Only stops and targets inside a bar carry
  their own reason.

### Decided changes

- **To the Trades page:** the Trades block (seven tiles, the trade table, the exit counts) and the
  order blotter.
- **To the Optimizer page:** the rebalance log and the efficient frontier.
- **Everything else stays,** repeats included: the paragraph, all 13 tiles, the equity curve, the
  drawdown chart, the by-pair P&L and the positions chart. The Portfolio page remains a complete
  view of the account on its own.

## 3. Rebalancing

### As it stands

The same portfolio is run once for each check interval (1, 2, 4, 6, 8, 12, 24, 30 and 48 hours).
Nothing else changes. The nine runs take about 10 seconds on top of the main run. Top to bottom:

- **Heading and one paragraph:** "How often to check for rebalancing", the period, and the point
  that exits and stops never wait for a check.
- **Four tiles:** best total return, best Sharpe, worst total return (each names the interval),
  and "Your setting".
- **Four small charts** (two by two): total return, Sharpe, max drawdown and costs by interval,
  with the selected interval marked in orange. The intervals sit evenly spaced along the x-axis,
  not to scale.
- **Equity curve at each interval:** nine daily lines, lighter for more frequent checks, the
  selected one thicker.
- **Table:** one row per interval with final equity, total return, Sharpe, max drawdown,
  rebalances, fills, trades, costs and hours over the leverage cap.
- **"Reading it" caption:** the rank correlations of costs and of returns with the interval, and
  a caution against trusting a single best interval.

### Notes on how it works now

Figures are for the default run.

With the switch off (Neel's behaviour):

| Every | Total return | Sharpe | Max drawdown | Rebalances | Fills | Trades | Costs | Resize costs | Signals closed before a check | Average leverage | Hours over cap |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 hour | −23.75% | −1.93 | 25.86% | 2,606 | 4,271 | 1,812 | $17,581 | $1,908 | 0 | 2.00× | 4,455 |
| 2 hours | −25.61% | −2.07 | 27.55% | 2,135 | 4,278 | 1,720 | $16,472 | $1,630 | 67 | 1.97× | 4,131 |
| 4 hours | −20.29% | −1.72 | 22.36% | 1,572 | 3,848 | 1,591 | $15,751 | $1,358 | 173 | 1.91× | 3,574 |
| 6 hours | −21.11% | −1.81 | 23.39% | 1,238 | 3,548 | 1,517 | $15,060 | $1,157 | 231 | 1.85× | 3,088 |
| 8 hours | −17.86% | −1.59 | 20.01% | 1,042 | 3,302 | 1,454 | $14,701 | $1,039 | 323 | 1.82× | 2,968 |
| 12 hours | −19.36% | −1.75 | 22.01% | 782 | 3,002 | 1,371 | $13,769 | $813 | 395 | 1.71× | 2,357 |
| 24 hours | −17.99% | −1.77 | 20.76% | 426 | 2,313 | 1,163 | $11,902 | $470 | 647 | 1.49× | 1,605 |
| 30 hours | −20.18% | −2.03 | 22.54% | 370 | 2,095 | 1,083 | $10,888 | $364 | 744 | 1.42× | 1,576 |
| 48 hours | −13.04% | −1.60 | 15.66% | 250 | 1,640 | 889 | $9,299 | $209 | 997 | 1.21× | 1,042 |

The resize-cost, signals-closed and average-leverage columns are not in the app. "Signals closed
before a check" counts the 2,618 strategy signals that ended before any check came, so they could
never be held.

- **Longer intervals hold less money in the market.** Average leverage falls from 2.00× at 1 hour
  to 1.21× at 48 hours: when a signal exits between checks, its weight sits idle until the next
  one. With strategies that lose, less exposure means a smaller loss. Total return divided by
  average leverage lands between −9.8% and −14.2% at every interval, with no trend. The Sharpe
  ratio, which scales for risk, doesn't trend either. So the tab's "best total return: 48 hours"
  mostly reflects 48 hours holding less, not choosing better.

- **Tiles:** best total return 48 hours (−13.04%), best Sharpe 8 hours (−1.59), worst total
  return 2 hours (−25.61%), your setting 4 hours (−20.29%).
- **The caption gives the wrong reason costs fall.** It says costs fall "because fewer resizes are
  traded". From 1 hour to 48 hours, costs drop $8,282, but resizes account for only $1,699 of
  that (21%). The rest ($6,582) comes from fewer trades: they halve, from 1,812 to 889, because at
  longer intervals more signals end before any check arrives (none at 1 hour, 997 at 48 hours).
- **The intro paragraph undersells the same effect.** It says the interval changes only "when new
  signals are entered and when positions are resized". It also decides which signals get entered
  at all.
- **Returns rise with the interval** (rank correlation +0.82) and costs fall at every step
  (−1.00). Sharpe doesn't move steadily: 30 hours (−2.03) is nearly as bad as 2 hours (−2.07).
- **The caution sentence is not tested.** It says the spread between the best and worst interval
  "comes largely from which short-lived signals a schedule happens to catch or miss". Nothing in
  the app measures that.
- **Hours over the cap fall as checks get rarer** (4,455 at 1 hour, 1,042 at 48 hours). This looks
  backwards, but it follows from the leverage column: the less time the account spends at the
  cap, the less often price moves nudge it over. Most of these hours are tiny overshoots (at
  4 hours the median is 0.005×; see section 2). Hours above 2.02×, where a check would act, run
  from 507 at 1 hour to 59 at 48 hours.
- The "Your setting" tile repeats a row of the table.
- Every check acts only when signals changed or leverage drifted, so 1 hour is the same as
  rebalancing on every signal event (settled above: keep scheduled checks).
- The handover's figures for this tab are out of date (P8 in `OPEN_ITEMS.md`).

### Decided changes

- **Built (29 Nov): new signals can enter between checks.** When exits since the last check have
  freed capital, a new signal with a positive estimate takes it at the next bar's open instead of
  waiting. A signal on a pair where the other side is held still waits. It's a Settings switch,
  on by default; off is Neel's behaviour. Full rule and results in `CHANGES.md` entry 5.
- With the switch on, average leverage stays between 1.88× and 2.00× at every interval, so the
  table no longer compares portfolios holding very different amounts. Returns fall between
  −20.41% and −25.25%, costs between $16.4k and $17.6k. Best total return and best Sharpe are
  now both 24 hours; worst is still 2 hours.
- **The Rebalancing tab stays its own page** in the final app.
- **Drop the "Reading it" caption.** Its claim that costs fall "because fewer resizes are traded"
  was wrong before (resizes were 21% of the drop), and with the switch on costs barely fall at
  all. The table and charts are left to speak for themselves.
- **Add average leverage to the table**, so anyone can see whether intervals are compared at the
  same exposure (1.88×–2.00× with the switch on, 1.21×–2.00× with it off).
- **Tiles (30 Nov):** worst total return replaced by lowest costs paid and smallest max drawdown.
  The tiles are best total return, best Sharpe, lowest costs paid, smallest max drawdown, and
  your setting (`CHANGES.md` entry 15).

## 4. Methodology

### As it stands

Every number and name on the tab comes from the current settings, so it always describes the
run on the other tabs. Top to bottom:

- **Heading and one paragraph** saying exactly that.
- **Diagram 1, "Before trading: done once":** hourly candles → strategies → tune (walk-forward +
  K-fold) → freeze parameters (per pair for Nelstein1) → estimate return and risk per trade →
  trade.
- **Diagram 2, "While trading: repeated on every hourly bar":** bar closes → exit signal or stop
  hit? (close it now) → check due? → signals changed or leverage over the cap? → optimizer → one
  net order per pair → hold (carry, stop, cash interest) → record. With entries between checks on,
  the "check due? no" branch asks whether a new signal is waiting and an exit freed capital. A
  caption explains the decision diamonds.
- **"The rules in detail,"** two columns:
  - Left: Data; Signals (each strategy with its frozen parameters and a description); Tuning and
    estimation; Investing (when money goes into a trade).
  - Right: Stop-losses (the trailing stop, the take-profit, Nelstein1's own stops); Rebalancing;
    Costs on every fill (including an average round-trip cost, 3.0 basis points on defaults); The
    account.
- **Closing caption** pointing to the Assumptions tab for placeholders and parts not built.

### Notes on how it works now

- **The tab doesn't say the expected return is measured before costs.** The test for which
  signals can get money ("positive expected return, after the cash interest given up on margin")
  uses each strategy–pair's mean return per trade *before* costs (`ret_gross` in
  `fxsim/estimation.py`). Counting costs (about 3 basis points per round trip), 4 of the 9
  strategy–pairs that get money would fail it:

  | Strategy–pair | Mean per trade before costs | Costs per trade | Cash hurdle | Estimate used now | After costs |
  |---|---|---|---|---|---|
  | MACD EUR/USD | 3.3 bp | 2.9 bp | 1.0 bp | +2.2 bp | −0.7 bp |
  | Nelstein1 EUR/USD | 4.2 bp | 3.0 bp | 2.7 bp | +1.5 bp | −1.5 bp |
  | Nelstein1 GBP/USD | 10.2 bp | 3.5 bp | 8.4 bp | +1.8 bp | −1.7 bp |
  | Nelstein1 AUD/USD | 14.7 bp | 3.8 bp | 14.1 bp | +0.6 bp | −3.2 bp |

  The other five (MACD GBP/USD, AUD/USD, USD/JPY; Carry EUR/USD, USD/JPY) stay positive. Under the
  default Sharpe objective, costs play no part in sizing either (D6 in `OPEN_ITEMS.md`).
  **Acted on (29 Nov):** the estimate is now after costs, and only those five qualify
  (`CHANGES.md` entry 6).
- **The tuning rule overstates walk-forward.** It says each parameter set "is scored by" Sharpe
  "using walk-forward … and 5-fold cross-validation". The choice uses only the K-fold mean;
  walk-forward results are reported but don't affect it (P5).
- **Investing rule fixed during this review.** It still said every new signal waits for the next
  check, which stopped being true when entries between checks went in. Now fixed
  (`CHANGES.md` entry 5).
- **Most rules appear twice.** The Assumptions tab repeats the data, fill, stop, cost, margin,
  carry and opposite-signal rules as a table, worded differently. The Methodology tab adds the
  diagrams, the signal descriptions and the tuning and estimation steps. The Assumptions tab adds
  what is a placeholder or not built.
- Drawdown is described as "the fall from the highest equity so far"; the starting capital
  counts as the first high.
- **The diagrams are Graphviz.** Streamlit draws them in the browser, so the final app will need
  its own way to draw them (or ready-made images).

### Decided changes

- **Built (29 Nov): expected returns after costs.** This replaces the before-cost estimate; no
  switch. In the two non-default objectives, the cost of changing weight is now charged only on
  positions already held. See `CHANGES.md` entry 6.
- **Rethink the page and put it in the About page** (the About menu). The spec below was
  completed by Claude at Austin's request (29 Nov).
- **Correct the wording.** Both gaps are now closed in the current app: "before costs" by entry 6,
  and the tuning rule by entry 8 (walk-forward now picks, and the text says so).

**About page (final spec).** It is generated from the current settings, as the Methodology tab
is now; `{braces}` mark values taken from Settings. It absorbs the Assumptions tab (section 12).
Each rule is stated once. Nelstein1 is gone.

1. **What this is.**
   - The one-paragraph description from the sidebar's About box.
   - The founders, each with their one-line description when `FOUNDERS` has one.
   - The affiliation line.
2. **Your current settings.** The About box's live summary, one line each:
   - Market: the pairs that have data.
   - Signals: the selected strategies.
   - Sizing: the objective; checks every `{h}` hours; entries between checks on or off; the
     leverage cap.
   - Risk control: the trailing stop; the currency cap.
   - Costs: the transaction cost, plus slippage that follows the hour.
   - Validation: walk-forward's pick on the last `{train}` months, and the three periods.
3. **How it works:** two diagrams, drawn as SVG by the app (Dash has no Graphviz).
   - Setup: candles → strategies → tune (walk-forward pick) → estimate (after costs) → trade.
   - The hourly loop: bar closes → exit or stop? → check due? → anything changed? → optimizer →
     one net order per pair → hold → record. On the check's "no" branch: new signal waiting and
     capital freed? → it takes the freed capital.
4. **The rules, in the order a trade lives:**
   - **Data.**
     - Hourly candles; only hours present for every pair are kept, so all pairs share one clock.
     - Nothing is filled in, and there are no bars on weekends or holidays.
     - Across a gap, the next return runs from the last close.
   - **Signals.**
     - Each strategy: what it does, its frozen parameters, and its own notes (MACD: no
       look-ahead, flat until warmed up).
     - Signals are computed from completed bars, at the close.
   - **Tuning.**
     - A fixed grid per strategy, backtested over the tuning period on its pairs, pooled at equal
       notional, with costs and the trailing stop, scored by `{measure}`.
     - The frozen set is walk-forward's next pick: the best over the last `{train}` months.
     - The earlier walk-forward windows (`{train}`-month training, `{test}`-month test) and
       `{k}`-fold cross-validation (`{embargo}`-bar embargo) show how that choice holds up.
   - **Estimation.**
     - Per strategy–pair, over the estimation period, the expected return is the mean per-trade
       return after costs, minus the cash interest the margin gives up. The risk is the standard
       deviation of per-trade returns.
     - Both stay fixed through the simulation, and trades are treated as independent.
   - **Getting money.**
     - Only signals with a positive estimate qualify.
     - A new signal is bought at the next check. With the switch on, it is bought earlier, at
       the next bar's open, when exits since the last check have freed capital. Several new
       signals share it by return ÷ variance.
     - On one pair, only the side with the higher estimate may be held.
     - Size = the objective's weight × equity (`{objective}`). The Sharpe objective holds at the
       leverage cap; the other two also charge the cost of resizing held positions.
     - If an objective can't be met, positions are kept and the rebalance is flagged.
   - **Rebalancing.**
     - A check runs every `{h}` hours of clock time from midnight UTC, at the first bar at or
       after each time.
     - It acts when a signal opened or closed, or leverage drifted more than `{min}`% of equity
       above the cap. It then re-optimizes every open signal.
     - Limits: total notional ≤ `{lev}`× equity; each non-USD currency ≤ `{cc}`×.
     - Resizes under `{min}`% are skipped, and there is one net order per pair.
   - **Exits and stops.**
     - A strategy exit fills at the next bar's open.
     - The trailing stop sits `{p}`% behind the best price since entry, using earlier bars only.
       It fills at the stop, or at the open when a bar gaps past it.
     - The take-profit is `{t}`% when set; if one bar hits both, the stop fills.
     - After a stop, the strategy stays flat until its signal changes.
   - **Costs on every fill.**
     - Transaction cost: `{tc}`% of notional.
     - Slippage: `{s}` × the volatility expected for that hour (the 24-hour standard deviation ×
       an hour-of-day factor from the last 20 occurrences).
     - A round trip costs about `{rt}` bp.
   - **The account.**
     - It starts with `{capital}` USD; margin = 1 ÷ the leverage cap. The caps are checked at
       rebalances only, and there are no margin calls.
     - Idle equity earns `{cash}`%. Carry accrues on notional for the time held, weekends
       included. CAD and JPY profits convert to USD at the current rate.
     - Equity = capital + price P&L + carry + interest − slippage − transaction costs, every
       hour. Drawdown runs from the highest equity so far, with the starting capital as the
       first high.
5. **Not real yet:** one list (section 12).
   - Interest rates: constant placeholders, not data (USD 4.33, EUR 2.00, GBP 4.25, AUD 3.85,
     CAD 2.75, JPY 0.50). Idle cash earns 4.00%, while USD carry uses 4.33%. (Since entry 34 the
     rates are each central bank's policy rate, day by day, and idle cash earns the USD rate; this
     item now says only that a broker's financing spread isn't modelled. The "idle equity" rule
     above reads the same way.)
   - The Carry trend filter is a placeholder rule.
   - The bid/ask spread isn't modelled separately; slippage and the transaction cost stand in
     for it.
   - 1-hour bars only; the 4-hour and daily timeframes aren't built.

## 5. Strategy trades

### As it stands

Each strategy on its own, outside the portfolio, at a fixed notional per trade:

- **Two pickers:** strategy and period (tuning, estimation or simulation; simulation by
  default).
- **Caption:** the strategy's description, its frozen parameters, the notional per trade, its
  stop, and the costs.
- **Equity curve by pair** (each pair starts at the fixed notional) and a table per pair:
  trades, win rate, profit factor, net P&L, return, max drawdown, Sharpe, costs, times stopped
  out.
- **"One pair, trade by trade"** with a pair picker:
  - the price with the trailing stop, long and short entries, and signal and stop exits marked
    (zoomable);
  - seven measure tiles and seven trade tiles;
  - the equity curve, and the drawdown chart with its caption;
  - price P&L, carry, slippage and transaction-cost tiles;
  - the trade list, with returns before and after costs.

### Decided changes

- **Functionality stays as it is** (Austin: "looks pretty good as is functionality wise").
- Nelstein1 is not in the final app (see "No Nelstein1" below), so its entries in the strategy
  picker and its own-stop wording go.

## No Nelstein1 in the final app (decided 29 Nov)

The final app drops the Nelstein1 strategy entirely, so section 6 (Nelstein1 study) is not
reviewed. What goes with it at the move:

- **Package:** `fxsim/strategies/nelstein.py` (464 lines) and `fxsim/study.py` (343 lines, the
  study's engine). numba is used only by `nelstein.py`, so it leaves `requirements.txt`.
- **Machinery only Nelstein1 uses:** per-pair tuning (`per_pair` in
  `fxsim/strategies/base.py`, the branch in `fxsim/pipeline.py`) and a strategy's own stops
  (`own_stops`, `stop_note`). The other three strategies share one parameter set across pairs
  and the sidebar's trailing stop. **Removed with Nelstein1** (Austin, 29 Nov).
- **App:** the Nelstein1 study tab (about 560 lines) and the Nelstein1 wording elsewhere: the
  sidebar About box, Methodology ("per pair for Nelstein1", its own stops), Strategy trades, and
  the Assumptions rows.
- **Docs:** the README mentions Nelstein1 four times, including the example `PipelineConfig` and
  the module table.
- **Effect on results, measured on the current default:** almost none. Without Nelstein1 the run
  gives −21.83% (against −21.85%), the same Sharpe (−1.66) and the same 982 trades. After-cost
  estimates had already left it with no money. The one difference is that its signals no longer
  prompt rebalances: 1,329 against 1,570.

## 6. Nelstein1 study

Does Nelstein1 work? Holdout results, bias checks, benchmarks, overfitting. **Dropped:** the
final app has no Nelstein1 (see above), so this tab is not reviewed.

## 7. Seasonality

### As it stands

A standalone study: does each pair's hourly return, or the size of its moves, follow the clock?

- **Paragraph:** for each question, 16 candidate regressions are fitted (none, hour-of-day and
  day-of-week dummies, daily and weekly Fourier cycles). BIC picks the model and AIC's pick is
  shown too. Models are fitted before 2024-01-01 and checked after it. Daily returns are also
  tested with seasonal ARIMA (weekly, 5-day season).
- **Summary box:** three conclusions, with numbers filled in from the results (average returns,
  size of moves, daily returns).
- **Table, one row per pair:** BIC and AIC choice, ΔBIC, HAC p-value and out-of-sample R² for
  the mean; BIC choice, ΔBIC and out-of-sample R² for volatility; the daily SARIMA pick, whether
  it has a weekly season, and a Ljung-Box p-value. A caption explains ΔBIC and the HAC test.
- **One pair, picked:**
  - average return by hour (±2 standard errors), with the best seasonal model's fit;
  - typical move size by hour, with the chosen model's fit;
  - average return by day of the week;
  - three expanders with every candidate model for the mean, for volatility, and the daily
    SARIMA models.

### Notes on how it works now

On all five pairs (about 8 seconds to compute here; Streamlit caches it to disk):

| Pair | Mean: BIC pick | Mean: best seasonal ΔBIC | Mean: HAC p | Mean: out-of-sample R² | Volatility: BIC pick | Volatility: ΔBIC | Volatility: out-of-sample R² | Daily SARIMA | Ljung-Box p |
|---|---|---|---|---|---|---|---|---|---|
| EUR/USD | None | +18.0 | 0.40 | 0.005% | Daily (4) + weekly (2) cycles | −3,555 | 11.8% | White noise | 0.068 |
| GBP/USD | None | +19.6 | 0.80 | −0.004% | Daily (4) + weekly (2) cycles | −3,633 | 12.7% | White noise | 0.027 |
| AUD/USD | None | +18.7 | 0.58 | 0.015% | Daily cycle, 6 harmonics | −1,690 | 6.8% | White noise | 0.231 |
| USD/CAD | None | +16.9 | 0.18 | 0.004% | Daily (4) + weekly (2) cycles | −2,648 | 9.9% | White noise | 0.288 |
| USD/JPY | None | +15.4 | 7×10⁻¹¹ | −0.008% | Hour of day + day of week | −1,823 | 6.0% | White noise | 0.012 |

- **The "priced in" claim is wrong.** The summary says moves are bigger in some hours, and that
  "the cost model already scales slippage with recent volatility, so this is priced in". Slippage
  uses the standard deviation of the last 24 hourly returns (`VOL_WINDOW = 24` in
  `fxsim/config.py`). That window always spans a full day, so the daily cycle averages out: an
  order in a quiet hour pays the same slippage as one in a busy hour of the same day.
  **Verified** over the default simulation period (2024-01-01 to 2025-06-30). The average size of
  a bar's move differs 2.4× to 3.7× between a pair's busiest and quietest hour. The volatility
  slippage is charged on differs 1.01×. For EUR/USD, the move at 14:00 UTC is 1.75× the day's
  average and at 04:00 it is 0.53×, while the slippage volatility is 1.00× at every hour. Both the
  portfolio (`fxsim/portfolio.py`) and the strategy backtests (`fxsim/engine.py`) charge on this
  same figure. The one time effect it does carry is deliberate: the week's first hours cost more,
  because the window includes the weekend gap (`trailing_vol` docstring in `fxsim/data.py`).
- **The returns conclusion is stated more flatly than the table supports.** The summary says
  "there is no hour-of-day or day-of-week effect in returns to trade". BIC and out-of-sample R²
  agree for every pair. But the table's own HAC test gives p = 7×10⁻¹¹ for USD/JPY's strongest
  seasonal terms (day of week), and the summary doesn't mention it.
- **White noise doesn't fully fit two pairs.** The SARIMA search picks white noise for all five,
  but the Ljung-Box test on its residuals rejects at 5% for GBP/USD (p = 0.027) and USD/JPY
  (p = 0.012).
- **It ignores the sidebar.** It always uses every loaded pair and its own split date
  (2024-01-01, `SPLIT_DATE` in `fxsim/seasonality.py`), not the selected pairs or periods. The
  split happens to match the default simulation start.
- **Nothing else uses it.** No strategy, estimate or cost reads these results; the tab is
  research context only.
- The spinner says "first run only, about a minute"; it took 8 seconds here.

### Decided changes

- **Becomes a study in a "Studies" folder** in the final app. The folder holds markdown
  write-ups of the relevant studies, and Seasonality is reworked into one of them.
- **Keep the write-up simple.** The HAC and Ljung-Box caveats are too complex for the final app
  (Austin), so they stay out.
- **Built (29 Nov): slippage follows the hour of the day.** Each bar's slippage volatility is the
  24-hour figure times an hour-of-day factor from that hour's last 20 occurrences, so the overall
  level is unchanged. The "priced in" sentence is now true. See `CHANGES.md` entry 7.
- **What_Moves_FX goes into Studies too.** It's the research report in `research/` (.html
  and .pdf), reworked into a markdown study next to Seasonality.

## 8. Tuning

### As it stands

Computed before every other tab, because everything downstream uses its frozen parameters.

- **Paragraph:**
  - each parameter set is backtested over the tuning period on the selected pairs (pooled at
    equal notional), with costs and the trailing stop;
  - the objective is the sidebar's tuning measure (Sharpe by default);
  - walk-forward and K-fold with an embargo are offered.
- **Per strategy:**
  - the name and description;
  - a picker for the frozen parameter set, defaulting to the best mean K-fold test score. Any set
    can be chosen, and the choice feeds every other tab;
  - side by side, walk-forward and K-fold: a bar chart of in-sample against out-of-sample score
    per window or fold, and its table;
  - a caption counting walk-forward windows above zero and naming the latest window's choice;
  - an expander with every parameter set's K-fold scores (mean test fold, worst fold, full
    period).
- **Nelstein1** has its own per-pair branch, which goes with Nelstein1.

Grids: SMA 9 sets (fast 10/20/40 × slow 80/120/200), MACD 16, Carry 4 (trend filter
50/100/200/400 bars). Backtesting the grids takes about 2, 8 and 1 seconds.

### Notes on how it works now

Defaults: tuning period 2020-07-01 to 2022-12-31, all five pairs, Sharpe, 12-month training
window, 3-month test block, 5 folds, 48-bar embargo.

| Strategy | Frozen set | K-fold mean Sharpe | Full-period Sharpe | Range across the grid (K-fold mean) | Walk-forward windows above zero | Walk-forward out-of-sample Sharpe |
|---|---|---|---|---|---|---|
| SMA | fast 40, slow 200 | −1.27 | −1.16 | −2.10 to −1.27 | 1 of 6 | −1.62 |
| MACD | fast 48, slow 52, signal 18 | −1.37 | −1.29 | −3.01 to −1.37 | 1 of 6 | −1.52 |
| Carry | trend 400 | −2.29 | −1.59 | −3.11 to −2.29 | 2 of 6 | −1.73 |

- **Every parameter set of every strategy loses in the tuning period.** No set has a positive
  K-fold mean. Tuning picks the least bad.
- **The K-fold choice is the in-sample choice.** For all three strategies, the frozen set is also
  the best full-period set (rank 1). The K test blocks tile the whole tuning period, so "best
  mean test-fold score" amounts to "best over the tuning period" (P5).
- **Four of the five tuning settings can't change the frozen parameters.** The frozen set comes
  from the test-fold scores alone (`suggest_from_kfold` in `fxsim/tuning.py`). The training
  slices and the embargo only fill the per-fold display, and walk-forward never feeds the
  choice. Tested on defaults: an embargo of 0, 48, 200 or 500 bars, and 2 to 10 folds, all give
  the same frozen set for every strategy. So the walk-forward window lengths, the number of
  folds and the embargo only change the diagnostic tables. Only the tuning measure, along with
  the periods, pairs and costs, moves the choice.
- **Walk-forward is unstable and almost never positive.** The set it picks changes from window
  to window (SMA picks 4 different sets in 6 windows). Out of sample it is above zero in 1 or 2
  windows of 6.
- **Walk-forward's stitched out-of-sample result isn't shown.** `tune` returns the stitched
  out-of-sample return series (`oos`), and only the Nelstein1 study uses it. Its Sharpe (last
  column above, 2021-07 to 2022-12) is the closest thing tuning has to an honest
  out-of-sample score.

### Decided changes

- **Tuning stays its own page** in the final app.
- **Show walk-forward's stitched out-of-sample Sharpe** for each strategy, next to its frozen
  set.
- **Built (29 Nov): tuning freezes walk-forward's next pick**, the best set over the last 12
  months of the tuning period. K-fold and the earlier walk-forward windows stay as checks, so all
  four settings matter again. On defaults MACD changes to 24/26/18, which loses after costs on
  every pair, so only Carry on EUR/USD and USD/JPY qualify, and the run ends at −0.20%. See
  `CHANGES.md` entry 8. The figures in the notes above are from before this change.

## 9. Estimation

### As it stands

- **Paragraph:** each strategy–pair's expected return is its mean per-trade return after costs over
  the estimation period, and its risk the standard deviation of its per-trade returns (before
  costs); both stay fixed through the simulation.
- **Chart:** mean return per trade after costs against its standard deviation, one labelled point
  per strategy–pair, with a line at zero.
- **Table:** trades in the estimation period, mean before costs, standard deviation, mean after
  costs, win rate, average hours held, after costs and above cash (the number the optimizer
  uses), and signals in the simulation.
- **Caption:** how many strategy–pairs have a positive estimate after costs and cash; the
  optimizer only holds those.

### Notes on how it works now

Current defaults (estimation period 2023, after entries 5–8), in basis points per trade:

| Strategy–pair | Trades | Before costs | After costs | After costs and cash (used) | Std | Standard error | Estimate ÷ standard error | Hours held |
|---|---|---|---|---|---|---|---|---|
| SMA EUR/USD | 47 | −15.9 | −18.8 | −23.0 | 104 | 15.1 | −1.5 | 185 |
| SMA GBP/USD | 38 | −15.6 | −18.9 | −24.1 | 131 | 21.3 | −1.1 | 227 |
| SMA AUD/USD | 41 | −24.1 | −27.5 | −32.3 | 137 | 21.4 | −1.5 | 211 |
| SMA USD/CAD | 39 | −4.5 | −7.3 | −12.3 | 82 | 13.1 | −0.9 | 223 |
| SMA USD/JPY | 41 | −20.5 | −23.8 | −28.2 | 156 | 24.4 | −1.2 | 194 |
| MACD EUR/USD | 284 | +1.8 | −1.3 | −2.0 | 42 | 2.5 | −0.8 | 31 |
| MACD GBP/USD | 281 | +0.6 | −2.6 | −3.3 | 47 | 2.8 | −1.2 | 31 |
| MACD AUD/USD | 288 | +2.2 | −1.3 | −1.9 | 64 | 3.8 | −0.5 | 30 |
| MACD USD/CAD | 319 | +0.2 | −2.6 | −3.3 | 35 | 1.9 | −1.7 | 27 |
| MACD USD/JPY | 285 | +3.4 | +0.3 | −0.4 | 63 | 3.8 | −0.1 | 30 |
| **Carry EUR/USD** | 47 | +5.9 | +2.6 | **+0.7** | 64 | 9.4 | 0.1 | 86 |
| Carry USD/CAD | 58 | −0.6 | −3.5 | −5.2 | 50 | 6.6 | −0.8 | 72 |
| **Carry USD/JPY** | 63 | +11.4 | +8.0 | **+5.9** | 92 | 11.6 | 0.5 | 91 |

(Carry has no trades on GBP/USD or AUD/USD. Nelstein1 is left out; it goes from the final app.)

- **The two strategy–pairs that get money are indistinguishable from zero.** Carry EUR/USD's
  estimate is 0.07 standard errors above zero, and Carry USD/JPY's is 0.5. No estimate in the table
  is more than 1.7 standard errors from zero either way, so which signals qualify is close to a
  coin toss. In the simulation, Carry EUR/USD averaged about −14 bp per trade (estimate +0.7), and
  Carry USD/JPY about +14 bp (estimate +5.9).
- **The chart doesn't plot the number that decides.** Its y-axis is the mean after costs, but
  whether a strategy–pair qualifies depends on the mean after costs *and* the cash hurdle. So MACD
  USD/JPY sits above the zero line (+0.3 bp) but doesn't qualify (−0.4 bp).
- **One year of data for the whole simulation.** The estimates come from 2023 alone and stay fixed
  for the 18-month simulation. SMA has only 38 to 47 trades per pair and Carry 47 to 63.
- **The per-trade numbers aren't on one time scale** (P6). A MACD trade lasts about 30 hours, a
  Carry trade 72 to 91 and an SMA trade 185 to 227. The default Sharpe objective weighs them by
  return ÷ variance per trade.

### Decided changes

- **Estimation stays its own page** in the final app (Tuning, Estimation, then Optimizer).
- **The chart plots the number that decides:** the return after costs and the cash hurdle, so
  above zero means the strategy–pair can get money. The qualifying points are marked.
- **Error bars:** ±2 standard errors on each point, so it's visible which estimates are
  distinguishable from zero. The table stays as it is.

## 10. Currency risk

### As it stands

- **Paragraph:** each position is split into its two currencies (long EUR/USD = long EUR, short
  USD). Net exposure per currency is the sum across positions, × equity. It says the optimizer
  keeps each non-USD currency within ±(currency cap) at rebalances.
- **Chart:** net exposure per non-USD currency over the simulation (step lines).
- **Table per currency:** average net exposure, largest long, largest short, % of hours with a
  position.
- **"Converting profits to USD":** USD/CAD and USD/JPY earn in CAD or JPY, converted at the same
  pair's current rate. The example checks out: a $100,000 long USD/JPY that gains 1% books
  $990.10, not $1,000.

### Notes on how it works now

Current default (after entries 5–8: only Carry on EUR/USD and USD/JPY gets money):

| Currency | Average net exposure | Largest long | Largest short | Hours with a position |
|---|---|---|---|---|
| EUR | −0.34× | 0 | −2.04× | 48% |
| JPY | −0.96× | 0 | −2.07× | 55% |
| AUD, CAD, GBP | 0 | 0 | 0 | 0% |
| USD (not shown in the app) | +1.30× | +2.07× | never short | |

- **USD, the biggest exposure, isn't shown.** Only non-USD currencies are plotted and tabled. Yet
  every position here is long USD: Carry is always short EUR/USD (75 trades) and long USD/JPY (53),
  because USD's placeholder rate is higher than EUR's and JPY's. Net USD exposure averages +1.30×
  equity and is never short.
- **The two positions are one bet.** Both are held together 38% of the time, and their hourly
  P&L then has a correlation of +0.46. The optimizer treats them as independent (P4, P6; Q4
  item 1).
- **Three of the five currencies never move.** AUD, CAD and GBP are flat at zero on the chart and
  in the table, since nothing on those pairs gets money.
- **The currency cap is checked only at rebalances,** like the leverage cap. Exposure reached
  2.07× against the 2× cap between rebalances. At its default (equal to the leverage cap) it
  never binds (P4).

### Decided changes

- **Moves into the Portfolio page**, as a section under the positions-by-pair chart.
- **Show USD,** and **rework the whole section** in the final app.
- **Show every currency**, even ones never held.

**Reworked currency section (final spec, completed by Claude at Austin's request, 29 Nov).** It
sits on the Portfolio page under the positions-by-pair chart.

1. **One summary line**, generated from the run, ordered by size, naming currencies never held.
   For example: "On average the book is long USD 1.30×, short JPY 0.96× and short EUR 0.34×
   equity. It never holds AUD, CAD or GBP."
2. **Net exposure over time** for all six currencies, USD included: step lines in × equity, with
   the currency cap drawn as dashed lines at ±`{cc}`×. The cap applies to non-USD currencies
   only, which the legend says.
3. **A table, one row per currency, all six:** average net exposure, largest long, largest short,
   % of hours held, and hours above the currency cap. The cap column is blank for USD, since the
   cap doesn't apply to it.
4. **Converting profits to USD**, two sentences. USD/CAD and USD/JPY earn in CAD or JPY,
   converted at that pair's current rate. A $100,000 long USD/JPY that gains 1% books $990.10,
   not $1,000.

## 11. Data

### As it stands

- **Paragraph:** number of pairs, date range, and bars after alignment (31,175, "about 6,240 a
  year"; the actual rate is 6,236).
- **Chart:** each pair's daily close, indexed to 100 at the first bar.
- **"What one fill costs on each pair":** average hourly volatility, average slippage, slippage
  in the busiest 5% of hours, transaction cost, and the average round trip, in basis points.
- **File checks:** bars in each file, first and last bar, missing values, high/low errors, gaps
  inside the week, and bars dropped to align.

### Notes on how it works now

| Pair | Average slippage | Slippage, busiest 5% of hours | Transaction cost | Round trip | Bars in file | Gaps inside the week | Bars dropped to align |
|---|---|---|---|---|---|---|---|
| EUR/USD | 0.45 bp | 1.05 bp | 1.0 bp | 2.90 bp | 31,182 | 3 | 7 |
| GBP/USD | 0.51 | 1.17 | 1.0 | 3.02 | 31,178 | 4 | 3 |
| AUD/USD | 0.63 | 1.30 | 1.0 | 3.26 | 31,179 | 6 | 4 |
| USD/CAD | 0.40 | 0.86 | 1.0 | 2.80 | 31,178 | 5 | 3 |
| USD/JPY | 0.51 | 1.19 | 1.0 | 3.02 | 31,181 | 4 | 6 |

- **Every file passes its checks.** No missing values, no high/low errors; all run 2020-07-01
  04:00 to 2025-07-01 04:00. These match the Resolved "Data folder" and "Gaps" items in
  `OPEN_ITEMS.md`.
- **Transaction cost is two-thirds of each fill's cost.** 1.0 bp per fill against 0.40–0.63 bp of
  average slippage.
- **The busiest-hours column now reflects hour-following slippage** (`CHANGES.md` entry 7):
  0.86–1.30 bp, up from 0.69–1.12 bp before.
- **The cost table averages over all the data** (2020–2025), not the selected periods.
- **The chart explains the Carry results.** Over the simulation (2024-01-02 to 2025-06-30),
  EUR/USD rose 7.7% while Carry was always short it, and USD/JPY rose 1.1% while Carry was long.
  Across all five years, USD/JPY rose 33.9%.
- **The page doesn't say where the files come from.** `OPEN_ITEMS.md` Q2 guesses Dukascopy.
- **No list of missing pairs** (carried over from the Overview): EUR/JPY is in `config.PAIRS` but
  has no file. Only the dropped Overview notice said so.

### Decided changes

- **Data stays its own page** in the final app.
- **No source line.**
- **No expected-pair list; the app takes whatever data it's given** (Austin: "just take what data
  is given, expect no list, strategies are built per pair and strat files will list what pairs
  they have strats for"). For the move, this means:
  - The pairs are whatever candle files are in the data folder. Nothing is "missing", so there is
    no missing-pair notice anywhere.
  - Each strategy file lists the pairs it has a strategy for. The app runs a strategy only on
    those of its pairs that have data.
  - `config.PAIRS` (a fixed list that expects EUR/JPY) and the "Not built: EUR/JPY" Assumptions
    row go. `config.PAIRS` also maps each pair to its two currencies, which exposure and
    conversion to USD need; that can come from the pair's six-letter name instead.
  - **Done 30 Nov** (`CHANGES.md` entries 18 and 21): EUR/JPY is dropped, `config.PAIRS` is gone,
    the currencies come from the name, and the Data page shows which strategies trade each pair.

## 12. Assumptions

### As it stands

One table, "How the simulation trades, and what is still a placeholder", with Area, Topic and
Rule columns. It is built from the current settings, and rows for the between-checks rule appear
only when that switch is on.

| Area | Rows |
|---|---|
| Data | Missing hours; Closed market |
| Fills | Timing; Rebalance check; Between checks; Trailing stop; After a stop |
| Costs | Transaction cost; Slippage; Netting; Small resizes |
| Account | Margin; Idle equity; Carry (rates are constant placeholders); P&L currency |
| Portfolio | Estimates; Opposite signals on one pair; Optimizer risk; Sharpe objective; Unreachable objective |
| Tuning | Method |
| Not built | Timeframes (1-hour only); Bid/ask spread (not modelled separately); EUR/JPY (waiting for its file) |
| Strategies | Each strategy's own notes: MACD (warm-up, no look-ahead); Carry ("the trend filter … is a placeholder rule"); Nelstein1 (three rows). SMA has none. |
| Pipeline | Replaceable blocks (how strategies and stages plug in) |

### Notes on how it works now

- **Nearly every rule row repeats the Methodology tab,** worded differently (section 4). What only
  this tab has is the "Not built" rows, the strategies' own notes, and the pipeline note.
- **Placeholders are listed in scattered places.** The interest rates, the biggest placeholder,
  appear only inside the Account "Carry" row. The Carry trend filter's placeholder status sits in
  the Strategies rows. The "Not built" area has neither.
- **Two USD rates, one of them unlisted.** Idle cash earns 4.00% (Portfolio settings) and carry
  uses USD 4.33% (Interest rates). The table doesn't mention the gap (see section 0).
- **The strategies' notes cover every strategy, selected or not,** so Nelstein1's three rows show
  even when it's switched off.
- **Rows that go anyway:** "Not built: EUR/JPY" (section 11) and the Nelstein1 notes (no Nelstein1
  in the final app).
- **The "Pipeline: Replaceable blocks" row is for developers,** not someone using the app.

### Decided changes

- **No separate Assumptions page.** It folds into the About page (section 4's outline):
  - its rules merge into About's rules, each stated once;
  - its "Not built" rows go to About's "Not real yet" section;
  - each strategy's notes go with that strategy.
- **"Not real yet" gathers every placeholder in one list:** the constant interest rates (not
  data, including the 4.00% cash rate against USD's 4.33% carry rate), the Carry trend filter,
  the bid/ask spread, and 1-hour bars only.
- **The "Replaceable blocks" note goes to the README only** and leaves the app.
