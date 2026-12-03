"""Consumer prices: each economy's inflation, its surprises, and when the numbers came out (tools/fetch_macro.py).

- Inflation: year-on-year and month-on-month change of each currency's CPI.
- Surprise: without paid consensus forecasts, a month's surprise is how far its month-on-month change sits from the
  average of the previous 12 months, in standard deviations of those months (a stand-in for actual minus expected).
- Release times. US CPI: the exact day (FRED/ALFRED) at 8:30 New York time. Other countries: the month's end plus a
  typical publication lag (approximate; marked so), at noon UTC.
- Event checks: the portfolio's rebalance schedule plus a check at the first bar after each US CPI release, when
  the dollar side of every pair reprices (improvement "cpi_check").
A number is only ever used from its release time on, so nothing is known before it was published.
"""
from pathlib import Path

import numpy as np
import pandas as pd

LAG_DAYS = {"EUR": 1, "GBP": 18, "JPY": 22, "CHF": 3, "AUD": 28, "CAD": 18, "CNY": 10, "HKD": 21, "SGD": 23}  # after month end


def load(macro_dir: Path) -> dict:
    """{"cpi": month x currency index, "us_releases": DataFrame(month, time_utc)} or empty parts if not fetched."""
    out = {"cpi": pd.DataFrame(), "us_releases": pd.DataFrame(columns=["month", "time_utc"])}
    f = Path(macro_dir) / "cpi_monthly.csv"
    if f.exists():
        c = pd.read_csv(f, parse_dates=["month"])
        out["cpi"] = c.pivot_table(index="month", columns="currency", values="index").sort_index()
    f = Path(macro_dir) / "us_cpi_releases.csv"
    if f.exists():
        r = pd.read_csv(f, parse_dates=["date", "month"])
        t = pd.to_datetime(r["date"].dt.strftime("%Y-%m-%d") + " " + r["time_et"])
        r["time_utc"] = t.dt.tz_localize("America/New_York").dt.tz_convert("UTC")
        out["us_releases"] = r[["month", "time_utc"]]
    return out


def inflation(cpi: pd.DataFrame) -> dict:
    """Year-on-year and month-on-month inflation (%), and the surprise stand-in, per currency."""
    yoy = 100 * (cpi / cpi.shift(12) - 1)
    mom = 100 * (cpi / cpi.shift(1) - 1)
    base = mom.shift(1).rolling(12, min_periods=8)
    surprise = (mom - base.mean()) / base.std()
    return {"yoy": yoy, "mom": mom, "surprise": surprise}


def release_times(data: dict) -> pd.DataFrame:
    """When each currency's monthly number became known (UTC): exact for USD, approximate for the rest."""
    rows = []
    us = data["us_releases"]
    for m, t in zip(us["month"], us["time_utc"]):
        rows.append((m, "USD", t, True))
    for ccy in data["cpi"].columns:
        if ccy == "USD" and len(us):
            continue
        for m in data["cpi"][ccy].dropna().index:
            t = (m + pd.offsets.MonthEnd(0) + pd.Timedelta(days=LAG_DAYS.get(ccy, 20), hours=12)).tz_localize("UTC")
            rows.append((m, ccy, t, False))
    return pd.DataFrame(rows, columns=["month", "currency", "time_utc", "exact"]).sort_values("time_utc")


def known_at(series: pd.DataFrame, times: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """A monthly series per currency (e.g. inflation) as it was known at each time in `index`: each month's value
    from its release time on."""
    out = {}
    for ccy in series.columns:
        t = times[times["currency"] == ccy].set_index("month")["time_utc"]
        v = series[ccy].dropna()
        v = pd.Series(v.to_numpy(), index=t.reindex(v.index).to_numpy()).dropna()
        v = v[~v.index.isna()]
        v.index = pd.DatetimeIndex(v.index)
        v = v[~v.index.duplicated(keep="last")].sort_index()
        out[ccy] = v.reindex(index.union(v.index)).ffill().reindex(index)
    return pd.DataFrame(out, index=index)


def event_flags(index: pd.DatetimeIndex, times) -> np.ndarray:
    """True on the first bar at or after each time."""
    flags = np.zeros(len(index), dtype=bool)
    t = pd.DatetimeIndex(times)
    if (index.tz is None) != (t.tz is None):   # naive indexes are UTC throughout the project
        t = t.tz_convert("UTC").tz_localize(None) if index.tz is None else t.tz_localize("UTC")
    pos = index.searchsorted(t)
    flags[pos[pos < len(index)]] = True
    return flags


def with_events(schedule, times):
    """A rebalance schedule (fxsim.portfolio.clock_schedule's signature) that also checks right after `times`."""
    def sched(index, i0, i1, hours):
        f = schedule(index, i0, i1, hours).copy()
        e = event_flags(index, times)
        e[:i0] = False
        e[i1:] = False
        return f | e
    return sched
