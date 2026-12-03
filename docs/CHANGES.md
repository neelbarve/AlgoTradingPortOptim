# Changes since the handover

A detailed record of every change made to the project after Neel's handover on 25 Nov 2026
(commit `bca0cdc` on `neelbarve/AlgoTradingPortOptim`). A shorter summary for Neel will be built
from it. Each entry gives what changed, why, the files touched, the effect on results, and how
it was checked. Open questions and known problems are kept separately in `OPEN_ITEMS.md`; both
live in `docs/` (entry 14), and file paths here are from the project folder.

## Baseline

Neel's code at `bca0cdc`, run headless on its default settings (Streamlit `AppTest`, all 12
tabs, no errors):

| Measure | Value |
|---|---|
| Final equity | $79,706 (−20.29%) |
| Sharpe | −1.72 |
| Max drawdown | 22.36% |
| Costs paid | $15,751 |
| Trades taken / fills | 1,591 / 3,848 |

This matches the handover's headline result. Unless an entry says otherwise, a change leaves
these numbers as they are.

## 28 Nov 2026

### 1. Project setup (no code change)

- **Data.** Created `currencydata_raw/` in the project root, where `fxsim/config.py` (`DATA_DIR`),
  the README and `.gitignore` expect it. Copied in the five FX files unchanged from the course
  dataset: `EURUSD`, `GBPUSD`, `AUDUSD`, `USDCAD`, `USDJPY` `_1h_2020-07-01_to_2025-06-30_UTC.csv`.
  Each copy was confirmed byte-identical to its source. All five have the same columns, run
  2020-07-01 04:00 to 2025-07-01 04:00 UTC, and have no duplicate timestamps, missing values or
  high/low errors. The folder is git-ignored. There is still no EUR/JPY file (open item Q2).
- **Git.** The folder was a zip download. It is now a git repo on Neel's history: `origin` is
  `neelbarve/AlgoTradingPortOptim`, and `main` tracks `origin/main`. The zip matched `bca0cdc`
  exactly. Commits use a repo-local identity (ajd295-byte). Nothing has been pushed; changes go up
  in one batch near the end.
- **October plan.** `Simulated FX Strategy Portfolio Implementation Plan.pdf` moved into the
  project root. `.gitignore` already lists it, so it stays local.
- **Packages.** Installed streamlit 1.67.0, plotly 7.2.0 and numba 0.68.1 into Python 3.14.2.
  `pip check` is clean. Before this the app could not start.
- **`OPEN_ITEMS.md`** added: the running list of questions and problems.
- **`APP_MAP.md`** added: the section-by-section review of the app (sidebar and 12 tabs), ahead
  of moving it out of Streamlit.

### 2. `requirements.txt`: statsmodels added

- **Why.** `app.py` imports `fxsim.seasonality` at the top, and that module imports statsmodels
  (`statsmodels.api`, `acorr_ljungbox`, `SARIMAX`). statsmodels was not in `requirements.txt`, so a
  fresh `pip install -r requirements.txt` gave an app that failed on import.
- **Change.** Added `statsmodels` as the last line of `requirements.txt`.
- **Effect.** None on results.

### 3. Gap rule written down (no behaviour change)

- **Why.** How the code handles hours with no bar was never written down. The October plan listed
  "hours with no bar produce no signals or fills" and "timestamps line up across pairs" as *to
  confirm*, and neither was confirmed. Austin confirmed the rule the code already follows.
