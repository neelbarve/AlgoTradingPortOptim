"""Cointegration scan and walk-forward pairs trading over the dollar pairs (fxsim.pairs_trading).

    python research/pairs_trading/run.py

Prints the scan over the full history and the book's results; saves results/*.csv (kept out of git with the data).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from fxapp import compute  # noqa: E402
from fxsim import pairs_trading as PT  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"


def data():
    h = compute.history()
    daily = PT.usd_base({p: s for p, s in h["daily"].items() if "USD" in p})
    cny = pd.read_csv(ROOT / "currencydata_raw" / "extra" / "USDCNY_daily_FRED.csv", index_col=0, parse_dates=True)["close"]
    cny.index = cny.index.tz_localize("UTC")
    daily["CNY"] = np.log(cny).reindex(daily.index)
    hourly = PT.usd_base({p: s for p, s in h["h1"].items() if "USD" in p})
    return daily, hourly


def main(start="2010-01-01", end="2026-10-31", **kw):
    daily, hourly = data()
    OUT.mkdir(exist_ok=True)
    full = PT.scan(daily, "2010-01-01", end)
    print("Full-period scan (2010 on), lowest p first:\n", full.head(12).round(4).to_string())
    full.to_csv(OUT / "scan_full.csv", index=False)
    st = PT.PairsSettings(**kw)
    res = PT.backtest(hourly, daily, start, end, st)
    s = res["summary"]
    print("\nPicks per quarter:", len(res["picks"]), "spreads;", res["picks"]["pair"].nunique(), "different pairs")
    print(s.round(3).to_string())
    book = PT.book_returns(res["returns"])
    d = book.resample("1D").sum()
    d = d[d.ne(0).cumsum() > 0]
    ann = d.mean() * 260
    vol = d.std() * np.sqrt(260)
    t = d.mean() / (d.std() / np.sqrt(len(d))) if len(d) > 1 else np.nan
    print(f"\nBook: {100 * d.sum():.1f}% total (simple sum), {100 * ann:.2f}%/yr, vol {100 * vol:.2f}%, Sharpe {ann / vol:.2f}, "
          f"t-stat of the daily mean {t:.2f}, {len(res['trades'])} trades")
    print(res["trades"]["reason"].value_counts().to_string())
    res["trades"].to_csv(OUT / "trades.csv", index=False)
    s.to_csv(OUT / "summary.csv", index=False)
    return res


if __name__ == "__main__":
    main()
