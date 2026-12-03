"""The strategies the research note suggests (docs/FX_Strategy_Research.pdf): a slow time-series trend, a
cross-sectional carry and momentum ranking, and value. All decide once a month, on daily closes from the long
history (fxsim.history), and are traded by the shared engine like every other block.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..engine import run_backtest
from ..history import daily_closes
from ..improve import adjust
from ..rates import per_bar
from .base import ENGINE_OPTIONS, SignalStrategy, Strategy, carry_diff, register

PAIRS = ("EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY")
MONTH = 21   # trading days


def monthly(daily: pd.Series | pd.DataFrame):
    """The value on each month's first trading day, held through the month."""
    return daily.groupby(daily.index.year * 12 + daily.index.month).transform("first")


def on_hours(daily: pd.Series, index: pd.DatetimeIndex) -> np.ndarray:
    """A daily series on the hourly bars: each bar gets the value of the last day before its own UTC day, so a
    decision made at a day's close trades from the next day."""
    known = daily.shift(1).dropna()
    if not len(known):
        return np.zeros(len(index))
    return known.reindex(index.normalize(), method="ffill").fillna(0.0).to_numpy()


@dataclass(frozen=True)
class TimeSeriesMomentum(SignalStrategy):
    def signal(self, frame, pair, params, rates):
        (months,) = params
        d = daily_closes(frame)
        return on_hours(monthly(np.sign(d / d.shift(months * MONTH) - 1.0).dropna()), frame.index).astype(np.int8)


@dataclass(frozen=True)
class CrossSection(Strategy):
    """Each month, ranks the pairs it trades against each other on a score; long the top ones, short the bottom ones."""
    score: str = "carry_mom"   # "carry_mom" or "value"

    def scores(self, frames, params, rates) -> pd.DataFrame:
        pairs = [p for p in self.pairs if p in frames]
        d = pd.DataFrame({p: daily_closes(frames[p]) for p in pairs}).ffill()
        if self.score == "value":   # cheap base currency after a long fall: the nominal 5-year reversal
            (years,) = params
            return -(d / d.shift(years * 12 * MONTH) - 1.0)
        (months,) = params
        mom = d / d.shift(months * MONTH) - 1.0
        carry = pd.DataFrame({p: pd.Series(per_bar(carry_diff(p, rates), len(frames[p])), index=frames[p].index)
                              .resample("1D").last() for p in pairs}).reindex(d.index).ffill()

        def z(x):
            return x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1).replace(0.0, np.nan), axis=0)
        return z(carry).fillna(0.0) + z(mom).fillna(0.0)

    def positions(self, frames, params, rates) -> pd.DataFrame:
        s = self.scores(frames, params, rates).dropna(how="all")
        k = max(1, round(s.shape[1] * 0.4))   # 2 of 5 pairs long, 2 short
        rank = s.rank(axis=1, ascending=False)
        pos = (rank <= k).astype(float) - (rank > s.shape[1] - k).astype(float)
        return monthly(pos.where(s.notna(), 0.0))

    def backtest(self, market, frames, pair, params, rates, i0, i1, **options):
        pos = self.positions(frames, params, rates)
        sig = on_hours(pos[pair], frames[pair].index).astype(np.int8) if pair in pos else np.zeros(len(frames[pair]), np.int8)
        sig = adjust(sig, frames[pair], self.key, options.get("tweaks"))
        engine_kw = {k: options[k] for k in ENGINE_OPTIONS if k in options}
        return run_backtest(market, pair, sig, i0, i1, carry_diff_pct=carry_diff(pair, rates), **engine_kw)


NOTE = (("Research strategies", "Daily closes before July 2020 come from the 5-minute files; decisions are monthly."),)

register(TimeSeriesMomentum(
    key="tsmom", name="Time-series momentum", short="TSMOM",
    description=("Long a pair whose return over the past months is positive, short if negative; decided on the "
                 "first trading day of each month and held. The slow trend premium of Moskowitz, Ooi and Pedersen."),
    param_names=("months",), grid=((1,), (3,), (6,), (12,)), default=(12,), pairs=PAIRS,
    notes=NOTE, order=40, on_by_default=False, history=True))

register(CrossSection(
    key="xs_carry_mom", name="Carry and momentum ranking", short="XSRank",
    description=("Each month, ranks the pairs on their rate gap plus their past return (both as z-scores across "
                 "the pairs); long the top two, short the bottom two. Spreads risk over all pairs instead of "
                 "leaning on one."),
    param_names=("momentum months",), grid=((1,), (3,), (6,), (12,)), default=(3,), pairs=PAIRS,
    notes=NOTE, order=41, on_by_default=False, history=True, score="carry_mom"))

register(CrossSection(
    key="value", name="Value (long-run reversal)", short="Value",
    description=("Each month, ranks the pairs on how far they fell over the past years; long the two that fell "
                 "most, short the two that rose most. The nominal change stands in for the real exchange rate "
                 "against PPP: the project has no CPI data."),
    param_names=("years",), grid=((3,), (5,)), default=(5,), pairs=PAIRS,
    no_trade_hint="its pair ranked in the middle every month",
    notes=NOTE, order=42, on_by_default=False, history=True, score="value"))
