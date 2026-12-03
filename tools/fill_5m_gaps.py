"""Fill the hours HistData is missing in the 5-minute files (currencydata_raw/5m) from the course's hourly candles.

HistData's 2023 files miss whole hours, mostly 10-20 UTC from February to July 2023 (its own status report in each
zip lists them as gaps): about a quarter of each pair's hours, and different hours on each pair, so the app's
shared grid lost more than half of those months. Where a course hourly file (currencydata_raw/PAIR_1h_*.csv,
July 2020 to June 2025) has an hour the 5-minute file lacks, one 5-minute row stamped hh:55 carries that hour's
open, high, low and close: the app's hourly candle for it is then the course candle and the day's close is right;
the 5-minute path inside the hour stays unknown. Volume is 0, as in every HistData row.

EUR/JPY has no course file, so its hour is built from EUR/USD x USD/JPY: open and close are the products, and each
wick is WICK_SCALE times the root sum of squares of the two legs' wicks (log terms). The scale matches EUR/JPY's
own wicks over 2021-22; on 2024 the built range averages 15.5 bp against the real 16.3 bp.

USD/HKD and USD/SGD have no other source. Their missing hours inside the course files' span, on hours every other
pair has, carry the previous price (a flat candle): for the pegged USD/HKD (a typical hour moves about 0.3 bp) that
is close to exact; for USD/SGD (about 3 bp) the move from one known close to the next is kept, but lands in the hour
after the gap.

    python tools/fill_5m_gaps.py      # tools/fetch_histdata.py runs it after each rebuild; a rerun adds nothing
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent / "currencydata_raw"
FIVE = ROOT / "5m"
CROSSES = {"EURJPY": ("EURUSD", "USDJPY")}
FLAT = ("USDHKD", "USDSGD")   # no second source: their gaps carry the previous price
WICK_SCALE = 0.69


def course(pair: str) -> pd.DataFrame | None:
    files = sorted(ROOT.glob(f"{pair}_1h_*.csv"))
    if not files:
        return None
    c = pd.read_csv(files[-1])
    c.index = pd.to_datetime(c.pop("timestamp"), utc=True)
    return c[~c.index.duplicated()].sort_index()[["open", "high", "low", "close"]]


def cross(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Hourly candles of A x B from the two legs' candles, on the hours both have."""
    a, b = a.align(b, join="inner", axis=0)
    o, c = a["open"] * b["open"], a["close"] * b["close"]
    up = np.hypot(np.log(a["high"] / a[["open", "close"]].max(axis=1)), np.log(b["high"] / b[["open", "close"]].max(axis=1)))
    dn = np.hypot(np.log(a[["open", "close"]].min(axis=1) / a["low"]), np.log(b[["open", "close"]].min(axis=1) / b["low"]))
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * np.exp(WICK_SCALE * up),
                         "low": np.minimum(o, c) * np.exp(-WICK_SCALE * dn), "close": c})


def source(pair: str) -> pd.DataFrame | None:
    if pair in CROSSES:
        legs = [course(p) for p in CROSSES[pair]]
        return cross(*legs) if all(x is not None for x in legs) else None
    return course(pair)


def read5(path: Path) -> pd.DataFrame:
    m5 = pd.read_csv(path, index_col="timestamp")
    m5.index = pd.to_datetime(m5.index, utc=True)
    return m5


def flat(pair: str, m5: pd.DataFrame) -> pd.DataFrame:
    """Flat candles at the previous close for the hours the pair lacks but every filled pair has, inside the course
    files' span."""
    others = [f for f in FIVE.glob("*_5m_*.csv") if f.name[:6] not in FLAT]
    common = None
    for f in others:
        hours = pd.DatetimeIndex(pd.to_datetime(pd.read_csv(f, usecols=["timestamp"])["timestamp"], utc=True)).floor("h").unique()
        common = hours if common is None else common.intersection(hours)
    span = [c.index for c in map(course, ("EURUSD", "USDJPY")) if c is not None]
    if common is None or not span:
        return pd.DataFrame(columns=["open", "high", "low", "close"])
    lo, hi = max(s[0] for s in span), min(s[-1] for s in span)
    want = common[(common >= lo) & (common <= hi)].difference(m5.index.floor("h").unique())
    prev = m5["close"].reindex(m5.index.union(want), method="ffill").reindex(want)   # the last close before each hour
    return pd.DataFrame({k: prev for k in ("open", "high", "low", "close")}).dropna()


def fill(pair: str) -> int:
    """Add the missing hours to the pair's 5-minute file; returns how many were added."""
    files = sorted(FIVE.glob(f"{pair}_5m_*.csv"))
    if not files:
        return 0
    path = files[-1]
    m5 = read5(path)
    src = flat(pair, m5) if pair in FLAT else source(pair)
    if src is None:
        return 0
    new = src.loc[src.index.difference(m5.index.floor("h").unique())]
    new = new[(new.index >= m5.index[0]) & (new.index <= m5.index[-1])]
    if new.empty:
        return 0
    rows = new.round(6).assign(volume=0)
    rows.index = (rows.index + pd.Timedelta(minutes=55)).rename("timestamp")
    pd.concat([m5, rows]).sort_index().to_csv(path)
    return len(rows)


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(f.name[:6] for f in FIVE.glob("*_5m_*.csv"))
    for p in sorted(names, key=lambda n: n in FLAT):   # the flat pairs last: they follow the filled grid
        print(p, fill(p), "hours filled", flush=True)
