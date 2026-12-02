# Open items

A running list of questions and problems found while reading the project (started 28 Nov 2026).
When an item is settled, it moves to **Resolved** with its answer.

Brought up to date on 1 Dec against the desktop app and its default run: SMA, MACD, SMA x MACD and
Carry on the five pairs with data, on the real policy rates (entry 34): $127,895.91 (+27.90%),
Sharpe 0.77, 242 trades and 607 fills. Figures marked "placeholder-rate run" are from the runs
before entry 34 ($99,696.20 with SMA x MACD, $99,665.06 and 128 trades before it).

## Questions

None open.

## Directions (Austin guides)

Not questions for Austin to answer now. He sets these as the work goes; Claude's notes are kept
for reference.

- **Q4 Big changes.** Claude's suggested order:
  1. Co-movement in the optimizer (P4, P6): measure each strategy–pair's P&L on one shared daily
     clock and optimize with its covariance matrix. This also puts hour-long and week-long trades
     on one time scale.
  2. Choose tuned parameters by walk-forward instead of the K-fold mean (P5). Done 29 Nov.
  3. Real interest rates for carry. Done 1 Dec (entry 34): each central bank's policy rate, day
     by day, from the BIS and the ECB, and idle cash earns the USD rate.
  4. Look for a strategy that makes money, after 1–3, since they change every number.
- **Q5 Open decisions.** D4–D8 and D10–D12 from the October plan
  (`Simulated FX Strategy Portfolio Implementation Plan.pdf`, in `docs/`, git-ignored).
  What the code does now, and how often it comes up in the default run:
  - D4 Opposite signals on one pair: only the side with the higher estimated return may be held;
    the account nets to one position per pair. It comes up on defaults, since SMA x MACD and Carry
    both trade USD/JPY: 4 SMA x MACD shorts were closed at a check ("rebalanced out"), and 9 of
    the 11 SMA x MACD signals given no weight were shorts opened while Carry was long. Under
    Neel's four-strategy default, all 382 trades the optimizer closed were closed by this rule.
  - D5 Drawdown in the optimizer: not used; drawdown and CVaR are only for tuning and reports.
  - D6 Slippage in the optimizer: since 29 Nov (`CHANGES.md` entry 6), every objective works
    from each trade's expected return *after* costs, so a trade's entry and exit costs are in
    the estimate. Max-reward and min-risk also subtract the cost of resizing a position already
    held (not of opening a new one), so the horizon is one trade. Resizes under the minimum trade
    size are skipped. Before that change the estimate was before costs: 4 of the 9 strategy–pairs
    that got money were negative after costs. On today's defaults 2 of 20 qualify (SMA x MACD and Carry on USD/JPY).
  - D7 Unreachable objective: keep current positions and flag the rebalance. None of the default
    run's rebalances is flagged.
  - D8 Size under a ratio objective: hold at the leverage cap, or the currency cap if it binds
    first, which it can't at the default 2× (P4). This covers best Sharpe and best Sortino;
    highest expected return fills the cap too (`CHANGES.md` entry 28).
  - D10 Margin and stops: requirement = 1 ÷ leverage cap; the cap is checked at rebalances only;
    no margin calls and no margin-breach report; stops are left to strategy design (no portfolio
    constraint); a gapped stop fills at the open; if one bar hits both stop and target, the stop
    fills.
  - D11 Tuning mechanics: fixed grid per strategy; one parameter set per strategy, shared by the
    pairs it trades, which are pooled at equal notional; fixed notional per trade. The Streamlit
    page warned when the periods overlap; the desktop app doesn't (P12).
  - D12 Launch scope: SMA, MACD, SMA x MACD and Carry, all selected by default, and the three objectives, best
    Sharpe by default. Nelstein1 is gone (removed 30 Nov, `CHANGES.md` entry 20). The handover
    suggested dropping MACD from the default selection; on today's defaults its estimate is below
    zero on every pair, so it sends no signals to the portfolio anyway (`CHANGES.md` entry 25).

  Claude's notes: D4, D7, D8, D10, D11 and D12 look workable as built; a covariance on a daily
  clock (Q4 item 1) would change D5 and D6. Nothing reports a margin breach today.

