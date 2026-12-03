"""The FX trading day, the one day boundary every part of the project uses.

FX trades from Sunday evening to Friday evening, New York time, and the market's own day runs from one 5 pm New York
close to the next (21:00 UTC in summer, 22:00 UTC in winter). Each day is named by the date of the close that ends it,
so Sunday evening's first hours belong to Monday and there is never a Saturday or Sunday day. Daily closes, the daily
model, the day-open strategy, the sharp-move and GARCH bars and the GARCH book's daily check all use it.
"""
import numpy as np
import pandas as pd

NEW_YORK = "America/New_York"
_SHIFT = pd.Timedelta(hours=7)          # 5 pm New York + 7 h = midnight: the trading day starts at 00:00 on this clock
_EPOCH = pd.Timestamp("1970-01-05")     # a Monday: bars longer than a day count from the start of a trading week


def _utc(index) -> pd.DatetimeIndex:
    ix = pd.DatetimeIndex(index)
    return ix.tz_localize("UTC") if ix.tz is None else ix


def trading_clock(index) -> pd.DatetimeIndex:
    """Each time on the trading clock: New York time moved on 7 hours, without a time zone, so each trading day runs
    from 00:00 to 24:00 whatever the season."""
    return (_utc(index).tz_convert(NEW_YORK) + _SHIFT).tz_localize(None)


def trading_day(index) -> pd.DatetimeIndex:
    """The trading day each UTC time (an hourly bar's open) falls in, as a date without a time zone."""
    return trading_clock(index).normalize()


def bar_groups(index, hours: int) -> np.ndarray:
    """Bars of `hours` hours on the trading clock, as a group number per time: bars that fit in a day (1, 2, 4, 6, 8,
    12, 24 hours) never straddle the New York close; longer ones count from the start of a trading week."""
    return np.asarray((trading_clock(index) - _EPOCH) // pd.Timedelta(hours=hours), dtype=np.int64)


def bars(close: pd.Series, hours: int) -> tuple[pd.Series, pd.DatetimeIndex]:
    """The close of each `hours`-long bar on the trading clock, indexed by the open of the bar's last hour (UTC), and
    the time each bar is complete: when that last hour has closed."""
    if hours <= 1:
        return close, close.index + pd.Timedelta(hours=1)
    g = bar_groups(close.index, hours)
    stamp = _utc(pd.Series(_utc(close.index), index=close.index).groupby(g).max().to_list())
    out = pd.Series(close.groupby(g).last().to_numpy(), index=stamp)
    return out, out.index + pd.Timedelta(hours=1)
