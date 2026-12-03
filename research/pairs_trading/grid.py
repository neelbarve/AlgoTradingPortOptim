"""Sensitivity of the pairs book to its thresholds and z-score window (fxsim.pairs_trading); saves results/grid.csv."""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fxsim import pairs_trading as PT  # noqa: E402
from run import OUT, data  # noqa: E402

daily, hourly = data()
rows = []
for entry, stop, window in itertools.product((1.25, 1.5, 2.0), (2.0, 3.0), (480, 1440)):
    if stop <= entry:
        continue
    st = PT.PairsSettings(entry_z=entry, stop_z=stop, window_hours=window)
    res = PT.backtest(hourly, daily, "2010-01-01", "2026-10-31", st)
    d = PT.book_returns(res["returns"]).resample("1D").sum()
    d = d[d.ne(0).cumsum() > 0]
    s = res["summary"]
    rows.append({"entry_z": entry, "stop_z": stop, "window_h": window, "trades": len(res["trades"]),
                 "trips_per_pair_month": s["trips_per_month"].mean(), "ann_pct": 100 * d.mean() * 260,
                 "sharpe": d.mean() / d.std() * np.sqrt(260), "t_stat": d.mean() / d.std() * np.sqrt(len(d)),
                 "cost_share": s["costs_pct"].sum() / max(s["gross_pct"].sum(), 1e-9), "flagged": int((s["flag"] != "").sum())})
    print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(OUT / "grid.csv", index=False)