## Problems

### Code

- **P4 The currency exposure cap does nothing (Austin: "let's discuss further").**
  - **What it's for.** The plan's D3 asked how to handle co-movement between assets: long EUR/USD
    and long GBP/USD are largely one bet, while long EUR/USD and long USD/CAD partly offset. Its
    options ran from no correlations to correlations from the pairs' hourly returns. Neel's
    handover decided "net exposure per currency is tracked and capped" instead (section 5), and
    `fxsim/optimizer.py` says the cap handles co-movement. The idea: stop the portfolio piling
    into one currency through several pairs.
  - **Why it does nothing here.**
    - Every pair has USD on one side (EUR/JPY was dropped, Q2), so each other currency is in
      exactly one pair, and its net exposure is that pair's position. In the default run they
      are identical in every hour. The cap is only a per-pair size limit.
    - At its default of 2× it equals the leverage cap, so even that limit can't be reached at a
      rebalance: one position can't be larger than all of them together.
    - The dollar, the one currency in every position, is exempt. In the default run every
      position was on the same side of the dollar in all 6,088 hours that held anything (short
      EUR/USD and long USD/JPY are both long USD), so the whole book was one dollar bet, at 1.95×
      equity on average.
    - The "hours above the cap" on Portfolio (EUR 232, JPY 284) are price drift between checks,
      the same drift that takes leverage above 2×. The cap never changed an order.
    - The figures above are from the placeholder-rate run. On real rates (entry 34) the portfolio
      holds only USD/JPY: something is held in 6,743 of 9,323 hours, long the dollar in 80% of
      them (SMA x MACD sometimes holds the short side), at 1.98× equity on average. JPY's net
      exposure is above the cap in 2,128 hours, much as leverage is above 2× in 2,046.
  - **Options raised.** A cap on net dollar exposure (in the default run it would bind whenever
    anything is held, since every position leans the same way on the dollar); a per-pair cap
    below the leverage cap (at 1× it would bind in 6,056 of the 6,088 hours); co-movement in the
    optimizer instead (Q4 item 1); or removing the setting.
- **P6** Per-trade estimates mix holding times of hours (MACD) and weeks (carry). The max-reward
  and min-risk objectives add those per-trade numbers as if they were comparable. The default
  Sharpe objective is less affected.
- **P14 Carry's trend filter flickers (found 1 Dec).**
  - On the placeholder-rate run, the 45 signals the portfolio never held were all Carry signals
    of 1 to 3 hours: 22 short EUR/USD and 23 long USD/JPY. Each closed on the strategy's own exit
    before the next 4-hour check. The blind book bought every one, and every one lost:
    −$10,500.95 in total, $2,418.47 of it costs. The Optimizer page records this as their missed
    P&L (`CHANGES.md` entry 27).
  - They cluster in the same sessions: four on USD/JPY on 18 Mar 2024, and more on 19 Sep 2024,
    13 Feb, 17 Mar and 25 Apr 2025. The filter switches on and off around its threshold.
  - On real rates (entry 34), 47 signals are never held. 22 are Carry USD/JPY signals of 1 to 3
    hours that closed before a check (−$5,315.47 in the blind book). The other 25 are SMA x MACD
    on USD/JPY: 14 closed before a check (−$6,204.68) and 11 got no weight (−$4,028.65; D4 above).
    Missed P&L in all: −$15,548.80.
  - The portfolio avoids them only because they close before a check. A minimum time held, or a
    band the trend must clear before the signal switches, would stop Carry sending them. Not
    measured yet.
