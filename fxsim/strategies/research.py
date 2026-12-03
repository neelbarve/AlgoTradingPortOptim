"""The strategies the research note suggests (docs/FX_Strategy_Research.pdf): a slow time-series trend, a
cross-sectional carry and momentum ranking, and value. All decide once a month, on daily closes from the long
history (fxsim.history), and are traded by the shared engine like every other block.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..engine import run_backtest
from ..history import daily_closes
from ..rates import per_bar
from ..tradingday import trading_day
from .base import PAIRS, ENGINE_OPTIONS, SignalStrategy, Strategy, carry_diff, register



def ago(d: pd.Series | pd.DataFrame, months: int):
    """Each day's value `months` calendar months earlier: the last close on or before that date. A lookback is then a
    real month whatever the number of trading days in it (counting rows was 21 to a month, but every Sunday evening
    used to make a row, so "12 months" was about 9.8)."""
    return d.reindex(d.index - pd.DateOffset(months=months), method="ffill").set_axis(d.index)


def monthly(daily: pd.Series | pd.DataFrame):
    """The value on each month's first trading day, held through the month."""
    return daily.groupby(daily.index.year * 12 + daily.index.month).transform("first")


def on_hours(daily: pd.Series, index: pd.DatetimeIndex) -> np.ndarray:
    """A daily series on the hourly bars: each bar gets the value of the trading day before its own (days end at the
    New York close, fxsim.tradingday), so a decision made at one close trades from the next day's first hour."""
    known = daily.shift(1).dropna()
    if not len(known):
        return np.zeros(len(index))
    return known.reindex(trading_day(index), method="ffill").fillna(0.0).to_numpy()


@dataclass(frozen=True)
class TimeSeriesMomentum(SignalStrategy):
    def signal(self, frame, pair, params, rates):
        (months,) = params
        d = daily_closes(frame)
        return on_hours(monthly(np.sign(d / ago(d, months) - 1.0).dropna()), frame.index).astype(np.int8)


@dataclass(frozen=True)
class CrossSection(Strategy):
    """Each month, ranks the pairs it trades against each other on a score; long the top ones, short the bottom ones."""
    score: str = "carry_mom"   # "carry_mom" or "value"

    def scores(self, frames, params, rates) -> pd.DataFrame:
        pairs = [p for p in self.pairs if p in frames]
        d = pd.DataFrame({p: daily_closes(frames[p]) for p in pairs}).ffill()
        if self.score == "value":   # cheap base currency after a long fall: the nominal 5-year reversal
            (years,) = params
            return -(d / ago(d, years * 12) - 1.0)
        (months,) = params
        mom = d / ago(d, months) - 1.0
        carry = pd.DataFrame({p: pd.Series(per_bar(carry_diff(p, rates), len(frames[p])), index=frames[p].index)
                              .groupby(trading_day(frames[p].index)).last() for p in pairs}).reindex(d.index).ffill()

        def z(x):
            return x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1).replace(0.0, np.nan), axis=0)
        return z(carry).fillna(0.0) + z(mom).fillna(0.0)

    def positions(self, frames, params, rates) -> pd.DataFrame:
        s = self.scores(frames, params, rates).dropna(how="all")
        k = max(1, round(s.shape[1] * 0.4))   # the top 40% of pairs long, the bottom 40% short
        rank = s.rank(axis=1, ascending=False)
        pos = (rank <= k).astype(float) - (rank > s.shape[1] - k).astype(float)
        return monthly(pos.where(s.notna(), 0.0))

    def backtest(self, market, frames, pair, params, rates, i0, i1, **options):
        pos = self.positions(frames, params, rates)
        sig = on_hours(pos[pair], frames[pair].index).astype(np.int8) if pair in pos else np.zeros(len(frames[pair]), np.int8)
        engine_kw = {k: options[k] for k in ENGINE_OPTIONS if k in options}
        return run_backtest(market, pair, sig, i0, i1, carry_diff_pct=carry_diff(pair, rates), **engine_kw)


NOTE = (("Research strategies", "Daily closes at the New York close, from the hourly candles since 2015; "
                                  "decisions are monthly, lookbacks in calendar months."),)

register(TimeSeriesMomentum(
    key="tsmom", name="Time-series momentum", short="TS momentum",
    description=("Long a pair whose return over the past months is positive, short if negative; decided on the "
                 "first trading day of each month and held. The slow trend premium of Moskowitz, Ooi and Pedersen."),
    param_names=("months",), grid=((1,), (3,), (6,), (12,)), default=(12,), pairs=PAIRS,
    notes=NOTE, order=40, history=True))

register(CrossSection(
    key="xs_carry_mom", name="Carry and momentum ranking", short="Carry-momentum rank",
    description=("Each month, ranks the pairs on their rate gap plus their past return (both as z-scores across "
                 "the pairs); long the top two, short the bottom two. Spreads risk over all pairs instead of "
                 "leaning on one."),
    param_names=("momentum months",), grid=((1,), (3,), (6,), (12,)), default=(3,), pairs=PAIRS,
    notes=NOTE, order=41, history=True, score="carry_mom"))

register(CrossSection(
    key="value", name="Value (long-run reversal)", short="Value",
    description=("Each month, ranks the pairs on how far they fell over the past years; long the two that fell "
                 "most, short the two that rose most. The nominal change stands in for the real exchange rate "
                 "against PPP."),
    param_names=("years",), grid=((3,), (5,)), default=(5,), pairs=PAIRS,
    no_trade_hint="its pair ranked in the middle every month",
    notes=NOTE, order=42, history=True, score="value"))