- **The rule.**
  - Nothing is filled in.
  - Weekends and holidays (Christmas, New Year's Day) have no bars, so nothing is signalled or
    traded then.
  - An hour missing from any pair is dropped from every pair, so all pairs share one clock
    (`fxsim/data.py`, `align`: the intersection of the pairs' timestamps).
  - Across a gap, the next bar's return runs from the last close. Carry and cash interest accrue
    for the clock time that passed. A stop that the price gaps past fills at the open.
- **Where it is now written.**
  - `README.md`, Data section: a new paragraph.
  - `app.py`, Assumptions tab: two new rows at the top of the table, *Data / Missing hours* and
    *Data / Closed market*.
  - `app.py`, Methodology tab, "The rules in detail" → Data: the bullet "Only hours present for
    every pair are kept…" now ends "Nothing is filled in."
- **What the gaps are in the five files** (for reference):
  - 261 weekends. The market shuts Fri 20:00 or 21:00 UTC and reopens Sun 21:00 or 22:00; the
    hour moves with US daylight saving.
  - Holiday closures in all five pairs: Christmas Day 2023 and 2024 (14 bars each) and New Year's
    Day 2025 (24 bars), plus longer weekends when Christmas or New Year falls next to one.
  - Single hours missing from some pairs: 2023-07-12 12:00 (AUD, CAD), 2024-12-17 15:00 (all but
    EUR), 2024-12-25 05:00 (AUD), and a few holiday-edge hours (GBP 2020-12-25 07:00, 2023-01-01
    22:00, 2023-12-24 23:00; CAD 2022-10-09 21:00, 2023-01-01 22:00).
  - Aligning drops 7 hours in total (31,182 → 31,175).
- **Effect.** None on results; text only.

### 4. 30-minute rebalance interval removed

- **Why.** The data has one bar per hour, so a check every 30 minutes fires on exactly the same
  bars as a check every hour. The sweep already detected this: it never ran the 30-minute case
  and copied the 1-hour result into its row with the note "same checks as 1 hour". The option
  added a duplicate row, a duplicate sidebar choice, and code whose only job was to catch the
  duplicate.
- **Changes.**
  - `fxsim/pipeline.py`
    - `REBALANCE_INTERVALS` is now `(1, 2, 4, 6, 8, 12, 24, 30, 48)`; `0.5` removed.
    - `rebalance_sweep`: the twin detection is gone. It built every interval's check schedule,
      compared it with the ones already run, and tagged duplicates with `same_as`. Only the
      30-minute case ever matched. The function now runs `portfolio_stage` once per interval and
      returns `{hours: result}`. Its docstring is shortened to match.
  - `fxsim/portfolio.py`, `clock_schedule` docstring: "any interval of an hour or less checks on
    every bar" → "a 1-hour interval checks on every bar".
  - `app.py`
    - The sidebar's "Check for rebalancing every" list (built from `REBALANCE_INTERVALS`) no
      longer offers 30 min.
    - `fmt_hours`: the branch that printed intervals under an hour as minutes is removed.
    - `c_sweep`: `same_as` dropped from the fields it keeps.
    - Rebalancing tab: intro text now says "every hour up to every 48 hours"; the table's *Note*
      column is removed; the equity-curve chart no longer skips duplicate runs; the rank
      correlations in the "Reading it" caption use every row (there are no duplicates left to
      filter out); the caption's last sentence ("Thirty-minute checks equal hourly ones…") is
      removed.
    - Overview tab, list of stages: the Rebalancing line says "every hour to every 48 hours".
  - The equity-curve colour ramp has 10 shades. The 30-minute run used the lightest, but it was
    always skipped, so the lightest shade never showed. Now the 1-hour curve takes it, and each
    curve moves one shade lighter.
- **Effect.** None on results. Neel's original code and the new code were both run headless on
  defaults, and every interval from 1 hour to 48 hours gave identical numbers. The headline result
  (4-hour checks) is unchanged. The Rebalancing tab on defaults:

  | Every | Final equity | Total return | Sharpe | Max drawdown | Rebalances | Fills | Trades | Costs |
  |---|---|---|---|---|---|---|---|---|
  | 1 hour | $76,254 | −23.75% | −1.93 | 25.86% | 2,606 | 4,271 | 1,812 | $17,581 |
  | 2 hours | $74,387 | −25.61% | −2.07 | 27.55% | 2,135 | 4,278 | 1,720 | $16,472 |
  | 4 hours | $79,706 | −20.29% | −1.72 | 22.36% | 1,572 | 3,848 | 1,591 | $15,751 |
  | 6 hours | $78,885 | −21.11% | −1.81 | 23.39% | 1,238 | 3,548 | 1,517 | $15,060 |
  | 8 hours | $82,139 | −17.86% | −1.59 | 20.01% | 1,042 | 3,302 | 1,454 | $14,701 |
  | 12 hours | $80,642 | −19.36% | −1.75 | 22.01% | 782 | 3,002 | 1,371 | $13,769 |
  | 24 hours | $82,011 | −17.99% | −1.77 | 20.76% | 426 | 2,313 | 1,163 | $11,902 |
  | 30 hours | $79,819 | −20.18% | −2.03 | 22.54% | 370 | 2,095 | 1,083 | $10,888 |
  | 48 hours | $86,960 | −13.04% | −1.60 | 15.66% | 250 | 1,640 | 889 | $9,299 |

- **Found while checking.** These numbers come from Neel's own final code, yet they don't match the
  handover's Rebalancing row ("$16.1k at 1 h to $5.9k at 48 h", "best 48 h −7.4%, worst 12 h
  −20.6%", "returns do not trend with the interval"). On the shipped code, costs run $17.6k at
  1 hour to $9.3k at 48 hours, the best is 48 hours at −13.04%, the worst is 2 hours at −25.61%,
  and the app's own caption reports returns rising with the interval (rank correlation +0.82).
  The handover row looks out of date. Logged as P8 in `OPEN_ITEMS.md`. Explained on 30 Nov
  (entry 19): the row is for SMA, Carry and Nelstein1, the default before MACD was added.

## 29 Nov 2026

### 5. New signals can enter between checks (new default)

- **Why.** Reviewing the Rebalancing tab showed that longer check intervals hold much less money
  in the market. Average leverage fell from 2.00× with 1-hour checks to 1.21× with 48-hour checks.
  An exit between checks closed its position at once, but the capital it freed sat idle until the
  next check, and any new signal had to wait for that check too. Since the strategies lose money,
  holding less looked better: 48 hours topped the table at −13.04%. Divided by average leverage,
  though, every interval lost about the same (−9.8% to −14.2%, no trend). Austin asked for entry
  signals to be taken before the check when there is spare capital.
- **The rule** (each point decided by Austin):
  - Only a signal with a positive estimated return can enter, the same test a check applies.
  - The size is the capital freed by exits since the last check. Under the default objective
    every check puts all the capital to work (it sizes to the leverage cap), so between checks the
    only spare capital is what exits free. The other two objectives can choose to hold less; using
    only what exits freed, never more than the cap allows, keeps that choice.
  - A signal on a pair where the account holds the other side waits for the check, as before.
  - It is a switch, on by default. Switched off, the simulation is Neel's original.
- **Details chosen while building it** (not raised with Austin; easy to change):
  - Only signals that appeared since the last check qualify. A signal the last check already
    weighed (and gave zero) still waits.
  - If several qualify at once, they share the freed capital in the optimizer's own mix
    (estimated return ÷ variance). If new signals disagree on a pair, only the side with the
    higher estimate qualifies, as at a check.
  - The currency cap still applies: the new positions are scaled down until no currency's net
    exposure would pass it. A size under the smallest trade worth making (1% of equity by default)
    is skipped, and that capital stays available.
  - Positions already held are not resized. Capital freed by a stop inside a bar can be used from
    the next bar's open. Every check resets the freed amount to zero, since a check re-weighs
    everything.
  - The entry still counts as a change for the next check, so that check re-optimizes as usual.
- **Changes.**
  - `fxsim/portfolio.py`
    - Module docstring: a paragraph on entering between checks.
    - `simulate`: new argument `enter_between_checks: bool = True`, documented in its docstring.
    - Two new pieces of state: `freed` (USD notional closed by exits since the last check, not yet
      re-used) and `since_check` (assets whose signal appeared after the last check).
    - New inner function `fund_between`: applies the rule above and returns the notional to open
      for each qualifying signal.
    - Main loop: an exit at the open, or a stop or target inside the bar, adds its notional to
      `freed`. A new signal is added to `since_check`. The open-of-bar block also runs when a
      signal from an earlier bar is still waiting and capital has since been freed. When no
      rebalance is due, `fund_between` sizes the new positions and they are bought at that open.
      `freed` and `since_check` are cleared on every check bar.
    - A pair's order that includes such an entry is logged with fill reason
      `"entry between checks"` instead of `"rebalance"`.
    - New output `between_entries`: one row per entry, with time, asset, pair, side, weight
      (× equity) and the room available (× equity).
  - `fxsim/pipeline.py`: `PortfolioSettings` gains `enter_between_checks: bool = True`;
    `portfolio_stage` passes it on, and so `rebalance_sweep` does too.
  - `app.py`
    - Sidebar, Portfolio group: new checkbox "Enter new signals between checks" (on), with help
      text. The check-interval help now says entries can also happen between checks.
    - `c_simulate` and `c_sweep` take the switch (it is part of their cache keys); `c_sweep` also
      keeps `between_entries`.
    - Portfolio tab: the paragraph mentions the rule when it is on. The rebalance-log heading
      counts the entries between checks.
    - Methodology tab: when the switch is on, the "While trading" diagram gets a decision ("New
      signal waiting and capital freed by an exit since the check?") on the check's "no" branch,
      leading to "New signals take the freed capital". The caption and the Rebalancing rules gain
      a line describing it. The first "Investing" rule now says a new signal is bought at the
      next bar's open if exits since the last check freed capital for it, and otherwise at the
      next check. (This rule was missed at first and fixed the same day, during the Methodology
      review.)
    - Assumptions tab: the Fills "Timing" and "Rebalance check" rows mention the exception, and a
      new Fills row "Between checks" gives the rule. These appear only when the switch is on.
    - Rebalancing tab: the intro adds one sentence when the switch is on. The "Reading it" caption
      is unchanged for now; Austin will decide on it after seeing these results.
  - `README.md`: the opening paragraph and the `fxsim/portfolio.py` line in the module table
    mention it.
- **Effect.** The headline result changes, because the new default is on:

  | Default run (4-hour checks) | Switch off (Neel's) | Switch on (new default) |
  |---|---|---|
  | Final equity | $79,706 (−20.29%) | $77,104 (−22.90%) |
  | Sharpe | −1.72 | −1.89 |
  | Max drawdown | 22.36% | 25.00% |
  | Costs paid | $15,751 | $17,025 |
  | Trades / fills | 1,591 / 3,848 | 1,642 / 3,879 |
  | Rebalances | 1,572 | 1,576 |
  | Entries between checks | 0 | 504 |
  | Average leverage | 1.91× | 1.96× |

  386 of the 504 entries (77%) are a strategy flipping sides on one pair: the long exits and the
  new short takes its capital at the same open, or the reverse. 431 of the 504 are MACD, 41 Carry,
  32 Nelstein1. The median entry is 0.45× equity. With strategies that lose, more money in the
  market loses more, so the result is worse.

  Rebalancing tab with the switch on:

  | Every | Total return | Sharpe | Max drawdown | Rebalances | Entries between checks | Fills | Trades | Costs | Average leverage |
  |---|---|---|---|---|---|---|---|---|---|
  | 1 hour | −23.75% | −1.93 | 25.86% | 2,606 | 0 | 4,271 | 1,812 | $17,581 | 2.00× |
  | 2 hours | −25.25% | −2.04 | 27.28% | 2,137 | 289 | 4,259 | 1,731 | $16,944 | 1.98× |
  | 4 hours | −22.90% | −1.89 | 25.00% | 1,576 | 504 | 3,879 | 1,642 | $17,025 | 1.96× |
  | 6 hours | −22.94% | −1.89 | 25.19% | 1,238 | 638 | 3,666 | 1,582 | $16,990 | 1.94× |
  | 8 hours | −20.61% | −1.73 | 22.79% | 1,044 | 664 | 3,450 | 1,558 | $17,129 | 1.94× |
  | 12 hours | −21.68% | −1.81 | 23.85% | 783 | 753 | 3,253 | 1,511 | $16,995 | 1.91× |
  | 24 hours | −20.41% | −1.67 | 22.63% | 426 | 865 | 2,760 | 1,402 | $16,851 | 1.90× |
  | 30 hours | −21.91% | −1.79 | 23.99% | 370 | 896 | 2,610 | 1,380 | $16,465 | 1.89× |
  | 48 hours | −21.50% | −1.73 | 23.62% | 250 | 955 | 2,324 | 1,313 | $16,369 | 1.88× |

  Average leverage now stays between 1.88× and 2.00× at every interval, so the intervals are
  compared at nearly the same exposure. Returns fall in a narrow band (−20.41% to −25.25%) and
  costs hardly move ($16.4k to $17.6k). The tiles read: best total return 24 hours (−20.41%), best
  Sharpe 24 hours (−1.67), worst 2 hours (−25.25%). With 1-hour checks every bar is a check, so
  the switch changes nothing there.
- **Checked.**
  - Switch off: the pipeline gives $79,706.03, 3,848 fills and 1,591 trades, identical to the
    baseline, and the Rebalancing tab's nine runs match entry 4's table exactly.
  - The whole app ran headless with the switch on and then off: all tabs, no exceptions or
    errors. With it off, the Overview tiles and the Rebalancing tiles match the baseline.
  - The Methodology diagram's graph text was pulled from the running app and checked by eye, with
    braces and brackets balanced. No Graphviz renderer is installed here to draw it.

### 6. Expected returns measured after costs (replaces the before-cost estimate)

- **Why.** The Methodology review found that the test for which signals can get money used each
  strategy–pair's mean return per trade *before* costs. Costs, about 3 basis points per round
  trip, are the biggest part of the portfolio's loss. Counting them, 4 of the 9 strategy–pairs
  that got money had a negative estimate (MACD EUR/USD and Nelstein1 on EUR/USD, GBP/USD and
  AUD/USD; the full table is in `APP_MAP.md` section 4). Austin: "the strats should be backtested
  for EV with cost included". He chose to replace the old estimate rather than add a switch.
- **The rule.** Each strategy–pair's expected return is the mean of its estimation-period
  per-trade returns *after* costs (the same transaction cost and slippage the portfolio pays),
  minus the cash interest its margin gives up over an average holding time. Its risk is unchanged:
  the standard deviation of per-trade returns before costs.
- **Knock-on change in the optimizer** (Austin's choice). The two non-default objectives (most
  reward under a risk cap; least risk above a reward floor) subtract the cost of changing each
  weight. With costs now inside the estimate, that would charge a new position's entry twice. The
  charge now applies only to positions already held (current weight above zero). One limit: a held
  position cut to zero is still charged, because the solver needs a smooth cost and can't make
  "exactly zero" free while charging any cut. The default Sharpe objective has no such charge, so
  it is unaffected.
- **Changes.**
  - `fxsim/estimation.py`
    - Module docstring: the estimate is after costs and above cash; risk is before costs.
    - `estimate_asset`: `excess_ret` (the number the optimizer uses) is now
      `mean(ret_net) − hurdle` instead of `mean(ret_gross) − hurdle`. `mean_ret` (before costs),
      `mean_ret_net` and `std_ret` are reported as before.
  - `fxsim/optimizer.py`
    - `optimize_weights`: `slip` is set to zero for signals with no current weight before either
      objective's solver runs. Docstring updated.
    - `frontier` docstring: after-cost expected returns, no charge for changing weights.
  - `app.py`
    - Estimation tab: the paragraph says the expected return is after costs and the risk before
      costs; the chart's y-axis is now the after-cost mean ("Mean return per trade, after costs");
      the table columns read "Mean before costs (%)" and "After costs, above cash (%)"; the
      caption says "after costs and the cash interest".
    - Methodology tab: the estimation rule and the Investing rule say "after costs".
    - Assumptions tab: the Portfolio "Estimates" and "Sharpe objective" rows describe the new
      rule.
- **Effect.** Only 5 of the 20 strategy–pairs now qualify: MACD on GBP/USD, AUD/USD and USD/JPY;
  Carry on EUR/USD and USD/JPY. Nelstein1 is no longer held at all, and neither is MACD EUR/USD.

  | Default run (4-hour checks) | Neel's code | After entry 5 | After entry 6 (new default) | Entry 6, between-checks switch off |
  |---|---|---|---|---|
  | Final equity | $79,706 (−20.29%) | $77,104 (−22.90%) | $78,150 (−21.85%) | $80,867 (−19.13%) |
  | Sharpe | −1.72 | −1.89 | −1.66 | −1.50 |
  | Max drawdown | 22.36% | 25.00% | 25.67% | 23.19% |
  | Costs paid | $15,751 | $17,025 | $16,777 | $15,883 |
  | Trades / fills | 1,591 / 3,848 | 1,642 / 3,879 | 982 / 2,079 | 926 / 2,413 |
  | Entries between checks | 0 | 504 | 619 | 0 |
  | Average leverage | 1.91× | 1.96× | 1.98× | 1.91× |
  | Strategy–pairs held | 9 | 9 | 5 | 5 |

  Trades fall by 40% but costs hardly fall: the same capital is spread over fewer strategy–pairs,
  so each trade is larger. By pair at the end: AUD/USD −$13,872, GBP/USD −$9,463, EUR/USD −$1,317,
  USD/JPY +$2,763, USD/CAD $0.

  **Neel's result can no longer be reproduced from the app.** Switching off entries between
  checks now gives $80,867, not $79,706. To compare against the handover, use the "Neel's code"
  column, or run commit `bca0cdc`.

  Rebalancing tab, new default (switch on):

  | Every | Total return | Sharpe | Max drawdown | Rebalances | Entries between checks | Fills | Trades | Costs | Average leverage |
  |---|---|---|---|---|---|---|---|---|---|
  | 1 hour | −21.39% | −1.61 | 24.67% | 2,590 | 0 | 2,472 | 1,037 | $17,480 | 2.00× |
  | 2 hours | −21.47% | −1.62 | 24.88% | 2,126 | 390 | 2,283 | 1,004 | $16,984 | 1.99× |
  | 4 hours | −21.85% | −1.66 | 25.67% | 1,570 | 619 | 2,079 | 982 | $16,777 | 1.98× |
  | 6 hours | −21.35% | −1.63 | 25.18% | 1,235 | 728 | 2,023 | 976 | $16,613 | 1.98× |
  | 8 hours | −20.39% | −1.57 | 24.43% | 1,042 | 731 | 1,961 | 969 | $16,741 | 1.98× |
  | 12 hours | −20.67% | −1.59 | 24.44% | 778 | 810 | 1,895 | 967 | $16,496 | 1.97× |
  | 24 hours | −19.35% | −1.51 | 22.54% | 426 | 869 | 1,784 | 957 | $16,421 | 1.96× |
  | 30 hours | −20.06% | −1.56 | 23.49% | 370 | 873 | 1,721 | 948 | $16,070 | 1.96× |
  | 48 hours | −19.63% | −1.52 | 23.38% | 250 | 892 | 1,628 | 951 | $16,218 | 1.95× |

  All intervals now sit between −19.35% and −21.85%. The 4-hour default is the worst of them,
  by under 0.5 points.
- **Checked.**
  - The whole app ran headless on defaults, and again with entries between checks switched
    off: all tabs, no exceptions or errors.
  - Both non-default objectives ran on the default run without errors: most reward under a risk
    cap gave $88,842 (−11.16%, Sharpe −0.83); least risk above a reward floor gave $72,753
    (−27.25%, Sharpe −2.02). Their results before this change were not measured, so how much it
    moved them is not known.

### 7. Slippage follows the hour of the day

- **Why.** The Seasonality tab said the hour-of-day cycle in move size was "priced in" because
  slippage scales with recent volatility. Austin asked for that to be verified, and it was wrong.
  Slippage was charged on the standard deviation of the last 24 hourly returns. That window always
  spans a full day, so the daily cycle averages out. Over 2024-01-01 to 2025-06-30, a bar's average
  move differed 2.4× to 3.7× between a pair's busiest and quietest hour, but the volatility
  slippage was charged on differed 1.01×. EUR/USD moved 1.75× its daily average at 14:00 UTC and
  0.53× at 04:00, and paid the same slippage in both. Austin chose to make slippage follow the
  hour.
- **The rule.** Each bar's slippage volatility is the old 24-hour figure times an hour-of-day
  factor. The factor is the mean absolute return at that UTC hour over its last 20 occurrences,
  divided by the mean absolute return over every hour in the same span. Everything is lagged, so
  only data before the bar is used.
  - Because the factors average 1 across the day, the overall level of slippage is unchanged
    (0.99× the old level in every period and pair); only its spread across the day changes.
  - Returns that span a market closure are left out of the factor. A weekend gap still counts
    once, through the 24-hour figure, as Neel designed it (the week's first hours cost more).
  - The factor is 1 until an hour has 10 past occurrences.
- **Details chosen while building it** (not raised with Austin; easy to change):
  - 20 occurrences per hour (`HOUR_VOL_DAYS`).
  - Mean absolute returns rather than root-mean-square. A first version used root-mean-square,
    and it lowered average slippage by about 10%, because the factors then average below 1.
  - The hour factor scales the existing 24-hour figure rather than replacing it, so slippage
    still rises on a volatile day.
  - There is no switch; the old rule is gone.
- **How closely it follows the hour.** The new slippage volatility's shape across the day correlates 0.99–1.00 with the
  actual average move by hour, for every pair, in the tuning, estimation and simulation periods.
  For EUR/USD in 2024–25, by hour (1.00 = the day's average):

  | UTC hour | 02 | 04 | 07 | 12 | 13 | 14 | 15 | 20 | 21 |
  |---|---|---|---|---|---|---|---|---|---|
  | Actual move | 0.65 | 0.53 | 1.43 | 1.57 | 1.67 | 1.75 | 1.51 | 0.61 | 0.57 |
  | New slippage volatility | 0.67 | 0.53 | 1.43 | 1.59 | 1.72 | 1.77 | 1.53 | 0.62 | 0.45 |

  At 21:00 the factor is lower than the actual move, because Sunday's first bars (with the
  weekend gap) are left out of the factor and counted through the 24-hour figure instead.
- **Changes.**
  - `fxsim/config.py`: new constant `HOUR_VOL_DAYS = 20`.
  - `fxsim/data.py`: new function `hourly_vol` (the rule above); `build_market` uses it for each
    pair's `vol`, which is what the backtest engine and the portfolio charge slippage on.
    `trailing_vol` is kept as the base (and is still used by `fxsim/study.py`). The `PairArrays.vol`
    comment is updated.
  - `fxsim/engine.py`: module docstring.
  - `app.py`: the slippage help text in the sidebar, the Methodology costs rule, and the
    Assumptions "Slippage" row describe the new rule. The Seasonality summary's "priced in"
    sentence now says slippage scales by each hour's recent typical move. `HOUR_VOL_DAYS` is
    imported from config.
  - `README.md`: the execution-defaults sentence.
- **Effect** (both earlier changes in place):

  | Default run | Before (entry 6) | After |
  |---|---|---|
  | Final equity | $78,150 (−21.85%) | $77,919 (−22.08%) |
  | Sharpe | −1.66 | −1.65 |
  | Max drawdown | 25.67% | 26.08% |
  | Slippage / transaction costs | $5,960 / $10,817 | $6,393 / $10,821 |
  | Trades / fills | 982 / 2,079 | 982 / 2,098 |

  Tuning picks the same parameters for all four strategies, the same five strategy–pairs qualify,
  and the estimates move by 0.1 to 0.3 basis points. Slippage rises 7% even though its average
  level per hour is unchanged, because the portfolio's fills bunch into busy hours: 35% of them
  fall between 12:00 and 16:00 UTC, 5 of the 24 hours. Per fill, slippage now runs from 0.2 bp in
  the quietest hour to 0.88 bp in the busiest. With entries between checks switched off, the
  result is $80,764 (−19.24%).

  Rebalancing tab on the new default:

  | Every | Total return | Sharpe | Max drawdown | Rebalances | Entries between checks | Fills | Trades | Costs | Average leverage |
  |---|---|---|---|---|---|---|---|---|---|
  | 1 hour | −21.51% | −1.60 | 24.98% | 2,589 | 0 | 2,494 | 1,037 | $17,778 | 2.00× |
  | 2 hours | −21.65% | −1.62 | 25.24% | 2,123 | 390 | 2,304 | 1,004 | $17,410 | 1.99× |
  | 4 hours | −22.08% | −1.65 | 26.08% | 1,571 | 619 | 2,098 | 982 | $17,214 | 1.98× |
  | 6 hours | −21.64% | −1.63 | 25.66% | 1,235 | 728 | 2,040 | 976 | $17,131 | 1.98× |
  | 8 hours | −20.62% | −1.57 | 24.80% | 1,042 | 731 | 1,976 | 969 | $17,176 | 1.98× |
  | 12 hours | −20.94% | −1.59 | 24.92% | 778 | 810 | 1,913 | 967 | $17,040 | 1.97× |
  | 24 hours | −19.46% | −1.50 | 22.85% | 426 | 871 | 1,795 | 958 | $16,800 | 1.96× |
  | 30 hours | −20.12% | −1.54 | 23.82% | 370 | 873 | 1,731 | 948 | $16,423 | 1.96× |
  | 48 hours | −19.86% | −1.52 | 23.79% | 250 | 893 | 1,630 | 952 | $16,534 | 1.95× |

- **Checked.** The whole app ran headless on defaults and with entries between checks off: all
  tabs, no exceptions or errors. Only the Seasonality computation is cached to disk, and it
  doesn't use slippage, so no stale results carry over. A Streamlit server that was already
  running needs a restart to pick up the change.

### 8. Tuning freezes walk-forward's next pick (was: best K-fold mean)

- **Why** (P5). The frozen set was the one with the best mean score over the K-fold test blocks.
  Those blocks tile the whole tuning period, so this was the in-sample best: on defaults it was
  the best full-period set for SMA, MACD and Carry alike. The training slices and the embargo only
  filled the per-fold display, and walk-forward never fed the choice. So four sidebar settings
  (walk-forward training window and test block, number of folds, embargo) could not change the
  frozen parameters. Tested: an embargo of 0, 48, 200 or 500 bars, and 2 to 10 folds, all gave the
  same sets. Austin chose to pick by walk-forward.
- **The rule.** The frozen set is walk-forward's next pick: the best set, by the tuning measure,
  over the last `train_months` of the tuning period (12 by default). It's the step after the last
  tested window, re-picked on the most recent data, as walk-forward would trade it. The earlier
  windows and K-fold are kept as out-of-sample checks on that way of choosing.
  - *Not* the latest tested window's pick. That window trains on 2021-10 to 2022-09, and would
    have given SMA 20/200, MACD 48/52/18 and Carry trend 200. Claude first described those values
    as "trained on the last 12 months", which was wrong. Austin chose between the two once it was
    corrected.
- **Changes.**
  - `fxsim/tuning.py`
    - Module docstring: states the rule.
    - New function `walk_forward_pick`: the best set over the last `train_months` months, with
      its score and the window's dates.
    - `tune`: `suggested` (which `fxsim/pipeline.py` and the app freeze) is now that pick. The
      K-fold choice is kept as `kfold_suggested`, and the pick's details as `pick`.
    - `suggest_from_kfold`: docstring says it is for comparison only.
  - `app.py`
    - Tuning tab: the paragraph states the rule. The picker is labelled "default: walk-forward's
      next pick", and a caption under it gives the pick, its score and window, and what K-fold
      would have picked. The Nelstein1 per-pair note says the same.
    - Sidebar: the walk-forward training-window control gets help text saying it sets the window
      the frozen parameters are picked on.
    - Methodology tuning rule and Assumptions "Tuning, Method" row: state the rule. This also
      covers the Methodology wording fix that section 4 had planned for the final app.
- **Effect.** On defaults the frozen sets are:

  | Strategy | Before (best K-fold mean) | After (walk-forward's next pick) |
  |---|---|---|
  | SMA | fast 40, slow 200 | fast 40, slow 200 (same) |
  | MACD | fast 48, slow 52, signal 18 | **fast 24, slow 26, signal 18** |
  | Carry | trend 400 | trend 400 (same) |
  | Nelstein1 (per pair) | EUR (72, 1.5, 4, 2.0), GBP (168, 3.0, 8, 0.5), AUD (168, 1.5, 8, 2.0), CAD (168, 3.0, 2, 2.0), JPY (24, 2.0, 8, 1.0) | EUR (168, 3.0, 2, 2.0), GBP (72, 1.5, 8, 2.0), AUD (168, 1.5, 8, 2.0), CAD (168, 1.5, 8, 2.0), JPY (24, 2.0, 8, 0.5) |

  The new MACD set is much faster: 281 to 319 trades per pair in 2023, up from 174 to 190. After
  costs and the cash hurdle, it loses on every pair (−0.44 to −3.30 basis points per trade). So
  **only Carry on EUR/USD (+0.67 bp) and USD/JPY (+5.92 bp) now qualify**, and the portfolio is a
  two-position carry book:

  | Default run | Before (entry 7) | After |
  |---|---|---|
  | Final equity | $77,919 (−22.08%) | $99,799 (−0.20%) |
  | Sharpe | −1.65 | −0.31 |
  | Max drawdown | 26.08% | 16.30% |
  | Costs paid | $17,214 | $7,455 |
  | Trades / fills | 982 / 2,098 | 128 / 563 |
  | Entries between checks | 619 | 28 |
  | Rebalances | 1,571 | 1,782 |
  | Average leverage | 1.98× | 1.30× |
  | Strategy–pairs held | 5 | 2 |

  Carry EUR/USD lost $20,142 over 75 trades; Carry USD/JPY made $17,761 over 53. The account
  holds nothing in 3,235 of 9,323 hours (35%). The better result comes from no longer holding the
  losing MACD book, not from anything that earns: Sharpe is still negative against the 4% cash
  rate. There are more rebalances because the faster MACD signals still trigger checks, even
  though none of them can get money. With entries between checks off, the result is $100,160
  (+0.16%).

  Rebalancing tab on the new default:

  | Every | Total return | Sharpe | Max drawdown | Rebalances | Entries between checks | Fills | Trades | Costs | Average leverage |
  |---|---|---|---|---|---|---|---|---|---|
  | 1 hour | −1.34% | −0.36 | 17.44% | 3,143 | 0 | 824 | 173 | $11,067 | 1.33× |
  | 2 hours | +0.20% | −0.29 | 15.33% | 2,493 | 1 | 694 | 145 | $9,143 | 1.31× |
  | 4 hours | −0.20% | −0.31 | 16.30% | 1,782 | 28 | 563 | 128 | $7,455 | 1.30× |
  | 6 hours | −2.46% | −0.43 | 17.67% | 1,369 | 49 | 543 | 128 | $7,170 | 1.29× |
  | 8 hours | +1.05% | −0.25 | 17.21% | 1,108 | 46 | 473 | 120 | $6,958 | 1.28× |
  | 12 hours | −6.90% | −0.66 | 20.04% | 811 | 62 | 442 | 124 | $6,841 | 1.26× |
  | 24 hours | −4.12% | −0.52 | 20.21% | 438 | 76 | 387 | 125 | $6,698 | 1.23× |
  | 30 hours | −6.25% | −0.63 | 18.01% | 371 | 81 | 385 | 126 | $6,202 | 1.22× |
  | 48 hours | −2.64% | −0.45 | 18.82% | 260 | 85 | 342 | 126 | $6,525 | 1.19× |

- **Checked.** The whole app ran headless on defaults and with entries between checks off: all
  tabs, no exceptions or errors.

### 9. The desktop app: Plotly Dash, built as a standalone exe

- **Why.** The app review (`APP_MAP.md`) is finished. The app moves off Streamlit onto Plotly
  Dash, the package LiquidityPred's app runs on, with its own design. Austin: "the mockup should be
  basically the final app, a standalone .exe that we will finalize". The design-canvas mockup
  published earlier (claude.ai artifact) was the wrong format and is replaced by this.
- **What it is.** A local Dash server in its own window, packaged with PyInstaller, laid out like
  LiquidityPred's build: `dist/FXPortfolio/FXPortfolio.exe`, with the same `--no-window --port`
  options for checks.
  - The window is pywebview (Edge WebView2). If no native window can open, the app falls back to
    the default browser.
  - It runs the same `fxsim` engine as the Streamlit page. Its default run gives the final-app
    default: $99,840 (−0.16%), Sharpe −0.31, 128 trades, 549 fills, $7,451 in costs.
- **Pages, as decided in `APP_MAP.md`:**
  - **Home:** the heading, eight tiles and the equity chart; nothing below it.
  - **Portfolio:** the account view, plus the reworked currency section with USD and every
    currency (section 10 spec).
  - **Trades:** the trade tiles, the trade list and the order blotter as sortable, filterable,
    paged tables.
  - **Optimizer:** the definitions; a note when nothing was decided; tiles for trades opened and
    closed by rebalancing, signals never held (by cause and eligibility), and fills at a check by
    cause; then the rebalance log and the efficient frontier.
  - **Rebalancing:** the nine-interval comparison, with an average-leverage column and no "Reading
    it" caption.
  - **Strategy trades:** strategy, period and pair pickers, with the per-pair equity curves and
    table and the trade-by-trade view.
  - **Tuning:** per strategy, the frozen-set picker (a change re-runs the portfolio), walk-forward's
    next pick, walk-forward's stitched out-of-sample score, K-fold's choice, both charts, and the
    tables.
  - **Estimation:** the chart plots the number that decides (after costs and cash), with ±2
    standard-error bars and the qualifying points filled.
  - **Data:** the price chart, the cost per fill, and the file checks; no source line and no
    missing-pair list.
  - **Studies:** a list of the markdown files in `fxapp/studies/` and a reader.
  - **Settings:** every control, applied by "Run with these settings".
  - **About:** the section 4 spec, written from the current settings, with the Assumptions rules
    folded in.
- **Studies.**
  - `seasonality.md`: written short, as decided.
  - `what-moves-fx.md`: converted from `What_Moves_FX.html` with its full text and sources. The
    report draws two tables and four charts with JavaScript; their data (the `D` object in its
    script) became markdown tables. The conversion was a one-off with `markdownify`, so that
    package isn't a requirement.
- **How it runs.**
  - The candle files load once at start-up.
  - The default run starts in the background straight away; pages show a progress card and poll
    once a second until it finishes.
  - Runs are cached by their settings, so switching pages never recomputes.
  - Data folder: a `currencydata_raw` folder next to the exe wins, else the copy bundled inside it.
- **Files.**
  - `fxapp/`:
    - `__init__.py`;
    - `paths.py` (resources, data folder, frozen or not);
    - `settings.py` (defaults, normalizing, the pipeline settings);
    - `compute.py` (background runs, caches, and the figures several pages share: summary,
      exposure with USD, the sweep rows, the optimizer statistics, the strategy backtests);
    - `theme.py` (the validated palette, formats, chart styling);
    - `components.py` (header, page frame, tiles, cards, tables, progress and error views);
    - `app.py` (layout, routing, polling);
    - `pages/` (one module per page);
    - `assets/style.css`;
    - `studies/`.
  - `run_fxapp.py`: the launcher.
  - `FXPortfolio.spec`: the PyInstaller build.
    - It bundles the assets, the studies, the candle files, and Dash's and Plotly's package data.
    - It names the three strategies as hidden imports.
    - It leaves out numba, Nelstein1, the Nelstein1 study, seasonality, statsmodels and
      Streamlit, which the app doesn't use.
  - `requirements.txt` gains dash and pywebview; the new `requirements-build.txt` adds PyInstaller.
  - `.gitignore` gains `/build/` and `/dist/`.
  - README: how to run, build and check the app, plus three module-table rows.
- **Not changed.** The `fxsim` engine is untouched, and the Streamlit page (`app.py`) still runs
  as before.
- **Checked.**
  - From source:
    - The app built in 2.8 s and the default run finished in 16.9 s, matching the numbers above.
    - All 12 pages, and the strategy view for every strategy × period on two pairs, rendered and
      serialized without errors.
  - Over HTTP, from source (`run_fxapp.py --no-window`) and then the built exe on its own port:
    - The page shell, the layout and the stylesheet were served.
    - The routing callback rendered all 12 pages, with identical payload sizes from both.
    - All 10 scripts the window loads were served from inside the build.
    - Home showed $99,840, −0.16%, −0.31, 128, 549 and $7,451.
    - Each test server was then stopped by its own PID.
  - The native window itself wasn't opened during these checks.
  - Build: 2 min 21 s, 329 MB for the folder (pyarrow 84 MB, scipy 47 MB, Dash 36 MB). PyInstaller
    warned only about hidden imports it couldn't find in pycparser and scipy (`_cdflib`).

## 30 Nov 2026

### 10. Desktop app: page tabs centered, and a light/dark switch

- **Why.** Austin, on the built app: "center text in tabs, add dark light mode switch". In the same
  message he had entry 9 committed locally (`8658d99`) and the superseded design-canvas mockup on
  claude.ai deleted. Both are done.
- **Tabs.**
  - The header's page links were spread evenly across the bar, with each label pinned to the left
    of its tab. The cause: they used the class `tab`, and Dash 4's own Tabs stylesheet styles
    every `.tab` (`flex: 1 1 0`, among other rules).
  - They are now `nav-tab`, styled only by the app. The tabs still share the row evenly, and each
    label sits in the middle of its tab.
  - A tab never gets narrower than its label, so a narrow window wraps whole tabs instead of
    squeezing a label.
  - The row now lines up with the page edges instead of reaching 10 px past them.
- **The switch.** A Light | Dark switch sits in the header, next to Settings and About, with the
  current theme raised.
  - **Remembered.** The choice is saved to `%APPDATA%\FXPortfolio\prefs.json` (new
    `fxapp/prefs.py`). It holds across launches and rebuilds and never lands in the project folder.
    Until a choice is made, the app starts light.
  - **No flash.** The saved theme is written onto the page's `<html>` tag when the page is served
    (`FXDash.interpolate_index`). The window's background while it loads matches it
    (`run_fxapp.py`, `background_color`).
  - **Instant, and nothing resets.** Switching sets `data-theme` on the page. Everything except the
    charts follows CSS variables. The charts on screen are recolored in place by one callback, not
    redrawn, so the page keeps its picks, table filters, scroll position and chart zoom. Each
    chart has a fixed `uirevision` for this.
- **Dark colors.**
  - The page and ink colors are the reference palette's dark column:
    - page `#0d0d0d` and cards `#1a1a19`;
    - ink `#f0efec` and `#c3c2b7`, muted `#898781`;
    - grid `#2c2c2a` and axis `#383835`;
    - accent `#3987e5`, links `#86b6ef`.
  - **Chart series.** Each light slot maps to its dark step: `#2a78d6` → `#3987e5`, `#eb6834` →
    `#d95926`, `#1baf7a` → `#199e70`, `#eda100` → `#c98500`, `#e87ba4` → `#d55181`, and `#008300`
    → `#0ca30c`. On the dark card surface, these six slots (the most the app shows at once) pass
    every check of the palette validator:
    - lightness band and chroma;
    - colour-blind separation, worst adjacent pair ΔE 8.4;
    - normal-vision separation, worst ΔE 19.3;
    - contrast of at least 3:1.
  - **The check-interval ramp turns around** on the dark surface. 1 hour is the darkest blue and
    48 hours the lightest, so in both themes the frequent checks recede and the rare ones stand
    out. The Rebalancing caption reads "Lighter blue = more frequent checks" in light and "Darker
    blue = …" in dark.
  - **How charts are recolored.** Pages build every chart in the light colors, as before.
    `theme.recolor()` swaps each color attribute through one light → dark table, and back. A
    figure records its theme in `layout.meta`, so recoloring it a second time changes nothing.
- **Dash's controls.**
  - Dropdowns, number boxes and checklists take the app's colors in both themes, through Dash 4's
    CSS variables. In light mode this replaces Dash's default purple on focus and selection with
    the app's blue.
  - The trade tables (DataTable) take CSS variables too. Their page number, which Dash paints
    black, is set to the ink color.
- **A Dash behavior worth knowing.**
  - When the router inserts a component that is an input to a callback whose output lives
    elsewhere, Dash calls that callback even with `prevent_initial_call=True`. Dash's docs say so,
    and the rule is in its renderer.
  - The header is redrawn on every page change, so the switch's callback acts only on a real click
    (`n_clicks` set). The first version didn't, and in the browser test every page change reset
    the theme to light.
  - The app's other callbacks of this kind already ignore such calls: Settings' Run and Tuning's
    frozen-set picker.
- **Found while checking, not changed** (now in `OPEN_ITEMS.md`):
  - **P9:** the nine-step blue ramp's neighbouring steps are too close in lightness, in both
    themes.
  - **P10:** a Settings number box drops any value off its step grid, so Run silently keeps the
    old value.
- **Files.**
  - New: `fxapp/prefs.py`.
  - `fxapp/theme.py`: the dark steps, the light ↔ dark tables, the theme for the current callback
    (`use`, `mode`), `recolor`, `css_color`, `PAGE`, and modebar colors in `style()`.
  - `fxapp/components.py`: the header (`nav-tab` classes and the switch); `graph()` (pattern id,
    `uirevision`, current theme); the trade tables' colors as CSS variables.
  - `fxapp/app.py`: the theme store, the stamped `<html>`, the switch callback, the in-place
    recolor, and the CSS switch (a clientside callback).
  - `fxapp/pages/strategy.py`: its callback builds charts in the current theme; the spinner and
    swatches follow the theme.
  - `fxapp/pages/portfolio.py`: swatches follow the theme.
  - `fxapp/pages/rebalancing.py`: the caption's color word for each theme.
  - `fxapp/assets/style.css`: tokens for both themes, with every fixed color replaced by a token.
  - `run_fxapp.py`: the window's color while it loads.
  - README, `APP_MAP.md`, `OPEN_ITEMS.md`.
- **Not changed.**
  - The engine and every number.
  - Light mode looks as before, apart from the centered tabs, the switch, blue instead of purple
    focus in Dash's controls, and a faint hover shade on the Settings and About buttons, the
    Reset button and the study cards.
- **Checked.**
  - **In-process.** All 12 pages in both themes, 60 charts:
    - every dark chart is marked dark;
    - a dark → light round trip gives back the original colors exactly;
    - no light palette color is left in a dark chart;
    - no chart color falls outside the tables.
  - **Over HTTP, 30 checks.** The test server's `APPDATA` pointed at a scratch folder, so the tests
    never wrote Austin's real preferences. The checks covered:
    - the stamped theme, with and without a saved choice;
    - every page rendered dark through the router;
    - the switch saving and restoring, and sending nothing when the theme doesn't change;
    - the recolor callback turning a chart light again while keeping its `uirevision`.
  - **In a real browser.** Headless Edge, driven over its DevTools protocol, with real clicks:
    - Every tab label is within 0.01 px of its tab's center, and the ten tabs are all 125 px wide.
    - Clicking Dark turns the page dark, recolors the chart in place, marks Dark pressed and saves
      the choice.
    - All 12 pages, reached through the tabs, stay dark, with dark charts and the matching caption.
    - Switching to Light on Strategy trades recolors its four charts without redrawing the page,
      and a zoomed range survives.
    - A reload starts dark from the first paint.
    - No JavaScript errors.
    - Screenshots were looked over: every page in dark, and Home, Settings, Trades and Strategy
      trades in light.
  - **The rebuilt exe.**
    - The build took 2 min 26 s and is 329 MB, with the same three hidden-import warnings as
      before.
    - Run with `--no-window` and scratch preferences, it passed the same 30 HTTP checks and 35
      browser checks.
    - PyWebView accepts both loading colors, checked without opening a window. The window itself
      wasn't opened.
    - Austin's real `%APPDATA%` has no `FXPortfolio` folder, so the tests never touched his
      profile.

### 11. Settings take any typed value, Run and Tuning picks apply, dark by default, and a logo

- **Why.** Austin: "fix p10, allow any typed value, default it to dark mode, change/make logos".
  Testing the P10 fix in the browser turned up a bigger, older bug, fixed here as well.
- **P10: any typed value.**
  - The bug: each Settings number box accepted only values on its step grid. Off the grid, the
    browser marked the box invalid, Dash 4 sent it as empty, and Run quietly kept the old value.
  - Every number box now takes any typed value (`step="any"`): the fifteen setting boxes and the
    six interest rates. The default USD rate, 4.33, no longer shows red.
  - The − and + beside each box still move it by that field's own step (10,000 for starting
    capital, 0.005 for transaction cost, and so on), and so do the up and down arrow keys in the
    box. They come from the new `fxapp/assets/number-box.js`, which reads the step from the box
    and commits the new value the way Enter does. Dash's built-in buttons are hidden: on
    `step="any"` they would move every box by 1.
  - Stepping down stops at 0. A negative typed by hand is left alone.
  - Each step keeps as many decimals as the typed value has, so 0.0123 + 0.005 gives 0.0173.
  - The mouse wheel over a focused box no longer changes it: the box lets go and the page scrolls,
    since one notch would now move a box by 1.
  - Whole-number settings round instead of truncating (`fxapp/settings.py`): 12.6 months means 13.
- **Run and Tuning picks never applied in the window (fixed).**
  - Since the app was built (entry 9), "Run with these settings" and a pick on the Tuning page
    both sent the app to a page by setting its URL. Dash's URL component (`dcc.Location`) reloads
    the page when a callback changes the URL. The reload rebuilt the layout, which put the active
    settings back to the defaults.
  - So in the window, the run that started on the server for the new settings was never shown.
    Home and Tuning showed the default run again.
  - The URL component now uses `refresh="callback-nav"`, which changes page without reloading.
  - The HTTP checks in entries 9 and 10 called the callbacks directly, so they couldn't see the
    reload. Only the browser test did.
- **Dark by default.** Until a theme is picked with the switch, the app starts dark
  (`fxapp/prefs.py`). A saved choice still wins.
- **The logo.**
  - The mark is two price lines crossing on a rounded blue tile, with an orange dot where they
    cross. They are a crossover strategy's fast and slow lines, and together they make the X of
    FX. Blue and orange are the app's first two palette colors.
  - The new `make_logo.py` draws it from one set of numbers and writes two files into
    `fxapp/assets`:
    - `logo.svg`, for the header;
    - `favicon.ico`, at 16, 24, 32, 48, 64, 128 and 256 px.
  - Where it appears:
    - **Header:** at 36 px, left of the app's name.
    - **Browser tab:** as the favicon, which Dash picks up from `assets/` in place of its own.
    - **The exe's icon:** set in `FXPortfolio.spec`, so Explorer shows it, and the window and
      taskbar take it from the exe.
    - **Window from source:** `run_fxapp.py` passes it to PyWebView so the title bar and taskbar
      show it when running from source too.
  - Pillow, which draws it, joins `requirements-build.txt`.
- **Files.**
  - New: `fxapp/assets/number-box.js`, `make_logo.py`, `fxapp/assets/logo.svg` and
    `fxapp/assets/favicon.ico`.
  - `fxapp/pages/settings_page.py`: the number boxes.
  - `fxapp/settings.py`: rounding for whole-number settings.
  - `fxapp/app.py`: `refresh="callback-nav"`.
  - `fxapp/prefs.py`: dark default.
  - `fxapp/components.py`: the logo in the header.
  - `fxapp/assets/style.css`: the number boxes and the header logo.
  - `FXPortfolio.spec`: the exe's icon.
  - `run_fxapp.py`: the window's icon.
  - `requirements-build.txt`, README, `APP_MAP.md` and `OPEN_ITEMS.md` (P10 resolved).
- **Not changed.** The engine, and the default run's numbers.
- **Checked.**
  - **In-process:** all 12 pages in both themes, 60 charts, as in entry 10.
  - **Over HTTP:**
    - a fresh profile's page is stamped dark, and its theme store starts dark;
    - the favicon link points at the logo, and `favicon.ico` (37 KB, seven sizes) and `logo.svg`
      are served;
    - the header carries the logo;
    - entry 10's switch and recolor checks still pass.
  - **In a real browser** (headless Edge, real clicks), with a fresh profile:
    - The app starts dark with dark charts.
    - The header logo loads at 36 px, and the tab icon is the logo.
    - Entry 10's theme checks all pass again.
  - **Settings in the browser:**
    - USD 4.33 is valid, and Dash's own buttons are hidden.
    - + takes transaction cost from 0.01 to 0.015, and four − presses stop at 0.
    - Typed 0.0123, then +, gives 0.0173, and the down arrow brings it back to 0.0123.
    - + takes starting capital from 100,000 to 110,000, and a typed 25,000 is valid.
    - A real wheel event over a focused box leaves its value alone.
    - Run sent 25,000, 0.0123 and 4.38. The page didn't reload, Home said "starting with 25,000
      USD", Strategy trades said "0.0123% transaction cost", and Settings then showed 25,000 and
      4.38.
  - **Tuning in the browser:** picking SMA "fast=10, slow=80" (was "fast=40, slow=200") re-ran the
    portfolio with it, without a reload. The pick was still there after leaving the page and
    coming back.
  - No JavaScript errors.
  - **The rebuilt exe.**
    - The build took 1 min 49 s and is 330 MB. PyInstaller copied the icon in, and the icon
      Windows reads back from the exe is the logo.
    - Run with `--no-window`, a scratch profile and an empty run cache, it passed the HTTP checks
      and all 58 browser checks.
    - The window itself wasn't opened.

### 12. Rebalancing's equity chart: your setting against the other intervals (P9)

- **Why.** Austin: "fix p9".
  - The chart gave each of the nine check intervals its own step of one blue ramp.
  - Neighbouring steps were 0.047 apart in lightness, under the 0.06 the palette check needs
    between ordered colors, so the lines for neighbouring intervals couldn't be told apart.
  - No nine steps of one blue fit that gap, so the chart now uses fewer colors.
- **Now.**
  - Your setting is the one orange line, 2.5 px and drawn on top.
  - The other eight intervals are 1.2 px lines in the palette's blue at half opacity. That is the
    same "other interval" blue as the four bar charts above the chart.
  - The legend has one entry, "Other intervals", for all eight. Clicking it hides or shows them
    together.
  - Hovering still lists every interval by name, with its equity.
  - The caption reads "Orange = your setting · blue = the other intervals; hover to see each".
    Entry 10's per-theme caption words are gone, since nothing on the chart changes meaning
    between themes now.
  - The chart uses two colors, blue and orange: the palette's first two slots, which pass its
    checks in both themes.
  - The tiles and bar charts above still show which interval did best or worst, and the table
    below gives every interval's numbers.
- **Removed as unused.**
  - The nine-step ramps, light and dark, in `fxapp/theme.py`, and their entries in the light →
    dark table.
  - The `.when-light` and `.when-dark` rule in `style.css`.
  - The Streamlit page, which is to be removed, keeps its own ramp.
- **Files.**
  - `fxapp/pages/rebalancing.py`.
  - `fxapp/theme.py`: the ramps removed; `lines()` takes per-series opacity, a legend group, and
    legend on or off.
  - `fxapp/assets/style.css`.
  - `OPEN_ITEMS.md` (P9 resolved) and `APP_MAP.md`.
- **Not changed.** Every number, and every other chart.
- **Checked.**
  - **In-process:** all 12 pages in both themes, 60 charts. Each dark → light round trip was exact,
    no light color was left in a dark chart, and no chart color fell outside the tables.
  - **In the browser (source),** in both themes:
    - the caption is right;
    - the legend has exactly two entries;
    - the eight other intervals are faint blue and out of the legend;
    - your setting is orange and drawn last.
  - **Legend toggle:** clicking "Other intervals" hid all eight, and a second click showed them.
  - **The rest of the suite:** 65 checks in all, every one passed.
  - **Screenshots:** the chart in both themes was looked over.
  - **The rebuilt exe:** 1 min 51 s, 330 MB, the same three hidden-import warnings. Run with
    `--no-window` and a scratch profile, it passed all 34 HTTP checks and all 65 browser checks.
    The window itself wasn't opened.

### 13. The build leaves only the exe that runs

- **Why.** Austin: "doesn't open, pthon314.dll not found".
- **Cause.**
  - PyInstaller writes the exe to `build/FXPortfolio/` first, then copies it into
    `dist/FXPortfolio/` beside its `_internal` folder.
  - The copy left in `build/` has no `_internal` beside it, so opening it fails with
    "python314.dll not found".
  - Both copies are named `FXPortfolio.exe`, and `build` sorts above `dist`.
  - The exe in `dist/` was fine (see Checked).
- **Fix.**
  - `FXPortfolio.spec` now deletes the `build/` copy once the `dist/` folder is complete. The only
    `FXPortfolio.exe` in the project is then the one that runs.
  - The stray copy from the earlier builds was deleted.
  - Each build writes the working copy again and then deletes it, so builds are otherwise
    unchanged.
- **Also.** An exe moved or copied out of `dist\FXPortfolio\` fails the same way. The README now
  says to make a shortcut for a desktop icon instead.
- **Files.** `FXPortfolio.spec`, README.
- **Checked.**
  - Rebuilt in 68 s. `dist\FXPortfolio\FXPortfolio.exe` is the only `FXPortfolio.exe` in the
    project.
  - Launched with no arguments, as a double-click does, and with Austin's own preferences (read
    only), the native "FX Strategy Portfolio" window opened in 8 s, and in 3 s on a second launch.
    This was the first time the window itself was opened in a check.
  - Captured with `PrintWindow`, the window showed the logo in its title bar and drew Home
    ($99,840, −0.16%) in light, the theme Austin had saved.
  - Both instances were closed by their own PIDs.

### 14. The project folder organized (no code change)

- **Why.** Austin: "organize the project folder". The top level held the code, three working
  documents, the research files, the course documents and a tool side by side.
- **Now.** The top level keeps what you run or build with:
  - the README and the two requirements files;
  - `run_fxapp.py` and `FXPortfolio.spec`;
  - the Streamlit `app.py`, until it is removed when finalizing;
  - `fxapp/` and `fxsim/`;
  - `currencydata_raw/`, `build/` and `dist/`.
- **The rest moved into three folders,** with `git mv` so each file keeps its history:
  - **`docs/`:** `CHANGES.md`, `OPEN_ITEMS.md`, `APP_MAP.md` and `Team_Handover.pdf`. The October
    plan moved there too; `.gitignore` names it without a folder, so it is still kept local.
  - **`research/`:** `What_Moves_FX.html`, `What_Moves_FX.pdf` (Neel's printable copy) and
    `news_research_sources.txt`.
  - **`tools/`:** `make_logo.py`. Its path to `fxapp/assets` now goes up one folder, and it runs
    as `python tools/make_logo.py`.
- **References updated.**
  - **README:** the logo command; a folder map and a table of the working documents at the top of
    "Layout"; and the new paths in the code table.
  - **Comments naming `tools/make_logo.py`:** `requirements-build.txt`, `FXPortfolio.spec` and
    `fxapp/components.py`.
  - **Study source line:** the What Moves FX study's "Converted from" line
    (`fxapp/studies/what-moves-fx.md`).
  - **Locations in the docs:** APP_MAP's note on What_Moves_FX, and Q5's note on where the plan
    is.
  - The three working documents only name each other, so they read the same inside `docs/`.
  - Earlier entries here say where things were at the time, and are left as written.
- **Cleaned up.** The top-level `__pycache__/`, which was Python's cache from running scripts
  there.
- **Not changed.** The code's behavior, the app, and the build.
- **Checked.**
  - `python tools/make_logo.py` from the project folder rewrote both logo files byte for byte;
    git shows no change.
  - The exe was rebuilt in 71 s, and `dist\FXPortfolio\FXPortfolio.exe` is still the only
    `FXPortfolio.exe`. Its bundled study carries the new "Converted from" line.
  - Run with `--no-window` and a scratch profile, it passed all 34 HTTP checks, and its Studies
    page lists both studies.

### 15. Rebalancing tiles: lowest costs and smallest max drawdown instead of worst return

- **Why.** Austin: "for the rebalancing page, get rid of worst total return, put in Lowest costs
  paid and Smallest max DD".
- **Now.** Five tiles. Each names the interval, with its number below:
  - Best total return;
  - Best Sharpe;
  - **Lowest costs paid** (the interval with the smallest slippage plus transaction costs);
  - **Smallest max drawdown**;
  - Your setting.
- Ties go to the more frequent interval, since the tiles take the first match in interval order.
- **Default run:**

  | Tile | Interval | Number |
  |---|---|---|
  | Best total return | 8 hours | +1.02% |
  | Best Sharpe | 8 hours | −0.25 |
  | Lowest costs paid | 30 hours | $6,202 |
  | Smallest max drawdown | 2 hours | 15.31% |
  | Your setting | 4 hours | −0.16% |

  The 12-hour interval (−6.90%) was the worst-return tile, and it's gone.
- **Files.** `fxapp/pages/rebalancing.py`, and `docs/APP_MAP.md` (the decision under section 3 and
  the Rebalancing row of the "Final app" pages table).
- **Not changed.** Every number; only which ones get a tile.
- **Checked.**
  - The page was rendered in-process.
  - Its tiles matched the per-interval numbers: costs from $11,063 at 1 hour down to $6,202 at
    30 hours, and max drawdown from 15.31% at 2 hours to 20.21% at 24 hours.
  - **The rebuilt exe:** built in 1 min 58 s.
    - Run with `--no-window`, it passed all 34 HTTP checks.
    - In headless Edge, its Rebalancing page showed the five tiles above, all on one row at the
      window's default width. The screenshot was looked over.

### 16. ƒx formula buttons on every metric

- **Why.** Austin: "for the metrics like sharpe, sortino, calmar, profit factor, include a
  "formula" button that creates a small overlay of the formula used in nice human readable
  formatting, verify all formulas and the overlays, check everywhere they appear".
- **What it is.**
  - A small **ƒx** button beside a metric's name opens an overlay with three parts:
    - the formula, drawn as math;
    - its terms in words, with this run's numbers (cash rate, notional, leverage cap, and so on);
    - a line on what it is measured on.
  - The math is MathJax, through `dcc.Markdown(mathjax=True)`. MathJax ships inside Dash, so it
    works offline and in the exe, and it takes the theme's ink.
  - **One overlay is open at a time.**
    - It opens under its button, above it when there's no room below, or held inside the window.
      If it is taller than the window, it scrolls inside itself.
    - It follows the page as it scrolls.
    - It closes on a second click, a click outside, Escape (which returns focus to the button) or
      a resize.
    - It is placed against the window, so a table that scrolls sideways can't clip it.
  - The code: the new `fxapp/formulas.py` (every formula), `components.formula`, `metric` and
    `formula_content`, and the new `fxapp/assets/formula.js`.
- **Where: 97 buttons.**
  - **Home (4):** total return, max drawdown, Sharpe, win rate.
  - **Portfolio (10):** the seven return and risk tiles, the objective in the intro, the Drawdown
    chart, and average leverage.
  - **Trades (6):** win rate, profit factor, average win, average loss, net P&L per trade,
    average hours held.
  - **Strategy trades (19):**
    - in the per-pair table: win rate, profit factor, return, max drawdown, Sharpe;
    - the 13 one-pair tiles that are metrics;
    - the Drawdown chart.
  - **Rebalancing (10):**
    - three chart titles;
    - the best total return, best Sharpe and smallest max drawdown tiles;
    - the table's total return, Sharpe, max drawdown and average leverage.
  - **Estimation (8):** the chart, plus the before costs, after costs, after costs and cash, Std,
    standard error, win rate and hours held columns.
  - **Optimizer (3):** the "qualifies" note, the rebalance log's expected return and risk, and the
    efficient frontier.
  - **Tuning (10 per strategy, so 30):**
    - the next-pick, out-of-sample and K-fold tiles;
    - the walk-forward and K-fold charts;
    - mean test fold, worst fold, full period, in-sample and out-of-sample.
  - **Settings (2):** the tuning objective and the portfolio objective. These overlays follow the
    dropdowns.
  - **About (5):** the tuning score, the two estimates, the objective, and drawdown.
- **The formulas, from the code.** Each metric is shown in the version its page uses.
  - **The three bases:**
    - **portfolio:** hourly returns compound, $E_t = \prod(1 + r_s)$;
    - **strategy:** a fixed 100,000 USD notional, so returns add, $E_t = 1 + \sum r_s$;
    - **tuning:** returns pooled across the pairs at equal notional, at a fixed notional.
  - **Measures:**
    - a year is $H$ = 6,240 trading hours;
    - Sharpe and Sortino take the annualized return less the cash rate;
    - Calmar takes no cash;
    - the standard deviation is the sample one ($n - 1$), times $\sqrt{H}$;
    - downside deviation averages over every hour, with gains counted as zero;
    - max drawdown counts the start as the first peak.
  - **Trade statistics:**
    - a trade at exactly zero P&L is not a win;
    - it counts among the losses for average loss and profit factor.
  - **Estimation:**
    - the cash hurdle is $c \cdot (1/L) \cdot \bar h / 8{,}766$, in clock hours;
    - the standard deviation is measured before costs;
    - SE $= s/\sqrt N$.
  - **Optimizer:** the best Sharpe mix is $w_i \propto \mu_i/\sigma_i^2$, scaled to the caps. The
    other two objectives and the frontier are written out as their optimization problems.
  - **Tuning:** each score is defined, and the measure's own formula follows.
- **Verified.**
  - **The formulas.** A separate script recomputed every number from raw returns and trades,
    using only what the overlays state and not `fxsim.measures`. 970 comparisons, all equal:
    - the portfolio's measures, trade statistics, drawdown series and average leverage;
    - all 9 rebalancing intervals;
    - all 45 strategy runs (3 strategies × 3 periods × 5 pairs), including the drawdown chart;
    - the 13 estimation rows with two or more trades;
    - all 29 tuning parameter sets: full period, mean test fold and worst fold;
    - all 18 walk-forward windows, in-sample and out-of-sample;
    - the 3 stitched out-of-sample scores;
    - the optimizer's chosen point, rebuilt from $\mu/\sigma^2$ and the caps.
  - **Found while checking, and written into the overlays:**
    - **Target versus traded weights.** The rebalance log's expected return and risk, and the
      frontier's chosen point, are the optimizer's weights. The traded weights can differ where
      resizing a held position by less than the smallest-resize setting was skipped. At the
      last rebalance, one weight was left as it was: the traded weights sum to 2.0004 against
      the target's 2.0000.
    - **Window start.** The walk-forward windows run from the tuning period's first bar, 04:00
      UTC, not midnight.
    - **Before- and after-cost spread.** The Estimation chart's ±2 standard-error bars use the
      standard deviation before costs, around the mean after costs. After costs it differs by at
      most 0.2% here (median 0.06%), so the bars are effectively the same.
  - **About fix:** the Estimation rule now says the risk is measured before costs, as the code
    does.
  - **The overlays, in a real browser** (headless Edge, real clicks):
    - **Every page, loaded fresh:** each of the 97 overlays opened beside its button, or held
      inside the window, and was not hidden behind anything. Every math piece was drawn exactly
      once (checked against the formula's count), its title matched its button, and Escape
      closed it and returned focus.
    - **Coverage:** every tile, table column and chart title that names a metric has a button.
      Data tables of per-trade values are left out.
    - **One at a time:** a click outside closes an overlay, and a second click on its button
      does too.
    - **Settings:** after switching to Sortino and to "most reward", each overlay held only the
      new formula.
    - **Light theme:** the math takes the light ink.
    - **Moving between pages with the tabs:** all 95 overlays passed again. Settings is the only
      page left out, already covered above.
    - **No JavaScript errors.**
  - **The rebuilt exe** (1 min 7 s): all 34 HTTP checks, and all 97 overlays with the
    interaction, Settings and light-theme checks. The 60 charts render in both themes from
    source.
- **Fixed on the way.**
  - **Display equations.** They need `$$` on their own lines to draw full size.
  - **Overlay placement.** Overlays taller than the room below now move up to stay inside the
    window.
  - **Swapped formulas.** On Settings, a swapped formula mixed with the old one until each
    formula's markup was given a key that changes with its text. The same key protects the
    overlays when moving between pages.
  - **Table headers.** In tables whose headers carry buttons, a long header may wrap, so the first
    column stays on one line.
- **Noticed, not changed.** The header is meant to stay at the top while scrolling
  (`position: sticky`), but it scrolls away, because its wrapper `div` is exactly its own height.
  This has been so since the app was built. Making it stay would change how the app scrolls, so
  that is left to Austin.
- **Files.**
  - New: `fxapp/formulas.py` and `fxapp/assets/formula.js`.
  - `fxapp/components.py`, `fxapp/assets/style.css`.
  - The pages: `home`, `portfolio`, `trades`, `strategy`, `rebalancing`, `estimation`,
    `optimizer`, `tuning`, `settings_page` and `about`.
  - README and `APP_MAP.md`.
- **Not changed.** Every number.

### 17. "Orders sent to market" instead of "order blotter"; every dollar figure shows cents

- **Why.** Austin: "rename the blotter to something more understandable, have all displayed dollar
  figures on pages, in tables, in charts, etc show the full dollar expansion, aka "$50.00" instead
  of "$50"".
- **The rename.** The Trades page's second table is now **Orders sent to market**. "Blotter" is
  trading-desk jargon; the new name says what each row is, one order sent to market (a fill). The
  page's intro already defines a fill, so the count beside the title still reads "549 fills: …".
  - Also renamed: the link line on Portfolio ("Trade list and orders sent to market: Trades"), and
    the expander in the Streamlit page (`app.py`) for as long as it stays.
- **Cents everywhere.** Every dollar amount the app shows now has two decimals, e.g. $99,839.92
  instead of $99,840.
  - **Tiles and text:** `theme.money()` defaults to two decimals. That covers every tile (final
    equity, P&L, carry, interest, costs, average win and loss, net P&L per trade), the simple
    tables (Strategy's per-pair table, Rebalancing's interval table, Optimizer's fill causes), and
    the "Start $100,000.00" line labels.
  - **Amounts written as "100,000 USD"** are now written as dollars: Home's subtitle ("starting
    with $100,000.00"), the Strategy intro ("a fixed $100,000.00 notional"), About ("It starts
    with $100,000.00"), and Portfolio's USD/JPY example ("a $100,000.00 long … books $990.10, not
    $1,000.00").
  - **Data tables** (Trades: the trade list and orders sent to market; Strategy: the trade list):
    the dollar columns use a new `money` column kind in `components.data_table`. Values are kept
    as numbers, rounded to the cent, and shown as $1,234.56 (negatives as −$1,234.56), so sorting
    and filtering still work on the number. The "($)" in their headers went, since the cells now
    carry the sign. Before, some of these columns were rounded to whole dollars and some to 10
    cents.
  - **Charts:** every chart with a dollar axis (Home's and Portfolio's equity, Portfolio's P&L by
    pair, Rebalancing's equity and costs, Strategy's equity curves) shows cents on the axis ticks
    and in the hover. They use d3's currency format (`$,.2f`), which puts the minus before the
    dollar sign (−$500.00, not $−500.00).
  - **Formula overlays:** the strategy and estimation overlays that name the fixed notional now say
    "$100,000.00 notional" (was "100,000 USD notional"). In those bodies a "$" starts math, so the
    sign is escaped (`\$`), and the count of math pieces the checks use leaves escaped signs out.
  - **Not changed:** Settings' "Starting capital (USD)" box, which shows what is typed; and the
    header's "results in USD".
- **Files.** `fxapp/theme.py` (`money`, the axis format in `style`, `_hover_fmt` for `lines` and
  `bars`), `fxapp/components.py` (`data_table`'s `money` kind; the math-piece count),
  `fxapp/formulas.py` (the notional), the pages `trades`, `portfolio`, `strategy`, `home`, `about`
  and `rebalancing`, `app.py`, and `docs/APP_MAP.md`.
- **Not changed.** Every number; only how it is shown.
- **Checked.**
  - **Every page in headless Edge** (source server, then the rebuilt exe): the visible text, the
    table cells, and the chart tick and annotation labels were searched for a dollar amount
    without cents, and for an amount written as "N USD". There were none on any of the 12 pages.
    Every chart with a dollar axis formats its ticks as `$,.2f`, and every dollar hover as
    `$,.2f` (23 hovers).
  - **Trades:** the table is titled "Orders sent to market", and "blotter" appears nowhere on the
    page. Cells read like $200,073.15 and −$107.08. Sorting Net P&L orders the rows by the number
    (−$3,275.86, −$1,528.88, −$1,525.91, …), not as text.
  - **Formula overlays:** the 9 on Strategy and 2 on Estimation that name the notional read
    "$100,000.00 notional". All 97 overlays still pass the fresh-load checks, the math-piece
    count included.
  - **Screenshots** of Portfolio, Trades, Rebalancing and Strategy were looked over. The wider
    tick labels ($115,000.00) fit beside the plots.
  - **The rebuilt exe** (1 min 10 s), run with `--no-window`: all 34 HTTP checks, and the same
    browser pass on every page as above (58 checks, none failed).

### 18. EUR/JPY dropped

- **Why.** Austin, on open item Q2: "we don't care about that pair anymore". There was never a
  data file for it; the code, the README and the Streamlit page all said it was waiting for one.
- **Changes.**
  - `fxsim/config.py`: `EURJPY` out of `PAIRS`, with the comment saying it would join once its
    file was added. (Entry 21 then removed `PAIRS` altogether.)
  - `fxapp/theme.py`: `EURJPY` out of `PAIR_ORDER`. It was last, so no pair's colour changed.
  - `README.md`: the Data section no longer lists it.
  - `app.py`, the Streamlit page: its "Not built: EUR/JPY" Assumptions row. With the pair gone
    from `PAIRS`, the page's "Not loaded yet: EURJPY…" notice no longer showed either. (The page
    itself went in entry 20.)
- **A consequence worth knowing.** Every remaining pair has USD on one side, so each other
  currency now appears in exactly one pair. That is why the currency cap can only ever act as a
  per-pair limit (open item P4).
- **Effect.** None on results: no run ever had EUR/JPY data. `load_available` found the five
  pairs and nothing missing, and the default run was unchanged ($99,839.92).
- **Not changed.** `docs/APP_MAP.md`'s review of the Streamlit page, which records how the page
  was, EUR/JPY notices included.

### 19. The handover's Rebalancing row explained (was P8)

- **Why.** Austin: "fix P8 however you deem needed". P8 (found in entry 4): the handover's
  "Rebalance interval" row doesn't match Neel's code at `bca0cdc`, though its headline does.
- **Found.** The row is for a different set of strategies. Neel's code run with SMA, Carry and
  Nelstein1, that is, without MACD, reproduces every figure in it. His final commit (`bca0cdc`)
  run without MACD and his previous one (`7250846`, from before MACD was added, on its own
  defaults) give the same table:

  | Every | Final equity | Total return | Costs |
  |---|---|---|---|
  | 1 hour | $86,478 | −13.52% | $16,072 |
  | 2 hours | $87,860 | −12.14% | $13,457 |
  | 4 hours | $88,479 | −11.52% | $11,405 |
  | 6 hours | $86,568 | −13.43% | $9,976 |
  | 8 hours | $91,505 | −8.50% | $9,872 |
  | 12 hours | $79,397 | −20.60% | $8,556 |
  | 24 hours | $84,232 | −15.77% | $7,365 |
  | 30 hours | $82,826 | −17.17% | $6,258 |
  | 48 hours | $92,589 | −7.41% | $5,900 |

  This is the handover's row: costs "$16.1k at 1 h to $5.9k at 48 h", "best 48 h −7.4%, worst
  12 h −20.6%", and returns that don't trend with the interval (rank correlation −0.07). Its
  4-hour line is the handover's "Without MACD: $88,479 (−11.5%)". So the row was measured before
  MACD joined the default on 25 Nov and wasn't re-run with it; everything else in the handover's
  results is for all four strategies. Nothing in the code is wrong.
- **With MACD the row reads differently** (entry 4's table): costs $17,581 at 1 hour to $9,299
  at 48 hours, best 48 hours at −13.04%, worst 2 hours at −25.61%, and returns rising with the
  interval (+0.82). Neither table is today's: the defaults changed in entries 5–8.
- **The fix.**
  - `docs/Team_Handover.pdf` is kept as Neel wrote it, since it is his dated record.
  - `README.md` now says, under the working documents, what each of the handover's results is
    for, and points here and to entry 4.
  - Entry 4's "Found while checking" now points here.
  - `docs/OPEN_ITEMS.md`: P8 is resolved with this answer.
- **How it was checked.** Each commit was exported with `git archive` into a scratch folder,
  leaving the project untouched, and run headless on the project's candle files with that
  version's own defaults.

### 20. The Streamlit page and Nelstein1 removed, with what only they used

- **Why.** Austin, from the finalize list: "Remove the Streamlit page and Nelstein1, plus the code
  and packages only they use." The desktop app replaced the Streamlit page, and the final app has
  no Nelstein1 (decided 29 Nov).
- **Removed files.**
  - `app.py`: the Streamlit page, 1,890 lines (sidebar and 12 tabs).
  - `fxsim/strategies/nelstein.py`: Nelstein1, 464 lines, with its compiled numba loops.
  - `fxsim/study.py`: the Nelstein1 robustness study, 343 lines.
  - `fxsim/seasonality.py`: the seasonal models behind the Streamlit page's Seasonality tab,
    173 lines. Nothing in the desktop app used it; its findings live on as the Seasonality
    write-up on the Studies page.
  - The git-ignored leftovers: numba's compiled-code cache files for Nelstein1 and the removed
    modules' `.pyc` files.
- **Code that only they used.**
  - `fxsim/strategies/base.py`: the `per_pair` field (Nelstein1 was tuned for each pair
    separately) and the `own_stops` and `stop_note` fields (its own stops).
  - `fxsim/pipeline.py`, `tune_stage`: the per-pair branch. Each strategy now has one frozen set,
    shared by its pairs, and the function returns its report as `"report"` (was `"reports"`
    keyed `"*"`). The docstring no longer mentions the Streamlit page.
  - `fxsim/measures.py`: `PERCENT_MEASURES`, read only by the Streamlit page.
  - `fxsim/runner.py`: the docstring's list of Nelstein1 options.
  - `fxapp/settings.py`: `APP_STRATEGIES`, which existed to leave Nelstein1 out of the app. The
    Settings page now offers every registered strategy, and the default (`None`) selects them
    all.
- **Packages.** `streamlit`, `numba` (only Nelstein1) and `statsmodels` (only the seasonal
  models) are out of `requirements.txt`. `FXPortfolio.spec` still excludes them, so an install
  that has them doesn't bundle them, but its three excludes for the removed `fxsim` modules
  went.
- **Text that named them.**
  - `README.md`: the Streamlit run command, its lines in the layout and code tables, the pointer
    to `nelstein.py` as the example of a strategy with its own stops, and the no-app example
    (now SMA, MACD and Carry; checked to run).
  - `fxapp/studies/seasonality.md`: its Method section now says where the code went (removed
    30 Nov; in the git history at commit `1d6c8f1` and earlier).
  - `fxapp/studies/what-moves-fx.md`: two suggestions that named Nelstein1 now name the
    remaining strategies. `research/` (Neel's report) is unchanged.
- **Not changed.** `docs/APP_MAP.md`'s review of the Streamlit page, kept as the record of what
  it was, and the history in this file.
- **Effect.** None on results. The default run's fingerprint was taken before the removal and
  after entry 21 and is identical: final equity $99,839.92, 128 trades, 549 fills, the hourly
  equity, the fills, the positions, the currency exposure, the 15 strategy–pairs' estimates, the
  tuning picks, and the final equity and fills at every interval of the rebalance sweep.
- **Checked.** No Streamlit process was running when the page was removed.

### 21. Pairs come from the data folder; each strategy file lists its pairs

- **Why.** Austin, from the finalize list: "Take the pairs from the data folder instead of a
  fixed list, with each strategy file listing its pairs." It was decided on 29 Nov ("just take
  what data is given, expect no list, strategies are built per pair and strat files will list
  what pairs they have strats for"; `APP_MAP.md` section 11).
- **The engine.**
  - `fxsim/data.py`:
    - `find_pairs` lists every pair with a `<PAIR>_1h_*.csv` file in the folder.
    - `currencies` reads a pair's two currencies from its six-letter name.
    - `load_available` loads the pairs `find_pairs` finds and returns them; there is no
      "missing" list any more.
    - `quote_to_usd` takes the quote currency from the name.
  - `fxsim/config.py`: `PAIRS` and the unused `CURRENCIES` are gone. A comment says where the
    pairs come from, and that a currency with no placeholder rate starts at 0% in Settings.
  - `fxsim/strategies/base.py`: a strategy must now list its pairs (a `pairs` field with no
    default). `carry_diff` reads the currencies from the name. SMA, MACD and Carry each list all
    five pairs.
  - `fxsim/pipeline.py`:
    - `strategy_pairs` picks the pairs a strategy trades.
    - `tune_stage` tunes each strategy on its own pairs.
    - `run_pipeline` skips a strategy that trades none of the pairs given and builds each
      strategy's assets on its own pairs.
  - `fxsim/portfolio.py`: the currencies come from the name.
- **The app.**
  - `fxapp/compute.py`:
    - `market` loads every file. It puts the five familiar pairs first and any others after them
      by name, so the order of everything shown, and of the assets, is as before.
    - A run tunes and estimates each strategy on the selected pairs its file lists, and keeps
      that list (`pairs_of`).
    - The run's pairs are the ones some strategy trades.
    - The Strategy trades page backtests a strategy on its own pairs.
  - `fxapp/theme.py`: a new pair gets one of the colours the five leave free, the same one from
    run to run, and `pair_sort_key` gives the order above.
  - `fxapp/settings.py`: the rates cover every currency the pairs use; a new one starts at 0%.
  - `fxapp/pages/settings_page.py`: the interest-rate boxes use pattern-matching ids, so Run
    reads whatever currencies there are. Before, it read a fixed list of six set when the app
    started. The Pairs help line says each strategy trades the pairs its file lists.
  - `fxapp/pages/strategy.py`: the pair list follows the chosen strategy (a new callback,
    `pairs_for`).
  - `fxapp/pages/data.py`: the file-check table has a "Strategies that trade it" column, and its
    note says every file is a pair and a strategy trades the pairs its file lists.
  - `fxapp/pages/tuning.py` and `about.py`: tuning is described as running "on the pairs it
    trades". About's account rule takes the currencies whose profits convert to USD from the
    pairs (CAD and JPY today).
  - `README.md`: the Data section, the strategy example (with `pairs=`), and how to add a
    strategy to the built app.
- **Effect.** None on results; see the fingerprint in entry 20. The README's no-app example,
  which keeps the pairs in name order, also ends at $99,839.92.
- **Checked in headless Edge.**
  - Data shows "SMA, MACD, Carry" for every pair.
  - Settings has six rate boxes. Typing a JPY rate of 0.85 and pressing Run carried it into the
    settings the new run uses: About listed "JPY 0.85". This was checked on the source server
    and on the exe.
  - On Strategy trades, picking SMA crossover redrew the page for it, and the pair list held its
    five pairs.
  - All 192 formula overlays passed (97 on fresh loads, 95 moving with the tabs), as did the
    dollar-format check on all 12 pages. There were no JavaScript errors.

### 22. The About page's two diagrams drawn as pictures

- **Why.** Austin, from the finalize list: "Draw the About page's two diagrams as pictures;
  they're numbered lists right now." `APP_MAP.md` section 4 specified them as SVG.
- **New: `fxapp/diagrams.py`.** It builds both diagrams as SVG from the current settings.
  - **"Before trading, done once":** five steps with arrows.
    - Hourly candles: the number of pairs, on one clock, gaps not filled.
    - Strategies: the selected ones.
    - Tune: walk-forward's pick, with the tuning period.
    - Estimate: return after costs, and risk, with the estimation period.
    - Trade: the hourly loop below, with the simulation period.
  - **"While trading, on every hourly bar":** a flowchart.
    - The bar closes.
    - "Exit signal or stop hit?" If yes, close it now: an exit fills at the next open, a stop
      inside the bar.
    - "Rebalance check due?" (every N hours). If yes: "A signal opened or closed, or leverage
      above the cap?" If yes, the optimizer sets the weights, within the leverage and currency
      caps.
    - One net order per pair, at the open, with its costs.
    - Hold to the next bar: carry, the trailing stop, the cash rate.
    - Record, then back to the top for the next bar.
    - When no check is due and entries between checks are on: "New signal waiting, and an exit
      freed capital?" If yes, it takes the freed capital, shared by return ÷ variance. Every
      "no" leads to hold.
    - The numbers are this run's: 4 hours, 2×, 0.01% and 4% on defaults.
  - **How it's drawn.** The SVG goes into the page inline, through
    `dcc.Markdown(dangerously_allow_html=True)`, so its colours come from the page's CSS
    variables and follow the Light | Dark switch without a redraw. Arrowheads are plain
    triangles rather than SVG markers, so nothing depends on element ids.
  - **Read aloud.** Each diagram is `role="img"`, with an `aria-label` and a `<title>` that give
    its whole flow in words.
- **Changed.**
  - `fxapp/pages/about.py`: the two lists are replaced by the diagrams, with a caption ("Diamonds
    are questions; follow yes or no. …").
  - `fxapp/assets/style.css`: the `.dg-*` rules are added, and the lists' `.chain`, `.loop` and
    `.branch` rules are removed.
- **Checked in headless Edge,** on the source server and on the exe, in both themes:
  - both diagrams are drawn, each inside its card, with every label inside the picture;
  - the setup diagram has 5 steps and the loop 4 questions;
  - the old lists are gone;
  - the colours follow the theme (box fill and ink were read back in each);
  - there were no JavaScript errors.

  Screenshots were looked over in both themes.

### 23. Open items brought up to date (no code change)

- **Why.** Austin answered Q1, Q2, P4 and P8, and asked for the list "updated to the current
  project".
- **`docs/OPEN_ITEMS.md`.**
  - **Q1 resolved.** The push goes to Neel's repo, still as one batch near the end. It needs
    write access there for the account git signs in with.
  - **Q2 and P3 resolved.** EUR/JPY is dropped (entry 18).
  - **P8 resolved** (entry 19).
  - **P4 kept open** for discussion, with what the cap is for, why it can't act on these pairs,
    and numbers from the default run.
  - **The plan-decision notes (D4–D12) restated for the app as it is:**
    - D4 never comes up on defaults;
    - 2 of 15 strategy–pairs qualify;
    - no rebalance is flagged unreachable;
    - the desktop app has no period-overlap warning;
    - Nelstein1 is gone.
  - **Q4's item 5 dropped.** Its report timing was settled as not a concern (Q6), and its note on
    splitting the Streamlit `app.py` no longer applies.
  - **Two new problems.** P11: the header isn't pinned. P12: the desktop app doesn't flag
    overlapping periods, though the Streamlit page did.
- **`docs/APP_MAP.md`.** The three finalize items done in entries 20–22 moved to "Finalize items
  done"; section 11's decision is marked done.
- **The rebuilt exe** (1 min 21 s) passed all 34 HTTP checks and every browser check in entries
  21 and 22, plus the 97 formula overlays on fresh loads. None of numba, streamlit or
  statsmodels is in its `_internal` folder.

### 24. Documentation for Neel, and two fixes so new strategies show properly

- **Why.** Austin: "update documentation for partner, we're pushing for them to build strategies
  on top of what we have, we will continue making edits after". Written for Neel. He knows his
  own code as of the handover but not the changes since.
- **New: `docs/STRATEGY_GUIDE.md`,** how to build a strategy on the current code:
  - **The steps:** a module in `fxsim/strategies/`, its `pairs`, the app, and the two lines the
    exe needs.
  - **A signal strategy,** with a worked example: what `signal()` receives and must return, the
    look-ahead rule, and what the engine does with the signal.
  - **Every field of `register(...)`,** noting that `default` is read by nothing at present.
  - **A strategy with its own `backtest()`,** with a worked example that has its own stop, and
    which shared options to pass on.
  - **How a strategy is judged:** tuning, estimation and the portfolio, with the bar to clear.
    That is the round-trip cost by pair (2.80–3.26 bp), the cash hurdle (about 0.55 bp per day
    held), and a table of the current strategies' 2023 estimates.
  - **That a strategy which never gets money still changes the portfolio** (P13).
  - **How to try it,** from Python and in the app; checks before sharing; and where the code is.
- **New: `docs/HANDBACK.md`,** the short version of `CHANGES.md` for Neel:
  - the app and its default result;
  - each rule change, with the default run after it, from $79,706 to $99,799;
  - the code changes that matter when building strategies;
  - the open items worth knowing;
  - how to work alongside our edits: pull, a branch of his own, strategies in new files, and
    asking Austin before touching shared files.
- **`README.md`:** a pointer to both at the top, both in the working-documents table, and a link
  from "Adding a strategy" to the guide.
- **Fixed, found by running a new strategy through the app:**
  - **Estimation page, matching rows to a strategy.** Each strategy's points were picked by the
    first word of its name (with Carry special-cased). They are now picked by its short label,
    which is how its assets are named ("Mom · EURUSD"). A strategy called "Momentum
    (time-series)" with the short label "Mom" would have had no points on the chart. The three
    current strategies match exactly as before.
  - **Colours.** A strategy other than SMA, MACD and Carry was drawn grey on the Estimation
    chart. `theme.strategy_color` now gives it the next colour those three leave free, in
    registry order, so it doesn't change with what is selected.
- **How it was checked.**
  - **A scratch copy** of the code and data, with two throwaway strategies added:
    - Momentum: a signal strategy on EUR/USD, GBP/USD and USD/JPY only;
    - Range breakout: its own `backtest()`, replacing the shared trailing stop with its own.
  - **The pipeline:** 23 strategy–pairs. Momentum was tuned and estimated on its three pairs
    only, and the breakout tuned its stop. Neither qualified for money.
  - **The app, in headless Edge:**
    - both strategies were in Settings, selected, and named in Home's subtitle;
    - the Estimation chart and table had both, each strategy in its own colour, with 3 + 5 rows;
    - Tuning had a section for each;
    - on Strategy trades, Momentum's pair list held exactly its three pairs, and the breakout
      page drew;
    - Data listed which strategies trade each pair;
    - About carried Momentum's notes, and the setup diagram said "5 strategies";
    - there were no JavaScript errors.
  - **HTTP:** the 31 route and theme checks that ran all passed. The run then stopped at the
    saved-theme check, which looks for its file in another test folder.
  - **The guide's two Python snippets** ran: the one-pair backtest, and the pipeline with "mom"
    added.
  - **The real project:** the default run is unchanged. The fixes only change how a strategy
    other than the three is drawn.

## 1 Dec 2026

### 25. Strategy–pairs that don't qualify send no signals (was P13)

- **Why.** P13: a rebalance check runs on the clock (every 4 hours by default) and does nothing
  unless a signal opened or closed since the previous check, or leverage drifted above the cap.
  Signals from strategy–pairs whose estimate was at or below zero counted too. They could never be
  held, but the re-optimization they set off resized the positions that were held, which had
  drifted from their target weights. Austin: "strategies that don't make money should not even
  send trading signals as it makes no sense for someone to try to trade them, the optimizer is
  meant for profitable strategies."
- **How much it drove, in the default run before the change.**
  - 1,279 of the 1,590 rebalance log entries were set off only by signals that couldn't qualify.
  - Those checks resized Carry's two positions 151 times: $406,630 of notional, $62.20 in costs
    (37 fills on EUR/USD, 114 on USD/JPY).
  - Adding two throwaway strategies that didn't qualify (entry 24) moved the result from
    $99,839.92 to $99,831.56. Every strategy added would have shifted the others' results.
- **The rule now.** Only a strategy–pair with a positive expected return after costs and cash
  sends signals to the portfolio. The others' signals never reach it, so they can't set off a
  check, get money, or change anything else. They are still tuned and estimated, and still shown
  on the Tuning, Estimation and Strategy trades pages.
- **Code.**
  - `fxsim/portfolio.py`: `Asset.qualifies` (a finite estimate above zero). `simulate` indexes
    signal events only for assets that qualify. The module docstring now says a check does nothing
    unless something changed, and that only qualifying strategy–pairs send signals.
  - `fxapp/compute.py`, `optimizer_stats`: "signals never held" counts only the signals sent;
    the signals that weren't sent are counted on their own (`not_sent`), with `n_ok` and `n_assets`.
  - `fxapp/pages/optimizer.py`: the "Signals never held" table loses its qualifies / doesn't
    qualify columns (the second was every non-qualifying signal) and gets a note: "Signals sent
    by the 2 of 15 strategy–pairs that qualify … The other 13 sent none: their 2,670 signals in
    the simulation never reached the portfolio." The tile reads "of 173 sent in the simulation".
    The callout's count uses `n_ok`.
  - `fxapp/pages/about.py`: "Getting money" says only qualifying strategy–pairs send signals;
    "Rebalancing" says a check does nothing unless, since the previous check, a signal opened or
    closed or leverage drifted.
  - `fxapp/diagrams.py`: the setup diagram's Estimate box says "only return > 0 trades"; the
    loop's first box says "strategies that qualify update their signals"; both descriptions
    (aria-label and title) say the same.
  - `fxapp/pages/settings_page.py`: the "Enter new signals between checks" help no longer says
    "with a positive estimate", since every signal the portfolio sees has one.
- **Effect on the default run.**

  | | Before | After |
  |---|---|---|
  | Final equity | $99,839.92 (−0.16%) | $99,665.06 (−0.33%) |
  | Sharpe | −0.31 | −0.32 |
  | Max drawdown | 16.30% | 16.18% |
  | Trades | 128 | 128 |
  | Fills | 549 | 356 |
  | Costs | $7,451.24 | $7,388.14 |
  | Rebalance log entries | 1,590 | 251 |

  The same 128 trades are held; what's gone are the resizes the other strategies' signals set
  off. Those happened to help slightly: pulling the drifted positions back to target was worth
  about $175 here, and the run is lower at every interval in the Rebalancing sweep, by $33 to
  $304 (1 h $98,479.23, 2 h $100,089.57, 4 h $99,665.06, 6 h $97,308.48, 8 h $100,740.78, 12 h
  $92,795.93, 24 h $95,601.11, 30 h $93,472.51, 48 h $97,326.47).
- **Considered and not taken.** Re-optimizing at every check whatever changed would also make the
  result independent of strategies that don't qualify ($99,927.16, 585 fills). It was measured and
  offered; Austin chose that non-qualifying strategies send no signals.
- **Docs.** `OPEN_ITEMS.md`: P13 moved to Resolved; the header's default run, D12, and P4's
  numbers updated from this run (dollar exposure 1.95× on average; hours above the currency cap
  EUR 232, JPY 284; 6,088 hours holding, all one-way on the dollar, unchanged).
  `STRATEGY_GUIDE.md`: the judging steps and the closing note now say a strategy that doesn't
  qualify leaves the portfolio exactly as it was. `HANDBACK.md`: the default run, and a row in the
  results chain. `APP_MAP.md`: the current-default figures.
- **How it was checked.**
  - Before changing the code, the same rule was measured by running the simulation on the two
    qualifying assets only; the changed code gives exactly that run ($99,665.06, 356 fills, 251
    log entries).
  - **A scratch copy with the two throwaway strategies of entry 24** (23 strategy–pairs, 2
    qualifying) gives the identical run: $99,665.06, 128 trades, 356 fills, $7,388.14, 251 log
    entries. Before this change they moved it.
  - **The rebuilt exe** passed all 34 HTTP checks, the 192 formula overlays, and the 21 About,
    Strategy, Settings and Data browser checks (both diagrams inside their cards with no text
    outside, in both themes). The Optimizer and About pages were checked in screenshots.

### 26. The optimizer against a blind book, and an average cost for every position

- **Why.** Austin: "positions should have a running cost if not already, including hypothetical
  positions, that way the optimizer tab can show how the optimizer effected P&L over just
  following strats blindly". Decided with him, in this order:
  - **The blind book follows the qualifying signals only,** the same ones the portfolio gets
    ("qualifying only but expand on it for approval before implementing"; the expanded design
    was approved with "yes and all extras").
  - **Its sizing is the leverage cap split equally among the signals open,** reset whenever one
    opens or closes.
  - **The Optimizer page shows all four views** offered: P&L tiles and both equity curves, the gap
    by cause, a table by strategy–pair, and a table of every signal.
  - **"Running cost" means a position's average cost:** "price paid at entry in total for the
    position − P&L + reentries etc". Fees and carry are in it, so it is the true break-even.
  - **Extras:** an average cost column on the Trades page, and a chart of one signal's life.
  - **"I want charts to show P&L from trades as it happens when hovered over exits and sells."**
- **What existed before.**
  - A held position already paid transaction cost and slippage at every fill, and carry built up
    every hour.
  - But its costs were only totalled per trade, and nothing tracked an average cost.
  - A signal the portfolio didn't hold had costs only in its strategy's standalone backtest, at a
    fixed $100,000, with no account around it.
- **Average cost (`fxsim/portfolio.py`, `simulate`).**
  - **A position is one signal's life,** however often the account resizes it, drops it or buys
    it back.
  - **Two numbers are kept for it:**
    - $U$, the P&L of the units held that no sale has taken out yet: price moves and carry since
      they were bought, less the cost of buying them;
    - $R$, what its sales have realized so far.
  - **A sale** (a cut or a close) realizes the sold units' share of $U$, less the sale's own cost:
    $P = (s / n) \, U - c$.
  - **The average cost** is the price at which closing the rest leaves the signal's whole P&L at
    zero: $\bar{p} = p - (U + R) / (d \cdot n \cdot q)$. It is what was paid, plus adds, minus
    what sales took out, with costs and carry, per unit held.
    - $p$: the price now; $n$: units held; $d$: +1 long, −1 short;
    - $q$: USD per unit of the pair's second currency.
  - **A worked example** (long EUR/USD, no fees), also checked in code:

    | Event | Units held | Price | Running cost | Average cost |
    |---|---|---|---|---|
    | Buy at entry | 100,000 | 1.1000 | $110,000 | 1.1000 |
    | Add 50,000 at a check | 150,000 | 1.1100 | $165,500 | 1.1033 |
    | Cut 30,000 | 120,000 | 1.1200 | $131,900 | 1.0992 |
    | Exit | 0 | 1.1150 | | P&L $1,900 |

    The cut realizes $500 and lowers the average. The exit's P&L, $1,900, includes the $500.
  - **New outputs of `simulate`.** None of them changes a number the app already showed.
    - `signals`: one row per signal of a qualifying strategy–pair, held or not. It gives how the
      account took it (first check, later check, between checks, never), the first fill's price,
      the average cost before the final sale, the largest size × equity, adds and cuts, and the P&L
      split.
    - `positions_log`: every buy and sale of each position, with the units, price, cost, what a
      sale realized, the signal's running total, and the average cost after.
    - `position_paths`: each qualifying position's average cost and USD size, hour by hour.
    - Trades gain `avg_cost`, the break-even just before the exit.
  - **Bookkeeping.** The entries index now carries each signal's row in its trades table. The
    open-of-bar bookkeeping hands a position from one signal to the next when a strategy exits
    and re-enters at the same bar. Stops and end-of-window closes record their sales too.
  - **Empty runs.** The fills and rebalance logs now keep their columns when empty (`FILL_COLS`,
    `REBALANCE_COLS`). See "Also fixed" below.
- **The blind book.**
  - `fxsim/optimizer.py`, `equal_split`: weights = the cap ÷ the number of open signals. It uses
    no estimates, and opposite signals on one pair are both kept and net out.
  - `fxsim/portfolio.py`, `every_bar`: a check on every bar, so each signal is acted on at its
    own fill.
  - `simulate(resize_on_drift=False)` and `portfolio_stage(resize_on_drift=...)`: a check only
    acts when a signal opened or closed. The default (True) is the portfolio's rule.
  - `fxsim/pipeline.py`, `optimizer_steps`: the blind book, then one full run per added rule —
    wait for the checks, entries between checks, resizing on drift — and last the optimizer's
    weights, which is the portfolio itself (reused when passed in). `OPTIMIZER_STEPS` names the
    steps.
- **What it shows on the default run.**

  | Step | Final equity | Effect | Fills | Costs |
  |---|---|---|---|---|
  | Blind book | $92,328.62 (−7.67%) | | 490 | $11,139.67 |
  | Wait for the rebalance checks | $93,202.31 | +$873.69 | 323 | $7,193.33 |
  | Enter between checks into freed capital | $92,941.27 | −$261.05 | 336 | $7,475.86 |
  | Resize at checks when leverage drifts above the cap | $93,007.05 | +$65.79 | 356 | $7,478.08 |
  | The optimizer's weights (the portfolio) | $99,665.06 (−0.33%) | +$6,658.01 | 356 | $7,388.14 |

  - **The optimizer is worth +$7,336.44, most of it its weights.** With both carry signals open,
    it holds USD/JPY at 1.62× and EUR/USD at 0.38×, where the equal split holds 1× each.
  - **Waiting for checks saves $3,946 in costs:** the blind book resizes whenever a signal opens
    or closes.
  - **The order of the steps matters a little.** Adding the weights first makes them +$6,063.45,
    then the checks +$1,546.63, entries between checks −$353.84 and drift +$80.20. The page uses
    checks first and weights last, as approved, and says the effects depend on the order.
  - **Positions on the default run:**
    - Portfolio: 173 signals, 128 held, with 128 entries, 45 adds, 55 cuts, 124 strategy exits and
      4 trailing stops.
    - Blind book: all 173 held, with 73 adds and 71 cuts.
- **The app.**
  - **`fxapp/compute.py`:** `versus_blind` makes the steps the first time the Optimizer page
    opens: four runs, about 0.3 s each, and the page builds in about 2.4 s the first time, 0.6 s
    after that. `versus_signals` sets both books' signal tables side by side.
  - **`fxapp/pages/optimizer.py`:** a new first section, "The optimizer against following the
    signals blindly":
    - **Tiles:** each book's P&L, the optimizer's effect, each book's costs.
    - **Equity of both books,** hour by hour, with a dot at every sale. Hovering near a dot lists
      that hour's sales: the units, the price, what each realized and the signal's total so far.
      Hover goes by time, so when both books sold at about the same time both are listed. The lines
      don't answer hover: a dot sits on its line, and a tie went to the line.
    - **The gap, day by day.**
    - **The gap by cause:** a waterfall and the table above, full width.
    - **Costs by what the position did,** for both books; the resizing costs are the added-to and
      cut-back rows.
    - **By strategy–pair:** signals, held, P&L, gap, costs and carry in each book. Its note
      reconciles the signals' total plus interest with each book's P&L.
    - **Every signal:** a sortable, filterable table; click a row for its chart.
    - **One signal's chart:** the price, both books' average cost lines, every buy (circle) and
      sale (diamond) with hover, and both sizes underneath.
      - The paths are per strategy–pair, so the chart shows only this signal's life.
      - The padding around it stops at a market gap, so no weekend shows.
      - It starts on the signal with the largest gap.
    - **The callout** for a run where nothing opened late now says the optimizer "still decides
      how much of each to hold".
    - **The existing content** follows under "What the rebalance checks decided".
  - **`fxapp/pages/trades.py`:** an Average cost column, and its formula beside the exits count.
  - **`fxapp/pages/about.py`:** a rules group, "Positions and the optimizer's worth", with three
    rules and their formulas.
  - **`fxapp/formulas.py`:** four overlays: Average cost, Realized on a sale, Blind book, and
    Optimizer's effect.
  - **`fxapp/app.py`:** registers the Optimizer page's callback for clicking a signal.
  - **`fxapp/assets/style.css`:** `.section-title` for a page in two parts.
- **Also fixed.** A run where no strategy–pair qualifies (SMA alone, say) crashed the Optimizer
  page: with no fills, the fills table had no columns. That has been possible since nothing
  qualified, and entry 25 makes such runs likelier. The logs now keep their columns, and the
  signal table handles being empty. Every run page builds for such a run; its equity is idle
  cash at 4%, $106,162.12.
- **Docs.**
  - `APP_MAP.md`: the pages table, and a new section, "Optimizer against the blind book".
  - `STRATEGY_GUIDE.md`: what the Trades and Optimizer pages show for a new strategy.
  - `HANDBACK.md`: the new outputs and the Optimizer page.
  - `README.md`: the code table.
- **How it was checked.**
  - **The default run's fingerprint is identical** before and after on all 14 keys: equity, fills,
    positions, exposure, estimates, tuning picks and the interval sweep.
  - **The blind book and the steps reproduce the scratch prototype to the cent.** The last step
    rerun equals the portfolio.
  - **Reconciliations, in both books:**
    - each signal's sales add up to its P&L, and the running total after its last sale equals it;
    - the signals' P&L plus interest equals the book's P&L;
    - every fill's cost is in the position log;
    - trades and signals agree by asset;
    - every position ends flat;
    - at every final sale, P&L = $d \cdot n \cdot q \cdot (p - \bar{p}) - c$, worst miss 2e-11.
  - **The portfolio's entry classes match the Optimizer page's existing counts:** 100 at the
    first check, 28 between checks, 0 late, 45 never held.
  - **The worked example** gives 1.10333, then $500 and 1.09917, then $1,900.
  - **In headless Edge, with real mouse moves:**
    - the section comes first, with the tiles' numbers;
    - hovering sale dots on both books gives what they realized;
    - clicking a row shows that signal's chart;
    - its sale hover lists both books when they sold at the same bar, and its buy hover gives the
      new average cost;
    - the charts recolor in the dark theme;
    - Trades has the column, and About has the three rules with their formulas;
    - there were no JavaScript errors.
  - **The rebuilt exe** passed the 34 HTTP checks, the 216 formula overlays (24 more than
    before), those browser checks, and the 21 About, Strategy, Settings and Data checks.

### 27. Missed P&L of the signals never held

- **Why.** Austin: "record the missed P&L from signals never held".
- **What it is.** What the blind book (entry 26) made on each signal the portfolio never held,
  after costs: what holding it would have earned, or cost, at the blind book's size.
- **The default run.** All 45 were Carry signals lasting 1 to 3 hours, and each closed before a check came. All 45
  lost in the blind book: −$10,500.95, $2,418.47 of it costs. None was given zero weight at a
  check. Recorded as `OPEN_ITEMS.md` P14, Carry's trend filter flickering.
- **Code.**
  - `fxapp/compute.py`, `optimizer_stats`: keeps which signals fall in each never-held group
    (`never_ids`).
  - `fxapp/pages/optimizer.py`: the "Signals never held" table has a Missed P&L column and total,
    and its tile's note gives the total. The card's note says what the column is, with the blind
    book's formula.
- **Effect on results.** None; it only reports them.
- **How it was checked.** The 45 signals found this way are exactly those the signal table marks
  never held, and both total −$10,500.95. In headless Edge the table reads $0.00 (zero weight),
  −$10,500.95 (closed before a check) and −$10,500.95 in total, and the tile matches. The formula
  overlays pass (218), with no JavaScript errors.

### 28. Two more portfolio objectives: best Sortino and highest expected return

- **Why.** Austin: "add a setting for optimizing for simply max return, and best sortino and best
  calmar".
  - Best Calmar needs a drawdown for a mix of open signals, which the per-trade estimates don't
    have. Three ways to get one were offered; Austin: "forget calmar then".
- **Best Sortino** (`"sortino"`). It works like best Sharpe, with the downside deviation in
  place of the standard deviation.
  - Weights are in proportion to $\mu_i / \delta_i^2$, held at the leverage cap (or the currency
    cap).
  - $\delta_i$ is each strategy–pair's downside deviation per trade, measured on the same returns
    its expected return averages: after costs and the cash its margin gives up. Every trade counts,
    and one that made money counts as zero.
  - A signal with no shortfall at all ($\delta = 0$) would take the cap first.
- **Highest expected return** (`"max_return"`). It maximizes $\sum_i w_i \mu_i$ subject to the
  leverage and currency caps, with no risk weighed.
  - It is solved exactly as a linear program (`scipy.optimize.linprog`, HiGHS), so the cap goes to
    the best open signal, and on to the next only where the currency cap stops it.
- **Code.**
  - `fxsim/estimation.py`: `downside_ret`.
  - `fxsim/portfolio.py`: `Asset.downside`, passed to the optimizer as `downside=`.
  - `fxsim/pipeline.py`: `estimate_stage` fills it in.
  - `fxsim/optimizer.py`: the two objectives, `_solve_max_return`, and `AT_CAP`, the objectives
    that fill the cap.
  - The Settings dropdown, the Portfolio page's objective line and About read `OBJECTIVES`, so
    they list the new ones with no other change.
- **The app.**
  - Settings' objective formula overlay covers both.
  - The Estimation table has a Downside column with its formula, and its introduction says what
    the downside is for.
  - About says best Sharpe, best Sortino and highest expected return hold at the cap.
- **The default run under each objective** (the default stays best Sharpe):

  | Objective | Final equity | Fills | Costs | Trades | Both carry signals open |
  |---|---|---|---|---|---|
  | Best Sharpe | $99,665.06 | 356 | $7,388.14 | 128 | EUR/USD 0.38, USD/JPY 1.62 |
  | Best Sortino | $99,333.40 | 356 | $7,393.15 | 128 | EUR/USD 0.41, USD/JPY 1.59 |
  | Highest expected return | $103,831.29 | 262 | $7,327.97 | 100 | all of it in USD/JPY |
  | Most reward under the risk cap | $105,362.63 | 283 | $4,100.65 | 128 | EUR/USD 0.72, USD/JPY 0.96 |
  | Least risk above the floor | $105,872.59 | 256 | $1,875.46 | 102 | EUR/USD 0.08, USD/JPY 0.33 |

  Carry's 2023 downside deviations are 18.9 bp (EUR/USD) and 28.5 bp (USD/JPY), against
  standard deviations of 64.1 and 92.2. That is why Sortino gives EUR/USD a little more than
  Sharpe does.
- **How it was checked.**
  - The default (best Sharpe) run's fingerprint is unchanged on all 14 keys.
  - In headless Edge, Settings lists the five objectives, and the formula overlay follows the
    choice.
  - A run started from Settings with highest expected return ends at $103,831.29, in the dev app
    and in the rebuilt exe; the exe bundles the HiGHS solver.

### 29. One chart look for Home, Optimizer and Strategy trades

- **Why.** From the Home pitch, Austin picked items 3, 6 and 7:
  - sale dots whose hover gives what each sale realized;
  - the blind book and idle cash as lines to switch on;
  - hourly detail when zoomed in, daily when zoomed out.

  He added "the optimizer page also needs to show entries like the strategy trades page and
  strategy trades page's chart needs to be updated with the new features from the optimizer page
  as well. you can standardize this across all three".
- **`fxapp/charts.py`, new.** One builder for the charts with trades on them.
  - **Markers.** Buys are triangles, up for a long and down for a short (a diamond on a day with
    both); sales and closes are circles, and stops are crosses. A sale's line says what it realized
    and the running total; a buy's, its size and the average cost it leaves. Each line carries its
    own date.
  - **Hover.** "x unified": hovering a day lists the lines' values and every trade that day under a
    heading per trace ("Portfolio sales", "Blind book buys"). Markers sit on the line's own time
    grid, on the equity line for books and at the fill price for price charts.
  - **Zoom.** Zoomed out, the lines are daily (each day's last value) and trades are grouped by
    day. Zooming in to 45 days or less redraws the chart hour by hour for the visible window and a
    margin, through one callback for all of them (`fx-timechart` ids, rebuilt from the chart's
    name). The figure keeps its uirevision, so the zoom stays where the reader put it.
    Double-clicking redraws it daily. Zooming while still daily sends nothing. The theme switch
    recolors it in place.
  - **Legend.** Its icon is a trace's first marker, so the plainest marker leads (a triangle, a
    circle).
- **Home.**
  - The portfolio's equity with its buys and sales.
  - The blind book (entry 26) and idle cash at the cash rate, both off until clicked in the legend.
  - A dotted line at the starting capital.
  - The note says how to read and use it.
- **Optimizer.**
  - The equity chart of both books now shows entries as well as sales, both books' lines answer
    hover, and idle cash can be switched on.
  - The signal chart uses the same markers and hover.
- **Strategy trades.**
  - The one-pair chart is the shared chart: the close, the trailing stop, a new break-even line, and
    the entries and exits with each exit's P&L split (price, carry, costs) and the running total.
  - The trade list has the average cost.
- **The engine (`fxsim/engine.py`).** The break-even comes from the engine:
  - `res.hourly["breakeven"]` is the open trade's break-even at each close: the price that leaves
    it at zero, with the entry cost and carry.
  - Each trade's `avg_cost` is that price just before the exit.

  Both are new columns; no other number moves. A strategy with its own `backtest()` may leave them
  out.
- **`fxapp/compute.py`.**
  - The run makes the blind book in the background ("Following the same signals blindly", about a
    second), so Home can draw it.
  - `cash_path`: equity if the capital had sat as idle cash, credited exactly as the simulation
    credits interest.
- **Payload.** The Optimizer page fell from about 1.2 MB to 576 KB, since the equity chart now
  sends daily points until zoomed in.
- **Docs.** APP_MAP (the Home equity chart is done; the pages table), STRATEGY_GUIDE (the new
  columns, objectives and the Strategy trades chart), HANDBACK, README.
- **How it was checked.**
  - The default run's fingerprint is unchanged on all 14 keys.
  - The break-even identity, P&L = $d \cdot n \cdot q \cdot (\text{exit} - \text{average cost})$ −
    the exit's cost, holds on all 9,461 standalone trades of every strategy, pair and period, worst
    miss 1e-11.
  - The idle-cash line ends at $106,162.12, exactly where a run that trades nothing ends.
  - Every buy and sale marker sits on its book's line, daily and hourly.
  - **In headless Edge, with real drags, double-clicks and mouse moves:**
    - all three charts switch to hourly on zoom and back to daily on double-click;
    - hovers list the right trades;
    - the legend switches the blind book on, and the dark theme recolors in place;
    - the strategy dropdown rebuilds the chart under its own name;
    - there were no JavaScript errors.
  - **Over HTTP:** the time chart's callback recolors in place, redraws hourly with the same
    uirevision, redraws daily on a reset, and sends nothing while still daily (39 HTTP checks).
  - **The rebuilt exe** passed the HTTP checks, the browser checks (26 charts, 19 Optimizer
    section, 21 pages) and the 226 formula overlays.

### 30. Gains and losses in color everywhere; the blind book's trades on Home

- **Why.** Austin: "buys and sells missing for blind book on home page" and "color code P&L and
  returns everywhere they appear including hover boxes".
- **The blind book on Home.**
  - Its buys and sales are now on the Home chart, in the blind book's legend group. They are off
    with it, and one click on "Blind book" shows the line and its trades together.
  - Every chart with trades keeps the same traces in the same order, empty when a window has no
    trade of one kind, and every trace has a fixed uid. So a series switched on in the legend stays
    on when the chart is redrawn for a zoom.
- **The colors.** Gains are green and losses red: the palette's success-text green and its
  critical red.

  | | Light | Dark |
  |---|---|---|
  | Gain | `#006300` (7.4:1) | `#0ca30c` (5.2:1) |
  | Loss | `#d03b3b` (4.7:1) | `#e66767` (5.4:1) |

  The contrasts are against the card surface. The sign stays in every number, so color never
  carries it alone.
- **What is colored.**
  - P&L: price P&L, carry, interest, net P&L, realized amounts, gaps, the optimizer's effect and
    missed P&L.
  - Returns: total, annualized and per-trade expected returns, and the rebalance log's expected
    return.
  - Tuning scores, when the tuning measure is a return.
  - Not colored: costs (always paid), equity, Sharpe-type ratios, drawdowns, exposures and sizes.
- **Where.**
  - Tiles: Home, Portfolio, Trades, Optimizer, Strategy trades and Rebalancing.
  - Tables:
    - the Optimizer's steps, strategy–pairs, missed P&L and signal card;
    - Strategy trades' pairs;
    - Rebalancing's intervals;
    - Estimation's per-trade returns;
    - Tuning.
  - Sortable tables: Trades' and Strategy trades' P&L and return columns, and the Optimizer's
    signal P&L, gap and the rebalance log.
  - Notes: the Optimizer's reconciliation, the never-held tile and the signal card's gap.
  - Hover boxes:
    - every trade on the Home, Optimizer and Strategy trades charts, and the signal chart;
    - the gap chart, the waterfall (its labels too) and the frontier;
    - Portfolio's P&L by pair, Rebalancing's return bars and the Estimation chart;
    - Tuning's bars when the measure is a return.
- **Code.**
  - `assets/style.css`: `--pos` and `--neg` in both themes, and the `.pos` and `.neg` classes.
  - `fxapp/theme.py`: `POS` and `NEG`, `sign_class`, `colored` (chart text) and `signed_text` (a
    colored hover number). `lines()` and `bars()` take `"signed": True` per series. `recolor()` now
    also steps these two colors inside chart text (hover, labels), since they sit in the strings
    rather than in color attributes.
  - `fxapp/components.py`: `signed`, `pnl` and `ret`, and the data-table kinds `pnl` and `signed`,
    colored by the table's own conditional styles.
  - `fxapp/charts.py`: colored event text; `trade_traces(visible=...)`, always two traces with uids;
    `_equity` gives a book's trades its line's visibility.
- **Effect on results.** None; the default run is unchanged.
- **How it was checked.**
  - Every run page builds with its colored numbers. The dark recolor steps the chart-text colors
    and steps them back exactly.
  - **In headless Edge, in both themes:**
    - the Total return, Average loss and Optimizer's-effect tiles have the right class and computed
      color;
    - Trades' Net P&L cells and Estimation's after-costs-and-cash cells are green above zero and red
      below;
    - a sale's hover on Home and the waterfall labels carry the light steps in light and the dark
      steps in dark;
    - one legend click shows the blind book with its buys and sales, and a blind sale's hover lists
      what it realized.
  - **The rebuilt exe** passed the 39 HTTP checks, 17 color checks, 27 chart checks, 19 Optimizer
    section checks, 21 page checks and the 226 formula overlays.

### 31. Buy/sell and long/short in color in the tables

- **Why.** Austin: "color code buy/sell and long/short on the trades page's tables".
- **The colors.** Blue for buy and long, amber for sell and short. They are kept apart from the
  gain and loss green and red of entry 30, since a sale or a short is not a loss. Both are
  text-safe steps:

  | | Light | Dark |
  |---|---|---|
  | Buy / long | `#1c5cab` (6.5:1) | `#86b6ef` (8.2:1) |
  | Sell / short | `#965c00` (5.3:1) | `#e8a54f` (8.2:1) |

  The contrasts are against the card surface. The amber sits 13.7 (light) and 15.7 (dark) in
  OKLab ΔE×100 from the loss red; the first orange tried, `#b54a1d`, was only 6.5 from it.
- **Where.**
  - Trades: the Trade list's Side (long/short) and the Orders sent to market's Side (buy/sell).
  - The same convention on the two other tables with a side: the Optimizer's every-signal table
    and Strategy trades' trade list.
- **Code.**
  - `assets/style.css`: `--buy` and `--sell` in both themes.
  - `fxapp/components.py`: the data-table kind `side`, left-aligned text colored by its value.
  - The four tables use it.
- **Effect on results.** None.
- **How it was checked.**
  - In headless Edge, in both themes, every Side cell on the Trades, Optimizer and Strategy trades
    tables has the right computed color and stays left-aligned, with no JavaScript errors.
  - The rebuilt exe passed the 39 HTTP checks and the side, color, chart and Optimizer-section
    browser checks.

### 32. SMA x MACD strategy

- **Why.** Austin: "add a SMA x MACD strat that requires buy signals from both but sell signals from one".
- **The rule** (`fxsim/strategies/sma_macd.py`): long only while the SMA crossover and the MACD crossover both
  say long; the trade closes as soon as either one turns. Shorts mirror it. Flat while the two disagree.
  Shared trailing stop and costs. Grid: SMA 20/120 or 40/200 × MACD 12/26/9, 24/52/9 or 24/52/18 (6 sets).
  Registered in `fxapp/compute.py` and `FXPortfolio.spec`; selected by default like the others.
- **Default run.** Tuning freezes SMA 40/200, MACD 24/52/18. Estimates (2023, after costs and cash): EUR/USD
  −5.8, GBP/USD −5.7, AUD/USD −4.3, USD/CAD −3.0, **USD/JPY +0.8 bp**, so SMA x MACD on USD/JPY qualifies
  and joins the portfolio. The default run moves from $99,665.06 (128 trades, 356 fills) to **$99,696.20**
  (317 trades, 975 fills), Sharpe −0.26, max drawdown 19.56%, costs $15,208.72; the blind book ends at
  $91,153.61. README, STRATEGY_GUIDE, HANDBACK, OPEN_ITEMS and APP_MAP now quote this run (older entries keep
  the figures of their time).
- **Checked.** The signal is long only where both parts are long, short only where both are short, and flat
  exactly where they differ (EUR/USD, all bars). The app and exe rebuilt.

### 33. Home's tiles in two rows of four

- **Why.** Austin: "rearrange the home page to a 2x4 grid of metrics".
- **Before.** The eight tiles filled as many 210px columns as fit, so the rows changed with the window
  (for example 5 and 3, or 6 and 2).
- **Now.** Always four per row: Final equity, Total return, Max drawdown and Sharpe on top; Trades taken,
  Win rate, Fills sent to market and Costs paid below. On a window 640px wide or less they go two per row.
- **Code.**
  - `fxapp/components.py`: `tiles(..., columns=4)` fixes the column count; without it, tiles fit the width
    as before (the other pages are unchanged).
  - `fxapp/assets/style.css`: `.tiles-4`, and its two-column rule in the narrow-window block.
  - `fxapp/pages/home.py` uses it.
- **Effect on results.** None.
- **How it was checked.** In headless Edge at 1440 and 1000px wide: 8 tiles in 2 rows of 4, no text
  overflow, no JavaScript errors; at 560px, 4 rows of 2. The exe rebuilt.

### 34. Real interest rates: each central bank's policy rate, day by day

- **Why.** Austin: "Real interest rates for Carry, both historic timeseries and forward projection
  of the current rate held constant." Asked which projection he meant, he settled on history
  only ("we just need historic data"). He chose central bank policy rates over overnight market
  rates, and chose that idle cash earn the USD rate's history instead of a constant setting.
- **The data.** `ratesdata/policy_rates.csv`, in the repository (public data, 661 rows): one row
  per change, with the currency, the date it took effect and the new rate in % a year.
  - It covers USD, EUR, GBP, JPY, CHF, AUD, NZD, CAD, SEK and NOK from 2000-01-01 (the rate in
    effect that day) to the latest decision as fetched on 1 Dec 2026 (SEK, 11 Nov 2026). The
    extra four currencies mean a new pair's file works with no further step.
  - The rates (`fxsim.rates.SOURCES`): the Fed's federal funds target range, midpoint; the ECB's
    deposit facility rate; Bank Rate; the BoJ's short-term policy rate (−0.10% to 20 Mar 2024),
    then its overnight call rate target (0–0.1% as 0.05%); the SNB policy rate; the RBA cash rate
    target; the RBNZ official cash rate; the BoC overnight target; the Riksbank and Norges Bank
    policy rates.
  - Sources: the BIS central bank policy rates (daily, dataset WS_CBPOL) for all but EUR, and the
    ECB Data Portal's deposit facility rate for EUR. The BIS euro series is the main refinancing
    rate until 17 Sep 2024 and the deposit rate after. From 2019 until that switch the
    refinancing rate ran 0.50 points above the deposit rate, so its 2023 euro rates, the
    estimation year, would be half a point too high. The deposit rate is what overnight euro money
    earned throughout (it was −0.50% until July 2022, when the refinancing rate was 0%), and it is
    the rate the old EUR placeholder (2.00%) stood for.
  - `python tools/fetch_rates.py` rebuilds the file. Only that tool goes online; a run reads the
    file. The exe bundles it, and a `ratesdata` folder next to the exe replaces it, as
    `currencydata_raw` does for the candles.
- **The rule.** A rate holds from 00:00 UTC on the day it took effect until the next change. On
  the bar clock each bar has the rate in effect when it opens. Carry and cash for the time since
  the previous bar accrue at the previous bar's rate, so a weekend accrues at Friday's rate.
  Before a currency's first row its first rate applies. A currency the file doesn't list counts
  as 0%, and the Data page says so. History only: after the last change the rate simply stays.
- **Where the rates are used.**
  - **Carry**, in the engine and in the portfolio: each hour at that hour's gap between the
    pair's two rates (was one constant gap per pair).
  - **The Carry strategy.** The gap at each bar sets its side and whether it clears the
    0.5-point minimum, so a pair can start or stop trading, or turn around, when a central bank
    moves. With the placeholders, GBP/USD and AUD/USD never traded and every other pair kept one
    side.
  - **Idle cash** earns the USD rate. The Settings box for a cash rate (4%) is gone.
  - **The estimates' cash hurdle.** Each trade's return, less 1 ÷ the leverage cap × what a
    dollar of cash earned at the USD rate while that trade was open. It was the cash rate × the
    average hours held ÷ 8,766; with a constant rate the two are the same.
  - **Sharpe and Sortino** measure above the USD rate's time-weighted average over the same hours:
    4.92% over the simulation, 5.07% over the estimation period, 0.77% over the tuning period, and
    each tuning window or fold its own.
- **Code.**
  - New `fxsim/rates.py`: the file's path, `SOURCES`, `load_changes`, `on_clock` (each currency's
    rate at each bar), `policy_rates(market)`, `cash_rate`, `accrued` and `mean_rate`.
  - `fxsim/engine.py`: `carry_diff_pct` is one value per bar (a constant still works).
    `fxsim/strategies/base.py`: `carry_diff` returns the gap bar by bar.
    `fxsim/strategies/carry.py`: the side and the minimum per bar.
  - `fxsim/portfolio.py`: carry per asset per bar; interest at the USD rate; `simulate` no
    longer takes `cash_rate`.
  - `fxsim/estimation.py`: `cash_while_open(trades, cash, dt)`; `estimate_asset` takes each
    trade's cash in place of a rate. `HOURS_PER_CALENDAR_YEAR` is gone.
  - `fxsim/tuning.py`: each window, fold and full-period score above that stretch's cash;
    `tune` returns `oos_score`, the stitched out-of-sample score.
  - `fxsim/pipeline.py`: `TuningSettings` and `PortfolioSettings` lose `cash_rate`,
    `PipelineConfig` loses `rates`, `estimate_stage` loses `cash_rate`, and `run_pipeline` takes
    `rates=` (the history by default; constants for a what-if). `fxsim/config.py`:
    `PLACEHOLDER_RATES` is gone.
  - The app: `compute.py` loads the rates with the candles and keeps each period's average cash
    rate; `paths.py` finds the file; `settings.py` drops `rates` and `cash_pct` (saved settings
    that still have them are read without them). Settings shows a note in place of the rate and
    cash boxes. The Data page has a new card: each currency's policy rate over the data, day by
    day, with its central bank, the rate used, the source, the changes inside the data's span,
    the low and high, and the latest in the file. Home's Sharpe tile says the cash rate it is
    measured above, and the idle-cash line follows the USD rate. About, the diagram, the
    Estimation text and the ƒx formulas (Sharpe, Sortino, and the three estimate formulas, now
    with each trade's cash $c_i$) say the same. Unused `.rates` styles removed.
    `FXPortfolio.spec` bundles `ratesdata/`.
- **Effect on results.** The default run:

  | | Placeholder rates, cash 4% | Policy rates |
  |---|---|---|
  | Final equity | $99,696.20 (−0.30%) | **$127,895.91 (+27.90%)** |
  | Sharpe | −0.26 | 0.77 |
  | Max drawdown | 19.56% | 11.18% |
  | Trades / fills | 317 / 975 | 242 / 607 |
  | Costs | $15,208.72 | $14,144.17 |
  | Carry / interest | $5,958.97 / $1,348.66 | $7,705.79 / $2,423.70 |
  | Blind book | $91,153.61 | $121,870.05 |
  | Strategy–pairs sending signals | 3 of 20 | 2 of 20: SMA x MACD and Carry on USD/JPY |

  - **Most of the change is one strategy–pair dropping out.** Carry on EUR/USD's 2023 estimate
    went from +0.68 bp a trade to −0.45 bp. After costs it earns 2.08 bp, not 2.65: from 8 February
    2023 the real EUR–USD gap (−2.125 points then, narrowing to −1.375 by late September) was
    smaller than the placeholder's −2.33. Its cash hurdle rose from 1.97 bp to 2.53 bp, at 2023's 5.07% instead of
    4%. In the simulation it had lost $18,319.64, so without it the portfolio is only USD/JPY.
  - Forcing it back in, with the real rates, ends at $102,109.79. So about $25,800 of the $28,200
    gain is Carry on EUR/USD dropping out, and about $2,400 is the real carry and cash on the same
    trades. With the real carry but cash kept at 4%, it still qualifies and the run ends at
    $106,831.23.
  - **The flip is small against the noise.** That estimate's standard error is 9.2 bp, so a
    1.1 bp move across zero is well inside it. The +27.90% rests on one strategy–pair being just
    below the line. Recorded as `OPEN_ITEMS.md` P15.
  - Carry on USD/JPY: +6.78 bp (was +5.92), $21,450.15 in the simulation (was $15,612.99). SMA x
    MACD on USD/JPY: +0.75 bp, $4,022.07. Tuning picks the same parameters as before for all four
    strategies.
  - Rebalancing: 2 hours now has the best Sharpe (0.83, $129,675.80); the default 4 hours gives
    0.77. Highest expected return ends at $129,636.70.
- **How it was checked.**
  - **Nothing else moved.** The committed code with the placeholder rates and cash at 4.33% (the
    USD placeholder) against the new code with the same constants, given as numbers and as
    per-bar arrays: the same 317 trades, 981 fills, carry, interest, interval sweep and
    optimizer steps. Equity agrees within $0.00000002 over 9,323 hours, which is float rounding
    from taking the cash hurdle per trade.
  - **82 rate checks** (`rates_checks.py`, in the scratch folder):
    - the file: its columns, every currency, increasing dates, every row a change, and a 2000-01-01 start;
    - 12 published decisions;
    - the step at midnight: USD 5.375% at 23:00 on 18 Sep 2024, 4.875% at 00:00 on the 19th;
    - engine carry on a flat price, long and short across five rate changes: equal to the
      notional × the exact integral of the gap, to 1e-9;
    - cash while a trade is open, and the average cash rate, against the integral of the USD rate;
    - an account holding nothing compounds at the USD rate, within 2e-5 of continuous compounding;
    - on all five pairs, the Carry signal is flat while the gap is under 0.5 and otherwise holds the higher-rate side.
  - **The formula recheck** recomputed every metric from the ƒx formulas, reading the USD rate
    from the file by its own lookup: 1,363 comparisons, none failed. That covers:
    - the cash rate over each period;
    - all 60 strategy runs' Sharpe and Sortino;
    - all 20 estimates (μ and δ, with each trade's $c_i$);
    - every tuning window, fold, full-period and stitched score.
  - **In the browser:**
    - the HTTP checks;
    - 246 ƒx overlays;
    - the chart, colour, side, Optimizer and finalize checks.

    Tests that pinned the old run's figures were updated to the new ones, each checked first
    against an engine-level run. The Data page's new card and the Settings note were looked at in
    both themes. The rebuilt exe passed the same checks.

### 35. Period warning, a "changed" marker, table filters and CSV, chart clicks, section links, two new charts

- **Why.** Austin: "P15, P14, P11 are not problems, dismiss them · fix P12 (UI #1) · do UI #2 #5 #6 #7 #10", from the
  list of UI improvements pitched after entry 34.
- **Dismissed.** P11 (the header scrolls away), P14 (Carry's trend filter flickers) and P15 (which strategy–pairs get
  money rests on estimates inside their noise) move to OPEN_ITEMS' Resolved section, kept for the record. HANDBACK no
  longer lists P15.
- **Overlapping periods are flagged (P12, UI #1).**
  - The rule (`fxapp/settings.py`, `period_problems`): any two of the tuning, estimation and simulation periods
    sharing days, or a simulation that comes before the tuning or estimation period. Bad dates and a period that ends
    before it starts are flagged too. An estimation period before the tuning period is not flagged: both still come
    before the simulation, so it stays out of sample.
  - Settings warns under the dates as you type: "Not out of sample. The estimation and simulation periods share
    2024-01-01 to 2024-03-31. A run with these dates works, but its results won't be out of sample."
  - Every results page warns, under its title, while the run on screen has such periods: "This run is not out of
    sample …", with a link to Settings. The Data, Studies, Settings and About pages don't.
  - Code: `settings.period_problems`; `components.period_warning`; `app.render` adds the warning; a callback on the
    six date boxes in `pages/settings_page.py`; `.callout.warn` in `assets/style.css`.
- **"Changed: not run yet" (UI #2).** Beside the Run button while the form differs from the run on screen, with a
  ring on the button. It compares the settings the Run button would start with the active ones, normalized and keyed
  the way runs are cached (`settings.key`), so it shows exactly when pressing Run would start a different run. It goes
  away when a change is undone. `_candidate` in `pages/settings_page.py` now builds the settings for both the Run button
  and the marker.
- **Trades: filters and CSV (UI #5).**
  - The trade list has filters for strategy–pair, side, result (made money or lost it) and exit reason. The orders have
    filters for pair, side and reason. Each table shows its count ("Showing 21 of 242 trades"). Typing in the filter
    row and sorting still work, on top of the filters.
  - Download CSV saves the rows the table shows, after its filters and sort, every page of them. It has the visible
    columns under their headers, in UTF-8 with a byte-order mark so Excel reads the middle dot in "Carry · USD/JPY".
  - In the desktop window, downloads are switched on (`webview.settings["ALLOW_DOWNLOADS"]`, `run_fxapp.py`). pywebview
    6.2.1 cancels them by default. Windows asks where to save, starting in Downloads.
  - Code: `pages/trades.py` (`trip_frame`, `fill_frame`, `filter_trips`, `filter_fills`, the filter and download
    callbacks); the module is registered in `app.py`.
- **Click a trade on a chart to open it in its list (UI #6).**
  - Every trade marker on Home, Optimizer and Strategy trades carries what it shows: a position's signal
    ("asset|k", the Optimizer's every-signal id), or a strategy trade's row (`charts.trade_traces`, customdata
    "<book>::<ref>,<ref>").
  - A click on a marker opens its trades:
    - **Home:** the portfolio's open in the Trades page's trade list (`/trades?signals=…`), with "Show every trade" to
      go back to all of them. The blind book's (shown from the legend) open in the Optimizer's every-signal table.
    - **Optimizer:** its chart lists that marker's signals in the every-signal table, scrolls there, and shows the
      first signal's chart below.
    - **Strategy trades:** its chart lists that marker's trades in the trade list below and scrolls to it.
  - The click has to land on a marker, within 12 pixels. The charts hover a whole day at a time, so Plotly reports a
    click anywhere on the day. A version that used Dash's click data opened trades on a double-click meant to reset the
    zoom, which `check_charts.py` caught. So `assets/chart-picks.js` checks the mouse against the markers' positions
    and passes a hit to a `chart-pick` store, which the pages' callbacks read (`charts.picked`).
  - A trade's signal is found by `compute.trip_signals`: the signal of the same strategy–pair that was open when the
    trade opened.
  - Routing passes the address's query to the Trades and Optimizer pages (`app.QUERY_PAGES`).
- **The Optimizer's section links (UI #7).** A row of links under the page's introduction, to its nine sections (the
  comparison, both books' equity, the gap by cause, by strategy–pair, every signal, what the checks decided, signals
  never held, the rebalance log and the frontier). `components.section_nav`; `card()` takes an `id`.
- **No second copy of Home's equity curve (UI #10).**
  - Portfolio: **Net P&L by month** in its place. Each month's change in equity, after every cost, with carry and
    interest. On the default run, 10 of 18 months made money; the best was Oct 2024, +$14,812.45, and the worst Sep
    2024, −$4,440.88.
  - Rebalancing: **Each interval against your setting** in place of the nine equity curves. It shows each other
    interval's equity minus your setting's, day by day, so your setting is the orange zero line. Above it, that interval
    was ahead of yours by then.
  - Both point to Home for the equity curve.
- **Effect on results.** None: the app only.
- **How it was checked.**
  - `check_ui35.py` (35 checks, in the browser, with real mouse clicks and downloads), all passed:
    - Home has no warning on the default dates, and a click away from the markers stays on Home.
    - A click on a sale marker opens the Trades page on that marker's two trades, each from a clicked signal. "Show
      every trade" brings back the whole list.
    - The filters: side short gives 78 of 242; made money gives 21. The downloaded CSV has those 21 rows and the
      table's columns, and keeps the middle dot. The orders' reason filter gives 576 of 607, and their CSV matches.
    - The Optimizer: nine section links, each to a section, and the rebalance log link scrolls to it. A chart click
      lists three signals, scrolls to the table, and the chart below is the first of them. "Show every signal" restores
      the table.
    - Strategy trades: a chart click lists the five trades exiting that day and scrolls the list into view.
    - Home: with the portfolio hidden and the blind book shown, a click on the blind book's marker opens the
      Optimizer's table on its signals.
    - Portfolio has 18 monthly bars and no equity curve. Rebalancing has the eight other intervals against your
      setting.
    - Settings: changing capital shows the marker and undoing it hides it. An overlapping date warns as typed and
      putting it back clears it. A run with the simulation starting 2023-07-01 carries the warning on Home and on
      Estimation.
    - No JavaScript errors.
  - **The earlier suites pass:**
    - the 39 HTTP checks;
    - 246 ƒx overlays;
    - the chart, colour, side, Optimizer and finalize checks.

    Three tests changed with the app:
    - The HTTP check's routing calls now send the address's query.
    - Its recolor check reads a bar chart's colour, since Portfolio's first chart is now the monthly bars.
    - The chart check's zoom-reset double-click goes where no marker is, as a reader's would.
  - An exe built from this code passed all of it, the 35 new checks and every earlier suite. It was built in a scratch
    folder because the app in `dist/` was open. Once it was closed, `dist/` was rebuilt, and that exe passed the 35 new
    checks and the 39 HTTP checks.

### 36. Captions that follow the settings

- **Why.** Austin: "make sure any text/captions that depend on variable settings vary with the setting". Every
  caption, note, tile, help text and diagram label was read against the settings it depends on. Most already took
  their numbers from the settings. Six didn't:
  - **Tuning:** the stitched out-of-sample tile said "above zero in N of M windows" whatever the tuning measure. For a
    risk measure (standard deviation, downside deviation, max drawdown, CVaR) every window is above zero, so it now says
    "lower is better" instead.
  - **About's diagram** printed "every 1 hours" at the 1-hour check setting, in the box and in its description. It now
    says "every 1 hour".
  - **Rebalancing's introduction** said "every hour up to every 48 hours" as fixed text. It now names the shortest and
    longest intervals the comparison actually ran.
  - **Portfolio's currency note** said "USD/CAD and USD/JPY earn their profit in CAD or JPY" even when those pairs
    weren't selected. It now names the selected pairs that earn in another currency, or says every pair traded is
    quoted in USD. The $100,000.00 example uses a selected USD/… pair.
  - **Estimation's note** gave Carry's reason ("a rate gap under the carry minimum") for any strategy–pair with no
    trades. It now lists the strategy–pairs that made no trades in the estimation period, each with its own strategy's
    reason, and says nothing when every one traded.
  - **The Optimizer's introduction** pointed to entries between checks on the Trades page even with that switch off. It
    now says they are switched off in Settings.
- **Effect on results.** None.
- **How it was checked.**
  - The pages were rendered for a run with the tuning measure set to max drawdown, checks every hour, entries between
    checks off and only EUR/USD and USD/JPY. Each of the captions above read as described.
  - The conversion note was rendered for four sets of pairs.
  - The HTTP checks, 246 ƒx overlays, the 35 entry-35 checks and the finalize checks passed. The rebuilt exe passed the
    HTTP checks.

### 37. Portfolio's equity chart back; no file paths in what the app says

- **Why.** Austin: "portfolio page still needs an equity chart" and "do not reference any local file paths in
  texts/captions this project is built to be downloaded on a third party PC and presented, wording must be general,
  product must be useable out the box".
- **Portfolio.** The equity curve is back, above Net P&L by month (entry 35 had replaced it). Net P&L by month no
  longer points to Home for the curve.
- **No paths, folders, code files or git references in the app's text.** Every page, caption, note, table header,
  error message and study was read for them. What changed:
  - **Data page:**
    - The subtitle named the candle files' folder on this computer. It now says what the data is.
    - The interest-rate note named the rates file's location and `tools/fetch_rates.py`. It now names the sources, the
      Bank for International Settlements and the European Central Bank. Without rate data it says "No interest-rate
      data was found", not a path.
    - "Not in the file" and "Latest in the file" are now "No rate data" and "Latest decision".
    - "File checks" is now "Data checks", with a "Bars" column. Its note spoke of files in a folder; it now says every
      pair with hourly data is there, and a strategy trades the pairs it was built for.
    - With no data at all, it says "No hourly candle data was found", not the folder searched.
  - **Settings:** the pairs' help no longer names the data folder or `fxsim/strategies`. The interest-rate note says the
    rates are historical data, not that they come from a file.
  - **Studies:**
    - Each study's card no longer shows its file name.
    - The page no longer says how to add a study file.
    - With no studies it says "No studies yet", not a folder.
    - The What Moves FX note no longer says it was converted from an HTML file, and its "US Treasury bond file" is now
      "data".
    - The seasonality study no longer cites a code file and a git commit; it says the models were fitted with an earlier
      version of the project.
  - **A failed run:** the page showed the full Python traceback, with this computer's paths, under "Details". It now
    shows only what went wrong, in plain words, with any path replaced by "(a file)" (`compute._general`). The traceback
    goes to the console, for whoever started the app from a terminal. Unused `.trace` and `.study-file` styles removed.
- **Effect on results.** None.
- **How it was checked.**
  - `check_paths.py` (in the scratch folder) opens all 12 pages and every study in the browser. It searches their visible
    text for drive letters, user folders, AppData, `fxsim`, `fxapp`, `.py`, `.md`, `.csv`, `tools/`, the data folders'
    names, "git", "commit", "Streamlit", "candle file" and "folder". None were found.
  - The failure messages were tested with a Windows path and a Unix path in them, and with plain messages.
  - The 35 entry-35 checks (Portfolio now has both charts), the HTTP checks, the ƒx overlays, and the finalize and chart
    checks passed. The rebuilt exe passed the path check and the HTTP checks.

### 38. The exe build bundles only the data the app reads

- **Why.** Neel's work (pulled as is, up to f171b74) reads 5-minute, extra and macro data, and the build copied the
  whole `currencydata_raw` folder, now 1.6 GB with raw downloads the app never reads. Austin: "1 min data unneeded".
- **FXPortfolio.spec.**
  - Bundles the hourly pair files (`PAIR_1h_*.csv`) and the `5m`, `extra` and `macro` folders when present. Left
    out: `1m_histdata` (608 MB of HistData zips, read only by `tools/fetch_histdata.py`), `unused/`, the research
    cache `1h_from_5m.pkl` and hourly files that aren't pairs (dollar index, Treasury). No app code reads them.
  - statsmodels is no longer excluded: `arch` (the GARCH book) and the pairs scan's cointegration test import it.
  - `fxsim.strategies.research` and `fxsim.strategies.day_open` are listed as hidden imports.
- **Effect on results.** None. The app folder is 1.3 GB, almost all of it the 5-minute files.
- **How it was checked.** The rebuilt exe started on a test port and served Home and the GARCH book page.

### 39. Every strategy on by default; a Strategies menu; money-making names written upwards on Estimation

- **Why.** Neel: set the default to all the strategies enabled, add a Strategies button next to Settings and About to
  select and deselect them, and write the names of the strategies that make money vertically on Estimation.
- **Default.** The `on_by_default` field is gone: `settings.normalize` starts with every registered strategy (SMA, MACD,
  SMA x MACD, Carry, both sharp-move strategies, time-series momentum, the carry-momentum ranking, value and
  day-open bands). The strategy guide, README and the sharp-move docstring say so.
- **Strategies menu** (`fxapp/pages/strategies_page.py`, between Settings and About). One checklist of the strategies
  with their descriptions, All and None buttons, and "Run with these strategies", which keeps every other setting and
  opens the Overview. With nothing ticked it does nothing.
- **Estimation.** The strategy–pairs above zero are named by an upright label above their point instead of text to the
  right, so names of points close together no longer run into each other; the chart is 520 px tall.
- **Run time.** The progress and Settings texts now say a run takes a few minutes the first time each day (the long
  history and the feature store load), then about a minute.
- **FXPortfolio.spec.** Also excludes torch, torchvision, torchaudio, tensorflow, keras, onnxruntime, h5py, tables, botocore, boto3 and sklearn. On a machine that has them installed, optional imports in pandas and scipy pulled them in, and the build was still analysing after 11 minutes. The app uses none of them.
- **Effect on results.** The default run is now $100,000.00 → $82,898.80 (−17.10%), Sharpe −1.44, max drawdown 19.15%,
  273 trades. 13 strategy–pairs get money in the 2023 estimates (was 2), and the new ones lose in the simulation. The
  earlier default (SMA, MACD, SMA x MACD, Carry) is one click away on the Strategies page and still gives +27.90%.
- **How it was checked.** In the app: the menu shows Settings, Strategies, About; all 10 strategies start ticked; None
  and All work; the default run finished with all 10; Estimation shows the 13 names upright. The exe was rebuilt.

### 40. A build script with a clean environment; unused libraries kept out of the exe

- **Why.** Neel: the 1-minute data is removed; get rid of any unused library in the build, and write a build script
  someone else can run. On a machine with many packages (PyTorch, Jupyter, Qiskit and so on) PyInstaller followed
  optional imports in pandas, scipy and plotly into them, and a build ran past 15 minutes.
- **`tools/build_exe.py`.** Makes `.venv-build/` (git-ignored) with only `requirements-build.txt`: the app's packages
  (numpy, pandas, scipy, plotly, dash, pywebview, arch, statsmodels) and PyInstaller. Then runs
  `PyInstaller --noconfirm --clean FXPortfolio.spec` from it and prints the exe's path and the folder's size. Later
  builds reuse the environment; `--fresh` makes it again. It notes missing data folders instead of failing.
- **FXPortfolio.spec.** The excludes list now covers 72 packages the app never imports, grouped: GUI toolkits and
  notebooks, plotting and documents, numerical extras (pyarrow, xarray, numexpr, dask and others), machine learning,
  and cloud and download clients. It guards a build made without the script.
- **1-minute data.** Nothing the app or the exe reads uses it. `tools/fetch_histdata.py` says it can be deleted once
  the 5-minute files exist, and that a rerun downloads it again.
- **Effect on results.** None.
- **How it was checked.** Not built (left for whoever builds). The app was imported and started with all 72 excluded
  modules blocked from loading: the data loaded, charts rendered, the GARCH fit and the cointegration test ran, and
  none of the excluded modules was loaded. The script compiles and the spec parses.

### 41. One way to build the exe

- **Why.** Neel's 2dec1fc added `tools/build_exe.py`, which builds in a separate virtual environment (`.venv-build/`)
  with a fresh install of every package. The exclude list his commit added to `FXPortfolio.spec` is what keeps
  optional packages out of the app, so the script only added a slow second setup. Austin: "build it as normal".
- **Removed.** `tools/build_exe.py`, its `.venv-build/` line in `.gitignore`, and its mentions in the spec's comments
  and the README. The README's build steps are `pip install -r requirements-build.txt`, then
  `python -m PyInstaller --noconfirm FXPortfolio.spec`.
- **Effect on results.** None.
- **How it was checked.** A plain PyInstaller build: 1,150 MB (918 MB of it data), with no pyarrow, Pillow or lxml.
  On a test port, all 20 pages loaded, and the GARCH book on 15-minute bars, Signals and Pairs filled in.

### 42. Improvements built in, one place to pick strategies, ten steps on one line, 5-minute data from 2015

- **Why.** Neel: trim the nine 5-minute files to 1 Jan 2015 – 1 Nov 2026; drop the "Each strategy" part of Settings now
  that the Strategies menu exists; remove the Improvements page and keep improvements 1, 3, 4, 5, 6, 7, 9 and 12 always
  on, scrapping the rest; ten numbered tabs on one line.
- **5-minute data (local only).** Each file is now `PAIR_5m_2015-01-01_to_2026-11-01_UTC.csv` (about 873,000 bars;
  USD/HKD 831,000). Code that started earlier moved: the pairs book from 2016 (`fxsim/research_data.py`,
  `fxapp/pages/pairs.py`), the whole-history cointegration scan from 2015, the signal model's first out-of-sample year
  to 2017 (`fxsim/signal_model.py`), and the texts that said 2000 or 2008.
- **Kept, always on.** (1) Carry goes flat while the pair's 20-day realized volatility is above the 80th percentile of
  its past year: now part of the carry strategy's signal (`fxsim/strategies/carry.py`). (3–6) The GARCH book's
  Student-t errors, monthly refit, DCC correlations and shrunk mean forecasts are `GarchSettings`' defaults. (7) The
  GARCH book takes each pair's side from the strategy portfolio and only sizes it. (9) The portfolio checks for
  rebalancing on the first bar after every US CPI release. (12) The validation report is at the end of the Tuning page.
- **Scrapped.** (2) Cost-aware rebalancing (the 10% minimum resize and the GARCH book's half-way moves, `partial`),
  (8) avoiding the rollover hours (and the GARCH check-hour option), (10) the model-agreement filter and (11) the
  volume-regime filter. `fxsim/improve.py`, `Execution.tweaks`, the `improve` setting, `fxapp/pages/improvements.py`,
  `compute.variants`, the `viv_pct` frame attribute and the per-strategy `exec_of` option of the stress test are gone.
- **Settings.** The "Each strategy" cards (on/off, own pairs, own stops, own tuning objective, parameter set) are gone,
  with `by_strategy`, `STRATEGY_FIELDS` and `settings.own()`. Every strategy uses the general pairs, stops and objective.
  Settings' Run keeps the strategies picked on the Strategies menu and the parameter sets picked on Tuning; the Pairs
  help links to the Strategies page.
- **Tabs.** Overview and the ten numbered steps (Data, Tuning, Strategy trades, Estimation, Optimizer, Portfolio,
  Rebalancing, GARCH book, Stress test, Trades) share one line; Signals, Pairs, News, Architecture and Studies sit on a
  thinner line below. On a narrow window the steps' line scrolls sideways instead of wrapping.
- **Fixed on the way.** The Studies page's EUR/USD candle chart failed when the long history or the model's bias was
  attached to the hourly frames (pandas can't compare Series held in `DataFrame.attrs` when it aggregates); the chart now
  works on a copy without them.
- **Effect on results.** Default run (all ten strategies): $100,000.00 → $84,564.12 (−15.44%), Sharpe −1.35, max
  drawdown 17.39%, 265 trades (was −17.10%, 273 trades). The four original strategies (SMA, MACD, SMA x MACD, Carry):
  $128,806.34 (+28.81%), Sharpe 0.83, max drawdown 11.25%, 230 trades (was +27.90%; +30.59% with only the CPI check).
  The GARCH book on the default run (30% band, 0.6% a day, hourly bars): −1.18%, Sharpe −1.04, since it now follows the
  strategy portfolio's side. Signal model: right 50.8% of the time on days with a view, out of sample 2017 on (was
  51.5% from 2008). Pairs book: +0.63% a year, Sharpe 0.26, t 1.01, 834 trades over 20 spreads, 17 flagged.
- **How it was checked.** In the app: Strategies → None, then SMA, Carry and time-series momentum → run used exactly
  those three; Settings (opened from its menu) showed no strategy section, a changed trailing stop marked the form as
  changed, and its run kept the three strategies with the new stop (About said 2% on every trade); a Tuning pick reran
  with "your choice" and kept both; the Strategies page still showed the three ticked. Every page loaded without an
  error; the GARCH book filled in with the improvements on; Signals and Pairs rebuilt on the 2015 files. pyflakes is
  clean apart from the registration import. The exe was rebuilt and run on a test port.

### 43. Nine pairs everywhere, pairs trading as a strategy, fast × slow × K surfaces

- **Why.** Neel: the Pairs tab is a strategy, so move it to Strategy trades; have all nine currency pairs in the
  Settings list and every strategy trade them, uniformly on every tab; on Tuning, model fast vs slow vs k (k-fold) as
  a dynamic 3-D surface for each strategy. His choices: a real strategy only (no separate spread page); hourly bars
  from the 5-minute files for all nine; fetch rate proxies for HKD and SGD; fast × slow → score with a K slider.
- **Data.** The hourly candles are now built from the 5-minute files (`fxsim.data.from_five_minutes`: first open,
  highest high, lowest low, last close, summed volume per hour), so all nine pairs share one source from 1 Jan 2015
  to 1 Nov 2026: about 72,800 hours each, 71,631 after alignment. A pair with only a 1-hour file still loads from it.
  Checked against the provided hourly files: median difference 0 pips, same timestamps. The disk cache now also keys
  on the 5-minute files.
- **Rates.** HKD added (the HKMA base rate, from the BIS; 144 changes). Singapore has no policy rate, and no SORA
  series could be fetched (FRED has none, the MAS API is retired, the IMF has no SGP series), so SGD takes the USD rate
  for now (`fxsim.rates.PROXIES`; the Data page shows "USD rate" as its source). With 0% it would have shown USD/SGD
  carrying the whole USD rate.
- **Every strategy trades all nine** (`fxsim.strategies.base.PAIRS`). The sharp-move study ran on USD/CHF (picked on
  2003–2012, checked on 2013–2019) and USD/HKD, USD/SGD (from 2008-09) on their full HistData history, each pair on its
  own clock (`research/sharp_moves/study.py FOLDER PAIR ...`); the original six picks are unchanged. USD/HKD had no
  setting with 30 trades (the peg), so it takes the mildest setting tried and seldom trades. The research strategies'
  ranking now takes the top and bottom 40% of the nine. Pair and currency colours cover nine (the ninth takes the
  secondary ink).
- **Pairs trading is a strategy** (`fxsim/strategies/pairs.py`, on the Strategies menu, tuned, estimated and sized
  like the rest). Each calendar quarter every two of the nine pairs are tested for cointegration on the previous 12
  months of daily log closes; the qualifying spreads trade for the quarter by `fxsim.pairs_trading.trade_spread`, and
  each spread's legs (+1/(1+|β|) of A, −β/(1+|β|) of B) are netted per pair: the pair holds the sign, and a leg under
  0.2 of a unit is not traded. Grid: entry z 1.0, 1.25, 1.5 × stop z 2 or 3. The quarter's scan is cached, so after
  the first parameter set (about 40 s) each takes about a second. `trade_spread` now records a spread still open at
  the window's end. The Pairs page is gone; the currency-level book still feeds the model's cointegration pressure.
- **Tuning surfaces.** Under the strategy cards, one 3-D surface per strategy with a fast and a slow length (SMA,
  MACD, SMA x MACD): the mean test-fold score over a 7 × 7 grid finer than tuning's (each axis from half the smallest
  tuned value to 1.25× the largest, log-spaced; fast ≥ slow left out), the other parameters at the frozen set, one
  frame per K from 2 to 10 folds with play and a slider; the dot is the frozen set (`fxsim.tuning.surface`,
  `compute.surfaces`, kept on disk; a few minutes the first time). Red is below zero, green above.
- **Effect on results.** Default run (all eleven strategies, nine pairs): $100,000.00 → $82,412.54 (−17.59%), Sharpe
  −1.76, max drawdown 27.24%, 1,189 trades (was −15.44%, 265 trades on five pairs). USD/CHF (+$4,490) and USD/JPY
  (+$2,712) made money; EUR/JPY (−$13,921) and AUD/USD (−$5,035) lost most; USD/HKD was not traded. Trend strategies
  score far below zero in tuning once USD/HKD is pooled in: on the peg, costs outweigh the moves.
- **How it was checked.** In the app: the default run on nine pairs; Tuning showed the three surfaces and the K slider
  moved them (2 → 8 folds); Strategy trades listed Pairs trading with trades on seven of the nine pairs; Settings
  listed nine pairs; every page loaded without an error, and the nav no longer has Pairs.

### 44. Signals folded into Data, News a study, Sharp moves first, every study on nine pairs

- **Signals page removed.** Its inflation-by-economy chart (year-on-year CPI, 2015 on) is now on the Data page,
  read straight from the macro files so the page does not wait for the feature store. The feature store and the
  model still build when day-open runs; what only the page showed is gone: the model's hit-rate report
  (`signal_model.evaluate`), the HAR-without-volume and EVZ comparison in `fxsim.volatility.build`, and the build's
  progress messages.
- **About.** The "Not real yet" section is gone.
- **News is a study.** The live engine (top words, words by site, currency mentions, headlines, redrawn every
  minute, with its window picker) sits under a short write-up in Studies; the News tab is gone. The nav's second
  line is Architecture and Studies.
- **Study order:** Sharp moves, Seasonality, Pair rankings, What moves FX, News (`pages/studies.py` ORDER).
- **Every study on nine pairs.** Sharp moves: data re-exported, text and table updated (USD/HKD has no qualifying
  setting). Pair rankings: rerun on all eleven strategies; `rank_pairs.py` now loads the daily history and the
  model's bias first, as the app does, so day-open trades (it had none). Seasonality and What moves FX: tables
  recomputed by the new `research/fx_clock.py`. Seasonality now fits 2015–2023 and checks on 2024 on; move size
  explains 2–7% out of sample; USD/HKD and USD/SGD show an hour-of-day return pattern from the New York close, not a
  tradable one. What moves FX has 54 payrolls releases: the BLS rule puts January 2021's on New Year's Day, and five
  2023 release hours are missing from the 5-minute files (spring 2023 Friday afternoons are patchy on all nine
  pairs).
- **Rebalancing.** "Each interval against your setting" gives each interval its own colour and legend entry
  instead of one faint blue group.

### 45. The missing hours of 2023 rebuilt

- **The gap.** HistData's 2023 files (1-minute, so the 5-minute files built from them too) miss whole hours, mostly
  10–20 UTC from February to July: about a quarter of each pair's hours, different hours on each pair. HistData's own
  status report in each zip lists them as gaps. Since the app keeps only the hours every pair has, February to July
  2023 had 1,449 shared hours against 3,098 in the same months of 2022, and all of 2023 had 4,563 against 6,241. That
  was the estimation year: the estimates behind the optimizer's sizing stood on about 73% of the hours.
- **The fix** (`tools/fill_5m_gaps.py`, run by `tools/fetch_histdata.py` after each rebuild). Each missing hour
  inside the course hourly files' span (July 2020 to June 2025) gets one 5-minute row stamped hh:55 carrying the
  hour's candle, so the app's hourly candle is the course candle. Six pairs read their own course file (USD/CHF's
  copied from the course data set into `currencydata_raw/`); where both sources have an hour they agree (median close
  difference 0 bp). EUR/JPY is built from EUR/USD × USD/JPY: exact open and close; wicks are 0.69 × the root sum of
  squares of the legs' wicks, fitted on 2021–22 (on 2024 the built range averages 15.5 bp against the real 16.3 bp).
  USD/HKD and USD/SGD have no second source: their missing hours carry the previous price (a flat candle; near exact
  for the peg, while USD/SGD's move over a gap lands in the hour after it). 880–918 hours were added per pair, a few
  dozen of them outside 2023. Only rows were added; no existing row changed.
- **Result.** February to July 2023 now has 3,096 shared hours, and every year from 2020 to 2025 has 6,216–6,252.
- **Studies redone on the filled data.** What moves FX now counts 59 payrolls releases (only January 2021 drops
  out); its tables, Seasonality's and the pair rankings were recomputed and their text updated. The sharp-move study
  runs on its own full HistData history and was not rerun.

### 46. Overview's pair bars, a ranked Estimation chart, clearer strategy names, the frontier fixed, Trades reordered

- **Why.** Austin: the Overview's "What each pair contributed" bars bled off the chart and their text ran into the
  y axis; the Estimation chart had overlapping text and poor scaling, and the strategy abbreviations weren't clear;
  "the efficient frontier on optimizer page is all wrong"; and swap the Trades page's two tables. He picked the
  ranked dot plot and clearer short names from the options pitched.
- **Overview.** Each bar's amount and share of the gain now sit in a column right of the plot, level with its bar,
  instead of at the bar's end, where negative bars pushed them into the pair names. The chart grows with the number of
  bars (nine pairs plus interest), and the P&L-over-time chart beside it matches its height.
- **Estimation.** The risk-against-return scatter is replaced by a ranked dot plot: one row per strategy–pair (with
  at least two trades), best first, a dot at its expected return after costs and cash and a ±2 standard-error whisker.
  Every row has its own label, so nothing overlaps. The scale fits the dots and most whiskers; a whisker that runs
  past it is cut at the edge with an arrow. Colour is the strategy (full names in the legend), filled dots get money.
  The ƒx text describes the new chart.
- **Strategy names.** The short names, which also name every asset ("short · PAIR"), are now SMA, MACD, SMA × MACD,
  Carry, Sharp reversal, Sharp follow, TS momentum, Carry-momentum rank, Value, Pairs and Day-open (were SMAxMACD,
  SharpRev, SharpFol, TSMOM, XSRank, DayOpen).
- **Efficient frontier (`fxsim/optimizer.frontier`).** Points the solver failed on fell back to the chosen weights, so
  the line ran out, jumped back to the chosen point and out again. It is now traced the other way: for each expected
  return from zero to the most the caps allow (an exact linear program), the least risk that reaches it (a quadratic
  program with linear constraints). A solution counts when it meets the target and the caps (SLSQP often reports
  "positive directional derivative" at an answer it can't polish further); one that doesn't is left out, and the points
  are sorted by risk. The best-Sharpe mix's own return is one of the targets, so the bend where the leverage cap starts
  to bind is drawn exactly and the chosen point lies on the line. The ƒx text explains the straight part.
- **Trades.** "Orders sent to market" now comes first and the trade list second. A chart click on the Overview, which
  opens the trade list on the trades picked, scrolls down to it.
- **Effect on results.** None: display only (the frontier is drawn, not used for trading).
- **How it was checked.** On the default run (all 11 strategies), the Overview, Estimation, Optimizer and Trades pages
  build; the frontier has 17 points in order of risk and reward, with the chosen point (0.8083% risk, 0.1332% reward)
  on it; on that rebalance's five signals the old code had three points fall back to the chosen point. The exe was
  rebuilt (714 MB) but, at Austin's request to keep testing short, not opened.

### 47. Hourly candles only, every gap drawn in, one day boundary (the New York close), lookbacks in calendar months

- **Why.** Austin: "fix the month count and align the day boundaries, clean the dataset to compress it to 1 hour
  candles, this level of granularity is unneeded and the highest time resolution we need anywhere is only one hour".
  He picked the New York close as the one day boundary, asked for "a straight line in price between the gaps" where
  no other data exists, for every gap that real data can fill to be filled from it, and for everything the app doesn't
  need to be deleted, with the drawn-in data noted on the Data page.
- **The data (`currencydata_raw/`, 52 MB, was about 540 MB).** One hourly file per pair, 1 Jan 2015 to 1 Nov 2026,
  nine pairs (`tools/build_hourly.py`), plus the files the app reads in `extra/` (daily VIX, the six pairs' daily CME
  futures volume) and `macro/` (CPI). Deleted: the 5-minute files, the course's hourly files (their candles are now
  inside the new files; the originals stay in the course's data set), the sharp-move study's cache, `unused/`, the
  dollar-index and Treasury files, and the `extra/` files nothing reads (EVZ, renminbi, HKD and SGD rates, hourly and
  5-minute futures and VIX).
- **Every missing hour drawn in, real data first.** HistData misses whole hours, above all mid-February to July 2023
  between 10:00 and 23:00 UTC (about 26% of those hours, different ones on each pair), and the app keeps only the
  hours every pair has, so February to July 2023, in the estimation year, had kept only 1,449 of 3,099 hours. Now:
  - an hour with any HistData bar in it is a real candle;
  - else the course's own candle (EUR/USD 880 hours, GBP/USD 895, AUD/USD 898, USD/CAD 893, USD/JPY 908);
  - else, for EUR/JPY, the candle made from EUR/USD and USD/JPY (932 hours);
  - else a straight line in price from the last close before the gap to the first open after it: USD/CHF 904
    hours, USD/HKD 1,044, USD/SGD 919 (no other source here) and 6 to 19 hours on the course pairs outside the course
    files' span. 98-99% of gaps are 1 to 3 hours; the longest, 21 to 23 hours, is Good Friday 2023, when HistData has
    no trades in any pair.
  The grid now keeps all 3,099 hours of February to July 2023 (73,715 hours in all, was 71,631). Each file's `source`
  column records where every candle came from, and the Data page's "Data checks" table counts them per pair with a
  note on how they were drawn in. Neel's README says his fill also had a course USD/CHF file; with it in
  `currencydata_raw/course/`, a rebuild fills USD/CHF from real candles instead of a line.
- **Loader.** `fxsim/data.py` reads the hourly files only; `tools/build_hourly.py` (which `tools/fetch_histdata.py`
  now runs) replaces `tools/fill_5m_gaps.py`. `tools/fetch_extra.py` fetches only what the app reads.
- **One day boundary, the New York close (`fxsim/tradingday.py`).** A trading day runs from 5 pm New York to 5 pm New
  York (21:00 UTC in summer, 22:00 in winter), named by the date of the close that ends it, so Sunday evening belongs
  to Monday and there are no weekend stub days. It is now used by:
  - the long history (`fxsim/history.py`, now from the hourly files): daily closes and daily realized variance (from
    hourly returns, as nothing finer is kept);
  - the research strategies (daily closes, and a month's decision trading from the next day);
  - the daily model and the day-open strategy, which opens at the New York close and closes an hour before the next
    (was 00:00 to 23:00 UTC), and so is never held through the rollover;
  - the sharp-move bars and the GARCH book's 2- and 4-hour bars, which never straddle the close (were counted from
    22:00 UTC and from midnight UTC), and the GARCH book's daily check, on each trading day's first bar (was 21:00
    UTC all year);
  - the pairs-trading formation data and its spread pressure, the stress test's worst day, and the Data page's and
    the Sharp moves study's daily closes and candles.
  The rebalance clock (every 4 hours from midnight UTC) and the policy rates' dates are unchanged: they are clock and
  calendar times, not days. CME futures volume, dated by a trade date that ends at 5 pm New York, now lines up exactly.
- **Month count.** The research strategies counted 21 daily rows as a month, but Sunday sessions made about 308 rows
  a year, so "12 months" was about 9.8 and value's "5 years" about 4. Lookbacks are now calendar months: each day
  compares with the last close on or before the same date that many months earlier (`research.ago`).
- **GARCH book.** 15- and 30-minute bars are gone (nothing finer than an hour is kept); 1, 2 and 4 hours remain.
- **Rebuilding.** With no 5-minute files or 1-minute zips left, `tools/build_hourly.py` redraws from its own hourly
  files: it keeps every real candle (HistData's and the course's) and draws the rest again, reproducing the current
  files exactly; a course file added to `currencydata_raw/course/` then fills more.
- **Effect on results.** The default run (every strategy on, nine pairs) was already losing before this change:
  $83,293.24 (−16.71%, Sharpe −1.70) on the data as it was, measured with the previous code (its daily realized
  variance from hourly instead of 5-minute returns, since the 5-minute files are gone). The day boundary and month
  changes on that same data give $80,912.33 (−19.09%); with the gaps drawn in, $78,950.98 (−21.05%, Sharpe −1.88,
  max drawdown 26.24%, 1,483 trades). The GARCH book: −8.99% (1 h), −8.53% (2 h), −7.78% (4 h).
- **How it was checked.** The staged files: no impossible candles or repeated hours, and the shared grid keeps all
  3,099 hours of February to July 2023. A full default run, every strategy trading in the simulation, the feature
  store and model, the GARCH book at 1, 2 and 4 hours, and the Overview, Data, Estimation, Optimizer, Trades, Tuning,
  Strategy trades and GARCH pages built from it. The redraw path reproduces the files byte for byte.

### 48. The book at the moment of a shock, a one-box Outputs layer, and a Further directions tab on margin interest

- **Why.** Austin: "stress test tab should show a pie chart of portfolio position at the time of stress, one frozen
  instance not a playable chart"; on the Architecture picture, "have the outputs listed just be the dash app"; and "Add
  a further directions tab next to studies that talks about the concept of adding margin interest and how that would
  effect the strategies, do not implement margin interest".
- **Stress test.** A still ring, "Positions when the shock hits": each pair's position as % of equity, long or short,
  as the actual run held it on the last bar before the shock (the shock date picked, when no shock is set), with what
  was not invested when the book held less than its equity. No frames or slider.
- **Architecture.** The picture's Outputs layer is one box, the Dash app, and the layer table says the same. Redrawn
  with the data layer as it now is (hourly candles from 2015, missing hours drawn in, days ending at the New York close;
  no 5-minute files, EVZ or renminbi) and the first finding at the current default run (−21.1%, Sharpe −1.88).
- **Further directions** (a tab after Studies). Margin interest, written up but not built:
  - what the simulation assumes now (carry at the policy-rate gap, idle cash at the USD rate, leverage free beyond
    that gap);
  - what margin interest would add (a charge on the borrowed part of the book, or a markup on the overnight rollover,
    growing with the time held, paid on longs and shorts alike);
  - how it would change the strategies (hardest on the longest holds; Carry hit twice, through its own rate gap; fewer
    strategy–pairs passing the estimates; the book below the leverage cap more often; Day-open bands, closed before
    5 pm New York, paying no overnight markup);
  - a table from the active run: each strategy's trades, hours held per trade and expected return per trade, against
    what margin interest at 1% and 5% a year would take from a trade held that long;
  - what building it would take.
  Nothing in the simulation changes.
- **Effect on results.** None.
- **How it was checked.** On the default run: the Stress test result with no shock and with a scenario, the Further
  directions page directly and through the router, and the cost table (e.g. Value holds about 837 hours a trade: 47.7
  bp at 5% a year; Day-open bands 21 hours: 1.2 bp). The redrawn picture was looked at.

### 49. Rebalancing in symbols on About; the Architecture tab merged into About

- **Why.** Austin: "write in a bit mathematically oriented way about how the rebalancing works and put it in about,
  then merge the architecture tab into the about tab smartly, keep in mind wording choices and findings should be
  independent of settings which may change P&L outcomes".
- **About, "Rebalancing, in symbols".** When a check acts; what it weighs (each open signal's μ, σ, downside deviation
  and currency exposures); the reward R(w) = Σ wᵢμᵢ, the risk S(w) = √Σ wᵢ²σᵢ² and the limits Σ wᵢ ≤ L,
  |Σ E_c,i wᵢ| ≤ X; each objective's solution (best Sharpe xᵢ = μᵢ/σᵢ² scaled by k = min(L/Σxᵢ, X/max|Ex|), best
  Sortino with dᵢ, highest return as a linear program, the risk-capped and reward-floor programs with the resizing cost);
  the minimum-trade rule |wᵢV − nᵢ| < mV and the net order per pair; and entries between checks. Drawn with MathJax.
  The symbols stand for the current settings, whose values are shown beside them; nothing quotes a result.
- **About, "The project at a glance".** The Architecture tab's picture and layer table, as the page's second section;
  the tab is gone (its old address opens the Overview).
- **The picture.** Its side panel, "Headline findings", quoted one run's results (return, Sharpe, hit rates) that
  change with the settings; it is now "How it works": six statements about how the system is built (periods that
  never overlap, models fitted on the past only, only positive estimates trade, sizing within the caps, costs and
  carry, stress tests).
- **Effect on results.** None.
- **How it was checked.** About renders with the picture and the formulas, the tabs list no Architecture, and the old
  address falls back to the Overview; the redrawn picture was looked at.
