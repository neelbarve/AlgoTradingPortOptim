"""Trend-filtered carry trade block."""
from dataclasses import dataclass

import numpy as np

from ..rates import per_bar
from .base import SignalStrategy, carry_diff, register

CARRY_MIN_DIFF = 0.5   # smallest rate gap (percentage points) worth trading


@dataclass(frozen=True)
class CarryTrade(SignalStrategy):
    def signal(self, frame, pair, params, rates):
        (trend,) = params
        gap = per_bar(carry_diff(pair, rates), len(frame))   # the policy-rate gap in effect at each bar
        side = np.where(gap >= CARRY_MIN_DIFF, 1, np.where(gap <= -CARRY_MIN_DIFF, -1, 0))
        close = frame["close"]
        above = (close - close.rolling(trend).mean()).fillna(0.0).to_numpy()
        # crash protection: flat while 20-day realized volatility is above the 80th percentile of its past year
        r = np.log(close).diff()
        vol = r.rolling(24 * 20, min_periods=24 * 10).std()
        calm = ~(vol > vol.rolling(6240, min_periods=24 * 60).quantile(0.8)).to_numpy()   # 6240 hourly bars = 1 year
        return np.where((side * above > 0) & calm, side, 0).astype(np.int8)


CARRY = register(CarryTrade(
    key="carry",
    name="Carry trade (trend-filtered)",
    short="Carry",
    description=(
        "Holds the higher-interest currency of the pair against the lower one, "
        "but only while price is on the carry side of its moving average. "
        "Flat while the policy-rate gap is under the minimum; the side follows the gap as rates change. "
        "Also flat while the pair's 20-day volatility is above the 80th percentile of its past year, when carry unwinds."
    ),
    param_names=("trend",),
    grid=((50,), (100,), (200,), (400,)),
    default=(200,),
    pairs=("EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY"),
    no_trade_hint=f"the interest-rate gap stayed under {CARRY_MIN_DIFF} percentage points",
    notes=(("Carry trade", "The trend filter that splits carry into separate trades is a placeholder rule."),),
    order=20,
))
