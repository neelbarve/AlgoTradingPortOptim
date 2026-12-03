"""Build the app's hourly candle files (currencydata_raw/PAIR_1h_*_UTC.csv) from HistData's finer bars, and fill
the hours HistData is missing.

    python tools/build_hourly.py           # from currencydata_raw/5m, or else the 1-minute zips in 1m_histdata

The app needs nothing finer than an hour, so only hourly candles are kept. An hour gets a real candle whenever any
finer bar inside it exists (first open, highest high, lowest low, last close). HistData misses whole hours, above all
mid-February to July 2023 between 10:00 and 23:00 UTC (about a quarter of those hours, different ones on each pair),
and the app keeps only the hours every pair has, so each gap is filled, real data first:

1. course   the course's hourly candle for that hour (EUR/USD, GBP/USD, AUD/USD, USD/CAD, USD/JPY; their files cover
            July 2020 to June 2025). The course files are the hourly files without a `source` column, in
            currencydata_raw/course (or, before the first build, at the top of currencydata_raw).
2. cross    EUR/JPY as EUR/USD x USD/JPY from those two pairs' candles for the hour: open and close are the products,
            each wick WICK_SCALE times the root sum of squares of the legs' wicks (matched to EUR/JPY's own, 2021-22).
3. line     what is left (USD/CHF, USD/HKD, USD/SGD, and the few hours outside the course files' span): a straight line
            in price from the last close before the gap to the first open after it; the candle has no wicks.

An hour counts as missing when at least five of the pairs traded it (or the course files have it) and the pair
didn't. Each file's `source` column says where every candle came from ("" for HistData's own); the Data page counts
them. Volume is 0 on filled hours, as in every HistData row.
"""
import io
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent / "currencydata_raw"
CROSSES = {"EURJPY": ("EURUSD", "USDJPY")}
WICK_SCALE = 0.69
MIN_PAIRS = 5
OHLC = ["open", "high", "low", "close"]


def from_five_minutes(path: Path) -> pd.DataFrame:
    """Hourly candles from a 5-minute file; non-positive prices (bad ticks) are dropped, hours with no bar left out."""
    d = pd.read_csv(path, usecols=["timestamp", *OHLC, "volume"])
    d.index = pd.to_datetime(d.pop("timestamp").str[:19], format="%Y-%m-%d %H:%M:%S").dt.tz_localize("UTC")
    return _hourly(d)


def from_minute_zips(paths) -> pd.DataFrame:
    """Hourly candles from HistData's 1-minute zips. Its stamps are New York local time with daylight saving
    (checked against payroll releases); the few stamps in a switch hour are dropped."""
    frames = []
    for z in sorted(paths):
        with zipfile.ZipFile(z) as f:
            name = next(n for n in f.namelist() if n.lower().endswith(".csv"))
            frames.append(pd.read_csv(io.BytesIO(f.read(name)), sep=";", header=None, names=["t", *OHLC, "volume"]))
    d = pd.concat(frames)
    t = pd.to_datetime(d.pop("t"), format="%Y%m%d %H%M%S").dt.tz_localize("America/New_York", ambiguous="NaT",
                                                                         nonexistent="NaT")
    d.index = pd.DatetimeIndex(t).tz_convert("UTC")
    return _hourly(d[d.index.notna()])


def _hourly(d: pd.DataFrame) -> pd.DataFrame:
    d = d.sort_index()
    d = d[~d.index.duplicated(keep="first") & (d[OHLC] > 0).all(axis=1)]
    h = d.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    h = h.dropna(subset=["close"]).astype(float)
    h["source"] = ""
    return h


def course_files(root: Path) -> dict[str, Path]:
    """The course's hourly files: hourly files with no `source` column (this tool's own files have one)."""
    out = {}
    for f in sorted([*root.glob("*_1h_*.csv"), *root.joinpath("course").glob("*_1h_*.csv")]):
        m = re.match(r"^([A-Z]{6})_1h_", f.name)
        if m and "source" not in pd.read_csv(f, nrows=0).columns:
            out[m.group(1)] = f
    return out


def read_course(path: Path) -> pd.DataFrame:
    c = pd.read_csv(path)
    c.index = pd.to_datetime(c.pop("timestamp"), utc=True)
    return c[~c.index.duplicated()].sort_index()[OHLC]


def cross(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Hourly candles of A x B from the two legs' candles, on the hours both have."""
    a, b = a[OHLC].align(b[OHLC], join="inner", axis=0)
    o, c = a["open"] * b["open"], a["close"] * b["close"]
    up = np.hypot(np.log(a["high"] / a[["open", "close"]].max(axis=1)), np.log(b["high"] / b[["open", "close"]].max(axis=1)))
    dn = np.hypot(np.log(a[["open", "close"]].min(axis=1) / a["low"]), np.log(b[["open", "close"]].min(axis=1) / b["low"]))
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * np.exp(WICK_SCALE * up),
                         "low": np.minimum(o, c) * np.exp(-WICK_SCALE * dn), "close": c})