- **P15 Which strategy–pairs get money rests on estimates inside their own noise (found 1 Dec).**
  - A strategy–pair sends signals when its 2023 estimate is above zero (entry 25). The estimates
    that decide it are all within one standard error of zero:

    | Strategy–pair | Estimate per trade | Standard error | Trades |
    |---|---|---|---|
    | Carry · USD/JPY | +6.78 bp | 11.97 bp | 63 |
    | SMA x MACD · USD/JPY | +0.75 bp | 4.62 bp | 136 |
    | Carry · EUR/USD | −0.45 bp | 9.17 bp | 47 |

  - It matters. With real rates (entry 34), Carry on EUR/USD moved 1.1 bp across zero and the
    default run moved by about $25,800, most of its jump from $99,696.20 to $127,895.91.
  - Options: require the estimate to clear some standard errors, shrink estimates toward zero by
    their noise, estimate over a longer period than one year, or let the optimizer size by
    confidence. Not measured yet.

### App

- **P11 The header doesn't stay at the top.** It is meant to (`position: sticky`), but it scrolls
  away because its wrapper `div` is exactly its own height. It has been so since the app was
  built. Making it stay would change how the app scrolls, so it was offered to Austin (30 Nov).
- **P12 Overlapping periods aren't flagged.** The Streamlit page warned when the tuning,
  estimation and simulation periods overlap ("results are not out-of-sample"). The desktop app's
  Settings only says "Keep the periods apart", and nothing warns when they do overlap.

## Resolved

- **A strategy that couldn't get money still moved the portfolio (was P13), 1 Dec.** Checks run
  on the clock, every 4 hours, and act only if a signal opened or closed since the previous check.
  Signals from strategy–pairs with an estimate at or below zero counted, so they set off
  re-optimizations that resized the held positions: 1,279 of the default run's 1,590 rebalance
  log entries, with 151 resizing fills. Austin: "strategies that don't make money should not even
  send trading signals … the optimizer is meant for profitable strategies." Now they send none
  (`CHANGES.md` entry 25). The default run went from $99,839.92 to $99,665.06, and adding
  strategies that don't qualify changes nothing.
- **Push target (was Q1), 30 Nov.** Neel's repo, `neelbarve/AlgoTradingPortOptim` (Austin: "push
  to Neel's repo"). Still one batch near the end. The push needs write access there for the
  GitHub account git signs in with; check that before pushing (Neel can add it as a collaborator).
- **EUR/JPY (was Q2, P3), 30 Nov.** Dropped (Austin: "we don't care about that pair anymore"). It is
  out of the code and the README (`CHANGES.md` entry 18), and since entry 21 there is no list of
  expected pairs at all: the pairs are the candle files in the data folder.
- **The handover's Rebalancing row (was P8), 30 Nov.** Explained: that row is for SMA, Carry and
  Nelstein1, the default before MACD was added on 25 Nov, while the rest of the handover's
  results are for all four strategies. Neel's final code run without MACD reproduces it exactly
  ($16.1k of costs at 1 hour to $5.9k at 48 hours, best 48 hours at −7.41%, worst 12 hours at
  −20.60%). The handover is kept as he wrote it; the README says what each of its results covers,
  and `CHANGES.md` entry 19 has both tables.
- **Finalize items done, 30 Nov.** The Streamlit page and Nelstein1 removed, with the code and
  packages only they used (`CHANGES.md` entry 20); pairs from the data folder, each strategy file
  listing its pairs (entry 21); the About page's two diagrams drawn as SVG (entry 22).

- **Rebalancing's nine blues were too close to tell apart (was P9), 30 Nov.** The equity chart now
  draws your setting in orange on top. The other eight intervals are faint blue lines with one
  legend entry, and hover names each. Details in `CHANGES.md`, entry 12.

- **Settings boxes dropped values off their step grid (was P10), 30 Nov.** Every number box now
  takes any typed value. The − and + beside it, and the arrow keys, still move it by the field's
  step. Fixing it turned up an older bug: Run and Tuning picks reloaded the page, which put the
  settings back to the defaults. That is fixed too. Details in `CHANGES.md`, entry 11.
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
