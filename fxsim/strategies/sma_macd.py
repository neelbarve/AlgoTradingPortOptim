"""SMA x MACD block: a trade needs both to agree, and ends when either one stops agreeing.

Enter long only while the SMA crossover (fast SMA above slow) and the MACD crossover (MACD line above its
signal line) both say long; close as soon as either one turns. Shorts mirror it: both must say short to
open, and either one turning closes. When the two disagree the position is flat, so a flip needs both to
cross. Everything is computed from closes up to the current bar; flat until both have warmed up.
"""
from dataclasses import dataclass
from itertools import product

import numpy as np

from .base import SignalStrategy, register


@dataclass(frozen=True)
class SMAxMACD(SignalStrategy):
    def signal(self, frame, pair, params, rates):
        fast, slow, mfast, mslow, msig = params
        close = frame["close"]
        sma = np.sign((close.rolling(fast).mean() - close.rolling(slow).mean()).fillna(0.0).to_numpy())
        macd_line = close.ewm(span=mfast, adjust=False).mean() - close.ewm(span=mslow, adjust=False).mean()
        macd = np.sign((macd_line - macd_line.ewm(span=msig, adjust=False).mean()).to_numpy())
        macd[: mslow + msig] = 0
        # Both long -> long, both short -> short, anything else -> flat (so one turning closes the trade).
        return np.where(sma == macd, sma, 0).astype(np.int8)


SMA_MACD = register(SMAxMACD(
    key="sma_macd",
    name="SMA x MACD",
    short="SMAxMACD",
    description=(
        "Opens only when the SMA crossover and the MACD crossover agree (both long or both short) and closes as "
        "soon as either one turns; flat while they disagree."
    ),
    param_names=("SMA fast", "SMA slow", "MACD fast", "MACD slow", "MACD signal"),
    grid=tuple((f, s, mf, ms, mg) for (f, s), (mf, ms, mg) in product(((20, 120), (40, 200)),
                                                                     ((12, 26, 9), (24, 52, 9), (24, 52, 18)))),
    default=(20, 120, 12, 26, 9),
    pairs=("EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY"),
    notes=(("SMA x MACD", "Needs both crossovers to open a trade; either one turning closes it. Uses the shared "
            "trailing stop and costs."),),
    order=17,
))