def add(h: pd.DataFrame, rows: pd.DataFrame, source: str) -> pd.DataFrame:
    rows = rows.loc[rows.index.difference(h.index)]
    if rows.empty:
        return h
    rows = rows[OHLC].assign(volume=0.0, source=source)
    return pd.concat([h, rows]).sort_index()


def line(h: pd.DataFrame, want: pd.DatetimeIndex) -> pd.DataFrame:
    """Straight-line candles for the hours in `want`: price runs evenly in time from the last close before each gap
    (at that hour's end) to the first open after it."""
    want = want.difference(h.index)
    want = want[(want > h.index[0]) & (want < h.index[-1])]
    if want.empty:
        return h
    t = h.index.asi8 // 1_000_000_000                       # seconds
    w = want.asi8 // 1_000_000_000
    j = np.searchsorted(t, w)                                # the first known hour after each missing one
    t0, p0 = t[j - 1] + 3600, h["close"].to_numpy()[j - 1]  # the gap starts when the last known hour closes
    t1, p1 = t[j], h["open"].to_numpy()[j]

    def price(x):
        return p0 + (p1 - p0) * np.clip((x - t0) / np.maximum(t1 - t0, 1), 0.0, 1.0)
    o, c = price(w), price(w + 3600)
    rows = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c}, index=want)
    return add(h, rows, "line")


def build(hourly: dict[str, pd.DataFrame], course: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    out = {p: h.copy() for p, h in hourly.items()}
    for p, c in course.items():                         # 1. the course's own candles
        if p in out:
            span = c.loc[(c.index >= out[p].index[0]) & (c.index <= out[p].index[-1])]
            out[p] = add(out[p], span, "course")
    for p, (a, b) in CROSSES.items():                   # 2. crosses from their two legs
        if p in out and a in out and b in out:
            x = cross(out[a], out[b])
            out[p] = add(out[p], x.loc[(x.index >= out[p].index[0]) & (x.index <= out[p].index[-1])], "cross")
    count = None                                        # 3. the market's hours, and a straight line through the rest
    for h in out.values():
        s = pd.Series(1, index=h.index)
        count = s if count is None else count.add(s, fill_value=0)
    market = count.index[(count >= MIN_PAIRS).to_numpy()]
    for c in course.values():
        market = market.union(c.index)
    return {p: line(h, market) for p, h in out.items()}


def longest_run(src: pd.Series, kind: str) -> int:
    hit = (src == kind).to_numpy()
    best = run = 0
    for v in hit:
        run = run + 1 if v else 0
        best = max(best, run)
    return best


def main(out_dir: Path = ROOT) -> dict[str, pd.DataFrame]:
    five = {m.group(1): f for f in sorted(ROOT.joinpath("5m").glob("*_5m_*.csv")) if (m := re.match(r"^([A-Z]{6})_5m_", f.name))}
    zips = {}
    for z in ROOT.joinpath("1m_histdata").glob("DAT_ASCII_*_M1_*.zip"):
        zips.setdefault(z.name.split("_")[2], []).append(z)
    if five:
        hourly = {p: from_five_minutes(f) for p, f in five.items()}
    elif zips:
        hourly = {p: from_minute_zips(zs) for p, zs in sorted(zips.items())}
    else:   # redraw from this tool's own files: keep the real candles (HistData's and the course's), draw the rest again
        hourly = {}     # (a course file added to currencydata_raw/course then fills more; nothing real is lost)
        for f in sorted(ROOT.glob("*_1h_*.csv")):
            d = pd.read_csv(f, keep_default_na=False)
            if "source" in d.columns:
                d.index = pd.to_datetime(d.pop("timestamp"), utc=True)
                keep = d[d["source"].isin(["", "course"])][[*OHLC, "volume", "source"]]
                hourly[f.name[:6]] = keep.astype({c: float for c in [*OHLC, "volume"]})
    if not hourly:
        sys.exit("No 5-minute files, 1-minute zips or built hourly files in " + str(ROOT))
    course = {p: read_course(f) for p, f in course_files(ROOT).items()}
    built = build(hourly, course)
    out_dir.mkdir(parents=True, exist_ok=True)
    for p, h in built.items():
        h = h.copy()
        h.index = h.index.rename("timestamp")
        path = out_dir / f"{p}_1h_{h.index[0]:%Y-%m-%d}_to_{h.index[-1]:%Y-%m-%d}_UTC.csv"
        for old in out_dir.glob(f"{p}_1h_*.csv"):   # this tool's earlier file for the pair (never a course file)
            if old != path and "source" in pd.read_csv(old, nrows=0).columns:
                old.unlink()
        h[[*OHLC, "volume", "source"]].to_csv(path, float_format="%.6f")
        n = h["source"].value_counts()
        print(f"{p}: {len(h):,} hours ({h.index[0]:%Y-%m-%d} to {h.index[-1]:%Y-%m-%d}); filled from the course "
              f"{n.get('course', 0):,}, cross {n.get('cross', 0):,}, straight line {n.get('line', 0):,} "
              f"(longest {longest_run(h['source'], 'line')} h) -> {path.name}", flush=True)
    return built


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
