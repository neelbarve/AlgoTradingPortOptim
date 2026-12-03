"""Longer and finer price history, from the 5-minute candle files (currencydata_raw/5m).

The hourly candles are built from these same files (fxsim.data). Read here, they give the daily closes the slow
strategies need (12-month momentum, 5-year value) and the 15- and 30-minute bars the GARCH book can be fitted on.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

FILE_NAME = re.compile(r"^([A-Z]{6})_5m_.*\.csv$")   # e.g. EURUSD_5m_2015-01-01_to_2026-11-01_UTC.csv


def files(data_dir: Path) -> dict[str, Path]:
    """Each pair's 5-minute file, if the folder has one."""
    return {m.group(1): f for f in sorted(Path(data_dir, "5m").glob("*_5m_*.csv")) if (m := FILE_NAME.match(f.name))}


def load(data_dir: Path, pairs, start, end) -> dict:
    """{"daily": {pair: daily closes, all years}, "h1": {pair: hourly closes, all years}, "m15": {pair: 15-minute
    closes from start to end, for `pairs` only}, "rv": {pair: daily realized variance}}, indexed in UTC by the bar's
    open. Every 5-minute file is read; non-positive prices (bad ticks) are dropped."""
    daily, h1, m15, rv = {}, {}, {}, {}
    t0, t1 = pd.Timestamp(start), pd.Timestamp(end)
    for pr, f in files(data_dir).items():
        d = pd.read_csv(f, usecols=["timestamp", "close"])
        # the files write every stamp the same way, so a fixed format parses about five times faster than inference
        t = pd.to_datetime(d["timestamp"].str[:19], format="%Y-%m-%d %H:%M:%S").dt.tz_localize("UTC")
        c = pd.Series(d["close"].to_numpy(float), index=t).sort_index()
        c = c[~c.index.duplicated(keep="first") & (c > 0)]
        daily[pr] = c.resample("1D").last().dropna()
        h1[pr] = c.resample("1h").last().dropna()
        r = np.log(c).diff()
        # realized variance per UTC day: the sum of squared 5-minute returns (gaps over 30 minutes left out)
        r = r[c.index.to_series().diff().dt.total_seconds().le(1800).to_numpy()]
        rv[pr] = (r ** 2).resample("1D").sum()
        rv[pr] = rv[pr][rv[pr] > 0]
        if pr in pairs:
            m15[pr] = c[(c.index >= t0) & (c.index <= t1)].resample("15min").last().dropna()
    return {"daily": daily, "h1": h1, "m15": m15, "rv": rv}


def bars(m15: pd.Series, minutes: int, hour_label: bool = True) -> pd.Series:
    """Closes on bars of `minutes` (15 or 30) from the 15-minute closes. With hour_label, each bar is stamped with the
    hourly bar its close falls in (close time less one hour), the convention fxsim.garch uses: a bar stamped t is
    known once the hourly bar stamped t has closed."""
    b = m15 if minutes == 15 else m15.resample(f"{minutes}min").last().dropna()
    return b.set_axis(b.index + pd.Timedelta(minutes=minutes) - pd.Timedelta(hours=1)) if hour_label else b


def daily_closes(frame: pd.DataFrame) -> pd.Series:
    """A pair's daily closes: the long history attached to its hourly frame (frame.attrs["daily"], set by the app),
    then the hourly closes themselves from where they start, so shocked prices (the stress test) still count."""
    recent = frame["close"].resample("1D").last().dropna()
    long = frame.attrs.get("daily")
    if long is None or not len(recent):
        return recent
    return pd.concat([long[long.index < recent.index[0]], recent])
