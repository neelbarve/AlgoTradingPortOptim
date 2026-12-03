"""Each strategy's pairs ranked by maximum drawdown and by turnover, for the app's Pair rankings study.

Every strategy is tuned the app's default way (tuning period 2020-07 to 2022-12, default costs and stops) and each
of its pairs is then backtested on its own over the years after tuning, 2023-01 to 2025-06, at $100,000 notional.

- Maximum drawdown: the deepest fall of the pair's equity from a peak, as % of the notional. Smaller is better.
- Turnover ratio: notional traded per year / notional (each trade trades its notional twice, in and out). Lower is
  better: fewer fills, so less cost.
- Combined rank: the mean of the two ranks (ties go to the smaller drawdown). Pairs with no trades come last.

Run:  python research/pair_rankings/rank_pairs.py   (about a minute; writes fxapp/studies/pair-rankings-data/)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fxapp import compute  # noqa: E402
from fxsim.pipeline import Execution, TuningSettings, strategy_pairs, tune_stage  # noqa: E402
from fxsim.runner import backtest  # noqa: E402
from fxsim.strategies import STRATEGIES  # noqa: E402

TUNE = ("2020-07-01", "2022-12-31")
TEST = ("2023-01-01", "2025-06-30")
OUT = ROOT / "fxapp" / "studies" / "pair-rankings-data"


def results():
    """(table, drawdowns): one row per strategy-pair with its measures and ranks; each pair's daily drawdown (%)."""
    d = compute.market()
    mk, frames, rates = d["market"], d["frames"], d["rates"]
    compute.history()    # the daily closes the long-lookback strategies read, as in the app
    compute.research()   # the model's daily bias, which day-open follows
    i0, i1 = mk.window(*TEST)
    years = (mk.index[i1 - 1] - mk.index[i0]).days / 365.25
    ex = Execution()
    rows, curves = [], {}
    for key, strat in STRATEGIES.items():
        pairs = strategy_pairs(key, list(frames))
        if not pairs:
            continue
        tuned = tune_stage(mk, frames, key, pairs, rates, TUNE, ex, TuningSettings())
        for pair in pairs:
            params = tuned["frozen"][pair]
            res = backtest(mk, frames, key, pair, params, rates, i0, i1, **ex.kwargs())
            eq, t = res.hourly["equity"], res.trades
            dd = (eq.cummax() - eq) / ex.notional * 100
            curves[f"{key}|{pair}"] = -dd.resample("D").max().dropna()
            rows.append({"key": key, "strategy": strat.name, "pair": pair, "params": strat.label(params),
                         "trades": len(t), "max_dd_%": float(dd.max()),
                         "turnover_x": 2 * len(t) / years,
                         "return_%": float(res.hourly["pnl"].sum() / ex.notional * 100),
                         "cost_%": float((t["slippage"] + t["commission"]).sum() / ex.notional * 100) if len(t) else 0.0,
                         "win_%": float((t["net_pnl"] > 0).mean() * 100) if len(t) else np.nan})
    df = pd.DataFrame(rows)
    out = []
    for _, g in df.groupby("key", sort=False):
        g = g.copy()
        live = g.trades > 0
        g["rank_dd"] = g["max_dd_%"].where(live).rank(method="min")
        g["rank_turnover"] = g["turnover_x"].where(live).rank(method="min")
        g["score"] = (g.rank_dd + g.rank_turnover) / 2
        g = g.sort_values(["score", "max_dd_%"], na_position="last")
        g["rank"] = range(1, len(g) + 1)
        out.append(g)
    return pd.concat(out, ignore_index=True), pd.DataFrame(curves)


def main():
    table, dd = results()
    OUT.mkdir(parents=True, exist_ok=True)
    table.round(4).to_csv(OUT / "rankings.csv", index=False)
    dd.round(3).to_csv(OUT / "drawdowns.csv", index_label="date")
    pd.set_option("display.width", 200)
    print(table[["strategy", "rank", "pair", "max_dd_%", "turnover_x", "trades", "return_%"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
