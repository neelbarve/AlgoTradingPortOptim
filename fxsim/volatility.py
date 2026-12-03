"""Volatility features: VIX and a volume-implied volatility for every pair.

Spot FX reports no traded volume, but the CME currency futures do. Volume and volatility move together (traders
trade more when prices move), so volume carries information about the volatility to come. The volume-implied
volatility (VIV) of a pair is a forecast of its realized volatility over the next 20 trading days from
  - its realized volatility over the last day, week and month (the HAR model of Corsi, 2009),
  - its futures volume against the volume's own 60-day median (log, clipped to +-2 and averaged over 5 days, which
    smooths the jumps at each contract roll),
fitted by least squares on an expanding window and refitted every quarter, so each day's value uses only the past.
VIX did not improve the forecasts out of sample, so it is kept as a separate feature.
"""
from pathlib import Path

import numpy as np
import pandas as pd

FUTURES = {"EURUSD": "6E", "GBPUSD": "6B", "AUDUSD": "6A", "USDCAD": "6C", "USDJPY": "6J", "USDCHF": "6S", "USDCNH": "CNH"}
HORIZON = 20       # trading days ahead
ANN = np.sqrt(260)


def load_extra(extra_dir: Path) -> dict:
    """VIX and each pair's futures daily volume, from currencydata_raw/extra (tools/fetch_extra.py)."""
    def series(name, col="close"):
        f = Path(extra_dir) / name
        if not f.exists():
            return None
        s = pd.read_csv(f, index_col=0, parse_dates=True)[col]
        s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
        return s[~s.index.duplicated(keep="last")].astype(float)
    vol = {p: series(f"{p}_futures_{t}_daily_yahoo.csv", "volume") for p, t in FUTURES.items()}
    return {"vix": series("VIX_daily_FRED.csv"), "volume": {p: v for p, v in vol.items() if v is not None}}


def frame(rv_daily: pd.Series, volume: pd.Series | None, vix: pd.Series | None) -> pd.DataFrame:
    """One pair's model inputs and target on trading days (dates without time zone)."""
    rv = rv_daily.copy()
    rv.index = rv.index.tz_localize(None).normalize() if rv.index.tz is not None else rv.index.normalize()
    rv = rv[rv.index.dayofweek < 5]
    d = pd.DataFrame({"rv1": rv})
    d["rv5"] = d["rv1"].rolling(5).mean()
    d["rv22"] = d["rv1"].rolling(22).mean()
    if volume is not None:
        v = volume.reindex(d.index).replace(0, np.nan)
        d["vol_ratio"] = np.log(v / v.rolling(60, min_periods=20).median()).clip(-2, 2).rolling(5, min_periods=3).mean()
    if vix is not None:
        d["vix"] = np.log(vix.reindex(d.index).ffill(limit=5))
    # target: the average daily variance over the next HORIZON days, as annualized volatility (log)
    fwd = d["rv1"][::-1].rolling(HORIZON).mean()[::-1].shift(-1)
    d["target"] = np.log(np.sqrt(fwd) * ANN)
    for c in ("rv1", "rv5", "rv22"):
        d[c] = np.log(np.sqrt(d[c]) * ANN)
    return d


def walk_forward(d: pd.DataFrame, cols: list[str], start="2012-01-01", refit="QS") -> pd.Series:
    """Out-of-sample forecasts (annualized volatility, %) of the target from `cols`, refitted each period on all the
    days before it whose target was already known (HORIZON days earlier)."""
    out = pd.Series(np.nan, index=d.index)
    x = d[cols + ["target"]].dropna(subset=cols)
    for p0, p1 in zip(*(lambda r: (r[:-1], r[1:]))(pd.date_range(start, d.index[-1] + pd.offsets.QuarterBegin(), freq=refit))):
        train = x[(x.index < p0 - pd.tseries.offsets.BDay(HORIZON))].dropna()
        test = x[(x.index >= p0) & (x.index < p1)]
        if len(train) < 250 or test.empty:
            continue
        A = np.column_stack([np.ones(len(train)), train[cols].to_numpy()])
        coef = np.linalg.lstsq(A, train["target"].to_numpy(), rcond=None)[0]
        out.loc[test.index] = np.column_stack([np.ones(len(test)), test[cols].to_numpy()]) @ coef
    return 100 * np.exp(out)


def build(rv: dict[str, pd.Series], extra: dict) -> dict:
    """{pair: DataFrame of realized vol (rv1, rv5, rv22), the volume-implied volatility (viv) and the target}."""
    out = {}
    for pair, s in rv.items():
        d = frame(s, extra["volume"].get(pair), extra["vix"])
        d["viv"] = walk_forward(d, ["rv1", "rv5", "rv22"] + [c for c in ("vol_ratio",) if c in d])
        out[pair] = d
    return {"pairs": out}
