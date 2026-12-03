"""Long price history from the hourly candle files (2015 on), with each day ending at the New York close
(fxsim.tradingday).

From each pair's own hourly candles (before the pairs are put on one shared grid): its hourly closes, its daily
closes, and its daily realized variance (the sum of squared hour-to-hour log returns), which the slow strategies,
the volatility forecast, the cointegration scan and the daily model read.
"""
import numpy as np
import pandas as pd

from .tradingday import trading_day


def load(frames: dict[str, pd.DataFrame]) -> dict:
    """{"daily": {pair: daily closes}, "h1": {pair: hourly closes}, "rv": {pair: daily realized variance}}. Daily
    series are indexed by trading day (a date with no time zone), hourly ones by the hour's open in UTC."""
    daily, h1, rv = {}, {}, {}
    for pair, f in frames.items():
        c = f["close"].astype(float)
        c = c[c > 0]
        h1[pair] = c
        daily[pair] = c.groupby(trading_day(c.index)).last()
        r = np.log(c).diff()
        r = r[c.index.to_series().diff().dt.total_seconds().le(3600).to_numpy()]   # hour to next hour only
        v = (r ** 2).groupby(trading_day(r.index)).sum()
        rv[pair] = v[v > 0]
    return {"daily": daily, "h1": h1, "rv": rv}


def daily_closes(frame: pd.DataFrame) -> pd.Series:
    """A pair's daily closes, one per trading day: the long history attached to its hourly frame (frame.attrs["daily"],
    set by the app), then the hourly closes themselves from where they start, so shocked prices (the stress test)
    still count."""
    recent = frame["close"].groupby(trading_day(frame.index)).last()
    long = frame.attrs.get("daily")
    if long is None or not len(recent):
        return recent
    return pd.concat([long[long.index < recent.index[0]], recent])
