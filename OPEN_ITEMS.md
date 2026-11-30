# Open items

A running list of questions and problems found while reading the project (started 28 Nov 2026).
When an item is settled, it moves to **Resolved** with its answer.

## Questions

- **Q1 Push target.** Changes go up in one batch near the end. Where to: Neel's repo (needs write
  access) or a repo under ajd295-byte? Is Neel still pushing? Decide before the push.
- **Q2 EUR/JPY.** No file exists. Download it (the dataset looks like Dukascopy's), build it from
  EUR/USD × USD/JPY (highs and lows only approximate), or drop it from `config.PAIRS`.
  Kept open (28 Nov): the README, `config.py` and the Assumptions tab already say the pair is
  waiting for its data file, so every result so far uses the other five pairs.
  29 Nov: the final app keeps no expected-pair list. It takes whatever data files exist, and each
  strategy file lists its pairs (`APP_MAP.md` section 11). So EUR/JPY is no longer "missing";
  the only question left is whether to add a file for it.

## Directions (Austin guides)

Not questions for Austin to answer now. He sets these as the work goes; Claude's notes are kept
for reference.

- **Q4 Big changes.** Claude's suggested order:
  1. Co-movement in the optimizer (P4, P6): measure each strategy–pair's P&L on one shared daily
     clock and optimize with its covariance matrix. This also puts hour-long and week-long trades
     on one time scale.
  2. Choose tuned parameters by walk-forward instead of the K-fold mean (P5). Done 29 Nov.
  3. Real interest rates for carry (needs a source of historical policy rates).
  4. Look for a strategy that makes money, after 1–3, since they change every number.
  5. Report and talk in the last 3–4 days before 8 Dec. Split `app.py` only if it gets in the way.
- **Q5 Open decisions.** D4–D8 and D10–D12 from the October plan
  (`Simulated FX Strategy Portfolio Implementation Plan.pdf`, in the project folder, git-ignored).
  What the code does now:
  - D4 Opposite signals on one pair: only the side with the higher estimated return may be held;
    the account nets to one position per pair. In the default run, all 382 trades the optimizer
    closed ("rebalanced out") were closed by this rule, each switched to the other side of the
    same pair.
  - D5 Drawdown in the optimizer: not used; drawdown and CVaR are only for tuning and reports.
  - D6 Slippage in the optimizer: since 29 Nov (`CHANGES.md` entry 6), every objective works
    from each trade's expected return *after* costs, so a trade's entry and exit costs are in
    the estimate. Max-reward and min-risk also subtract the cost of resizing a position already
    held (not of opening a new one), so the horizon is one trade. Resizes under the minimum trade
    size are skipped. Before that change the estimate was before costs: 4 of the 9 strategy–pairs
    that got money were negative after costs. Now 5 of 20 qualify.
  - D7 Unreachable objective: keep current positions and flag the rebalance.
  - D8 Size under a ratio objective: hold at the leverage cap (or the currency cap if it binds
    first).
  - D10 Margin and stops: requirement = 1 ÷ leverage cap; the cap is checked at rebalances only;
    no margin calls and no margin-breach report; stops are left to strategy design (no portfolio
    constraint); a gapped stop fills at the open; if one bar hits both stop and target, the stop
    fills.
  - D11 Tuning mechanics: fixed grid per strategy; pairs pooled at equal notional; fixed notional
    per trade; the app warns when periods overlap. (How the winner is picked is P5.)
  - D12 Launch scope: all four strategies and all three objectives are built and selected by
    default. The handover suggests dropping MACD from the default selection. Austin, 29 Nov: the
    final app has no Nelstein1 (`APP_MAP.md`, "No Nelstein1 in the final app").

  Claude's notes: D4, D7, D8, D10, D11 and D12 look workable as built; a covariance on a daily
  clock (Q4 item 1) would change D5 and D6. Nothing reports a margin breach today.

## Problems

### Setup

- **P3** No EUR/JPY file exists (see Q2).

### Docs

- **P8** The handover's Rebalancing row doesn't match the code it shipped with. It says costs run
  $16.1k at 1 h to $5.9k at 48 h, the best interval is 48 h at −7.4%, the worst is 12 h at −20.6%,
  and returns don't trend with the interval. Neel's code at `bca0cdc` gives $17.6k to $9.3k, best
  48 h at −13.04%, worst 2 h at −25.61%, and returns rising with the interval (rank correlation
  +0.82). The headline result does match. Full table in `CHANGES.md`, entry 4.

### Code

- **P4** The currency exposure cap never binds at default settings. A currency's net exposure
  can't exceed total notional, which the leverage cap already holds to 2×, so a 2× currency cap
  adds nothing (`fxsim/optimizer.py`, `_scale_to_limits` and the solver constraints). Because the
  optimizer treats trades as independent, long EUR/USD plus long GBP/USD count as two unrelated
  bets. D3 relied on this cap to handle co-movement.
- **P6** Per-trade estimates mix holding times of hours (MACD) and weeks (carry). The max-reward
  and min-risk objectives add those per-trade numbers as if they were comparable. The default
  Sharpe objective is less affected.

### App

- **P9** Rebalancing's equity chart gives each of the nine check intervals its own step of one blue
  ramp (orange for your setting). Neighbouring steps differ by 0.047 in lightness (OKLCH), under
  the 0.06 the palette check wants between ordered colors, so lines for adjacent intervals are
  hard to tell apart without hovering. It holds in both themes, and no choice of steps fixes it:
  nine steps 0.06 apart don't fit in one blue's usable range. Found 30 Nov while adding the dark
  theme.
- **P10** A Settings number box only accepts values on its step grid, counted from 0. Starting
  capital moves in steps of 10,000, and the interest rates in steps of 0.05.
  - Off the grid, the box turns red and Dash 4 sends it as empty. "Run with these settings" then
    keeps the old value without saying so. For a rate box, the code falls back to the default
    rate.
  - Checked in the browser on 30 Nov: 25,000 typed as starting capital ran with 100,000.
  - The default USD rate, 4.33, is off its own grid, so it shows red from the start. It still runs
    as 4.33 unless it is edited.
  - Dash 4's +/− buttons move by the same step, so any fix trades free typing against the size of
    the button steps.

## Resolved

- **Tuning picked in-sample (was P5), 29 Nov.** The frozen set had the best mean K-fold test
  score, and the test blocks tile the whole tuning period, so it was the in-sample best. Four
  tuning settings could not change it. Now the frozen set is walk-forward's next pick, the best
  over the last 12 months of the tuning period (`CHANGES.md` entry 8). On defaults MACD changes to
  24/26/18; only Carry on EUR/USD and USD/JPY then qualify for money, and the run ends at
  −0.20%.

- **Rebalancing design (was Q9), 29 Nov.** Keep the scheduled checks as built (4 hours by
  default, adjustable). Signals are plentiful (2,618 in 78 weeks, events in 29% of hours), and
  rebalancing on every entry and exit is what the 1-hour check already does; it did worse than
  4 hours (−23.75% vs −20.29%). The Optimizer page definitions that waited on this are in
  `APP_MAP.md`, "Optimizer page". Later the same day, new signals were allowed to enter between
  checks into capital freed by exits (a switch, on by default; `CHANGES.md` entry 5).

- **Timeline (was Q6), 28 Nov.** Dropped: report timing and Neel's part are not a concern. The
  focus is improving the project.

- **Course documents (was Q8), 28 Nov.** The October plan was moved into the project root
  (git-ignored). `ATPM Fall2026 Projects List.pdf` and `Project_Instructions.docx`, also listed in
  `.gitignore`, are not needed.

- **Git (was Q1, P1), 28 Nov.** This folder is now a git repo on Neel's history: `origin` is
  `neelbarve/AlgoTradingPortOptim`, and `main` tracks `origin/main` (7 commits, last 25 Nov). The
  zip matched his last commit exactly. Commits use the repo-local identity ajd295-byte. Nothing is
  pushed until the batch at the end (Q1).
- **Setup (was Q3, P2), 28 Nov.** Installed streamlit 1.67.0, plotly 7.2.0 and numba 0.68.1 into
  Python 3.14.2 (`pip check` clean); added statsmodels to `requirements.txt`. The whole app ran
  headless on its defaults (all 12 tabs, no errors, 48 s) and reproduced the handover exactly:
  $79,706 (−20.29%), Sharpe −1.72, max drawdown 22.36%, $15,751 in costs, 1,591 trades.

- **Data folder (was Q2, P3), 28 Nov.** The data lives in `currencydata_raw/` inside the project,
  where the code, README and `.gitignore` expect it. It holds the five FX files copied unchanged
  from the course dataset: EURUSD, GBPUSD, AUDUSD, USDCAD, USDJPY
  `_1h_2020-07-01_to_2025-06-30_UTC.csv`. All five were checked: same columns, 2020-07-01 04:00 to
  2025-07-01 04:00 UTC, no duplicates, no missing values, no high/low errors.
- **Gaps (was Q7, P7), 28 Nov.** Rule confirmed and kept as the code already had it: nothing is
  filled; weekends and holidays have no bars, so no signals or fills; an hour missing from any pair
  is dropped from every pair (`fxsim/data.py` `align`). Across a gap the return runs from the last
  close, carry and cash interest accrue for the clock time that passed, and a stop the price gaps
  past fills at the open. Now written in the README (Data), the Assumptions tab (two Data rows) and
  the Methodology tab. This settles the two *to confirm* lines in the October plan. The gaps in the
  five files:
  - 261 weekends: the market shuts Fri 20:00/21:00 UTC and reopens Sun 21:00/22:00 (the hour moves
    with US daylight saving).
  - Holiday closures in all five pairs: Christmas Day 2023 and 2024 (14 bars each) and New Year's
    Day 2025 (24 bars), plus longer weekends when Christmas or New Year falls next to one.
  - Single hours missing from some pairs: 2023-07-12 12:00 (AUD, CAD), 2024-12-17 15:00 (all but
    EUR), 2024-12-25 05:00 (AUD), and a few holiday-edge hours (GBP 2020-12-25 07:00, 2023-01-01
    22:00, 2023-12-24 23:00; CAD 2022-10-09 21:00, 2023-01-01 22:00).
  - Aligning drops 7 hours in total (31,182 → 31,175).
