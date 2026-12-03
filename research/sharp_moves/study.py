"""Which bar length suits each pair for the sharp-move reversal (fxsim/strategies/sharp_moves.py)?

Longer bars hide small moves: fewer trades, each moving more, so costs take a smaller share. This runs the strategy's
own rules through the project's engine (next-open fills, costs, carry, trailing stop) on hourly bars built from the
5-minute HistData files, for every bar length, threshold and stop below. The stop is tuned per pair here because the
app tunes one set per strategy, shared by its pairs.

Both sides of the same signals are tested: "reversal" (fade the sharp move once its peak is confirmed) and
"follow" (the mirror: buy the dip of a sharp rise, sell the bounce of a sharp fall).

Periods: pick on 2003-2012, check on 2013-2019. The app's periods (2020-07 on) are not used to pick anything; the
picked setting is also shown on 2020 to Nov 2026 as a last out-of-sample look.
Pick: per pair, the bar length with the best median Sharpe over its thresholds (a region, not one lucky cell), then
the best thresholds and stop at that length. Settings with under 30 trades in 2003-2012 are skipped.

Run:  python research/sharp_moves/study.py      (writes research/sharp_moves/results/)
      python research/sharp_moves/study.py FOLDER PAIR ...   (only these pairs, from full-length 5-minute files in
      FOLDER; their rows replace theirs in grid.csv and the picks are made again over every pair)
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from fxsim.data import align, build_market  # noqa: E402
from fxsim.engine import run_backtest  # noqa: E402
from fxsim.rates import policy_rates  # noqa: E402
from fxsim.strategies.base import carry_diff  # noqa: E402
from fxsim.strategies.sharp_moves import signal  # noqa: E402

FIVE_MIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "currencydata_raw" / "5m"
OUT = Path(__file__).resolve().parent / "results"
# each group on its own clock, so a pair with a shorter history (HKD, SGD from 2008) does not shorten the others'
GROUPS = (("EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY", "EURJPY"), ("USDCHF",), ("USDHKD",), ("USDSGD",))
PAIRS = [p for g in GROUPS for p in g]
RUN = sys.argv[2:] or PAIRS
HOURS = (1, 2, 4, 6, 8, 12, 16, 24, 36, 48, 72, 96)
REV = (0.5, 1.0, 1.5, 2.0, 3.0)
SHARP = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0)   # down to 1%: milder moves than the first run (2-8%)
STOPS = (1.5, 2.0, 3.0, 4.0, 6.0)        # trailing stop-loss, %
PERIODS = {"pick": ("2003-01-01", "2012-12-31"), "check": ("2013-01-01", "2019-12-31"),
           "after": ("2020-01-01", "2026-11-30")}
MIN_TRADES = 30


def group_of(pair):
    return next(g for g in GROUPS if pair in g)


def hourly(group):
    # data stays in the git-ignored data folder
    cache = ROOT / "currencydata_raw" / ("1h_from_5m.pkl" if len(group) > 1 else f"1h_from_5m_{group[0]}.pkl")
    if cache.exists():
        return pd.read_pickle(cache)
    frames = {}
    for pair in group:
        df = pd.read_csv(next(FIVE_MIN.glob(f"{pair}_5m_*.csv")), index_col=0, parse_dates=True)
        df.index = df.index.as_unit("ns")
        frames[pair] = df.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                              "volume": "sum"}).dropna()
    frames = align(frames)
    pd.to_pickle(frames, cache)
    return frames


_M = {}


def _init(group):
    frames = hourly(group)
    market = build_market(frames)
    _M[group] = dict(frames=frames, market=market, rates=policy_rates(market),
                     win={k: market.window(*v) for k, v in PERIODS.items()})


def score(res, i0, i1, market):
    ret = res.hourly["ret"]
    daily = ret.groupby(ret.index.normalize()).sum()
    years = (market.index[i1 - 1] - market.index[i0]).days / 365.25
    t = res.trades
    return {"sharpe": daily.mean() / daily.std() * np.sqrt(len(daily) / years) if daily.std() > 0 else 0.0,
            "annual_%": ret.sum() / years * 100,
            "max_dd_%": ((res.hourly["equity"].cummax() - res.hourly["equity"]) / 100_000).max() * 100,
            "trades": len(t), "trades_per_year": len(t) / years,
            "gross_bp_per_trade": t["ret_gross"].mean() * 1e4 if len(t) else np.nan,
            "cost_bp_per_trade": ((t["slippage"] + t["commission"]) / 100_000).mean() * 1e4 if len(t) else np.nan,
            "net_bp_per_trade": t["ret_net"].mean() * 1e4 if len(t) else np.nan,
            "win_%": (t["ret_net"] > 0).mean() * 100 if len(t) else np.nan,
            "avg_hours": t["hours_held"].mean() if len(t) else np.nan,
            "stopped_%": (t["exit_reason"] == "trailing stop").mean() * 100 if len(t) else np.nan}


def job(args):
    pair, hours = args
    group = group_of(pair)
    if group not in _M:
        _init(group)
    frames, market, rates, win = _M[group]["frames"], _M[group]["market"], _M[group]["rates"], _M[group]["win"]
    rows = []
    combos = [(side, rev, sharp) for side in (-1, 1) for rev in REV for sharp in SHARP if sharp > rev]
    for side, rev, sharp in combos:
        sig = signal(frames[pair], hours, rev, sharp, side)
        for stop in STOPS:
            row = {"pair": pair, "side": "reversal" if side < 0 else "follow", "hours": hours, "rev_%": rev,
                   "sharp_%": sharp, "stop_%": stop}
            for name, (i0, i1) in win.items():
                res = run_backtest(market, pair, sig, i0, i1, trail_pct=stop, carry_diff_pct=carry_diff(pair, rates))
                row.update({f"{name}_{k}": v for k, v in score(res, i0, i1, market).items()})
            rows.append(row)
    return rows


def pick(grid):
    ok = grid[grid.pick_trades >= MIN_TRADES]
    by_h = ok.groupby(["side", "pair", "hours"]).agg(median_pick_sharpe=("pick_sharpe", "median"),
                                              median_check_sharpe=("check_sharpe", "median"),
                                              trades_per_year=("pick_trades_per_year", "median"),
                                              gross_bp=("pick_gross_bp_per_trade", "median"),
                                              cost_bp=("pick_cost_bp_per_trade", "median")).reset_index()
    best_h = by_h.loc[by_h.groupby(["side", "pair"]).median_pick_sharpe.idxmax(), ["side", "pair", "hours"]]
    chosen = ok.merge(best_h).sort_values("pick_sharpe").groupby(["side", "pair"]).tail(1)
    chosen = chosen.sort_values(["side", "pair"], key=lambda c: c.map({p: i for i, p in enumerate(PAIRS)})
                                if c.name == "pair" else c, ascending=[False, True])
    return by_h, chosen


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t = time.time()
    for g in {group_of(p) for p in RUN}:
        hourly(g)   # build the caches once, before the workers read them
    print(f"hourly bars ready in {time.time() - t:.0f}s", flush=True)
    jobs = [(p, h) for p in RUN for h in HOURS]
    rows = []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for k, r in enumerate(ex.map(job, jobs), 1):
            rows += r
            if k % 12 == 0:
                print(f"{k}/{len(jobs)} done, {time.time() - t:.0f}s", flush=True)
    grid = pd.DataFrame(rows)
    if RUN != PAIRS and (OUT / "grid.csv").exists():
        old = pd.read_csv(OUT / "grid.csv")
        grid = pd.concat([old[~old.pair.isin(RUN)], grid], ignore_index=True)
    grid.to_csv(OUT / "grid.csv", index=False)
    by_h, chosen = pick(grid)
    by_h.to_csv(OUT / "by_bar_length.csv", index=False)
    chosen.to_csv(OUT / "chosen.csv", index=False)
    pd.set_option("display.width", 250)
    print(chosen[["side", "pair", "hours", "rev_%", "sharp_%", "stop_%", "pick_sharpe", "check_sharpe", "after_sharpe",
                  "pick_trades_per_year", "check_annual_%", "after_annual_%"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
