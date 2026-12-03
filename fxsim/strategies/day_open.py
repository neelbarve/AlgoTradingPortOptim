"""Day-open bands: each day, take the integrated model's view (fxsim.signal_model) at the open and bracket it.

At 00:00 UTC the day's bias is read: bullish (+1), bearish (-1) or no view (0, stay out). A bullish day buys at the
open with a take-profit band above (tp %) and a stop below (sl %); a bearish day sells with the take-profit below
and the stop above (for example 1% and 3%, the starting numbers, tuned over the grid). Whatever is still open is
closed at 23:00 UTC, so each day is its own trade. The stop is the engine's trailing stop: it starts sl % away and
only ever tightens as the price moves the trade's way.

The bias comes from the app (frame.attrs["bias"], a daily -1/0/+1 series); without it the strategy stays flat.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..engine import run_backtest
from ..improve import adjust
from .base import ENGINE_OPTIONS, Strategy, carry_diff, register


def day_signal(frame: pd.DataFrame) -> np.ndarray:
    """The position to hold after each bar's close: the bias of the day the next bar belongs to; flat over the
    23:00 bar, which closes the day's trade."""
    bias = frame.attrs.get("bias")
    if bias is None or not len(bias):
        return np.zeros(len(frame), dtype=np.int8)
    nxt = frame.index + pd.Timedelta(hours=1)
    sig = bias.reindex(nxt.normalize()).fillna(0.0).to_numpy().copy()
    sig[nxt.hour == 23] = 0.0
    return sig.astype(np.int8)


@dataclass(frozen=True)
class DayOpenBands(Strategy):
    def backtest(self, market, frames, pair, params, rates, i0, i1, **options):
        tp, sl = params
        sig = adjust(day_signal(frames[pair]), frames[pair], self.key, options.get("tweaks"))
        kw = {k: options[k] for k in ENGINE_OPTIONS if k in options and k not in ("trail_pct", "target_pct")}
        return run_backtest(market, pair, sig, i0, i1, target_pct=tp, trail_pct=sl,
                            carry_diff_pct=carry_diff(pair, rates), **kw)


register(DayOpenBands(
    key="day_open", name="Day-open bands", short="DayOpen",
    description=("At each day's open, follows the integrated model's bias if it has one: bullish buys with a "
                 "take-profit band above and a stop below; bearish sells with them the other way round. Closed by "
                 "23:00 UTC either way."),
    param_names=("take-profit %", "stop %"),
    grid=((0.5, 1.5), (0.75, 2.0), (1.0, 2.0), (1.0, 3.0), (1.5, 3.0)), default=(1.0, 3.0),
    pairs=("EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY"),
    no_trade_hint="the model had no view on its days",
    notes=(("Day-open bands", "The stop is a trailing stop that starts at the stop band; trades close at 23:00 UTC."),),
    order=50, on_by_default=False, history=True))
