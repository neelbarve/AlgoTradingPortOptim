"""Sharp moves: on each pair's own bar length, wait for a big move to peak, then trade it. Two strategies:

- Sharp-move reversal: trade the move back (short after a sharp rise has peaked, long after a sharp fall has bottomed).
- Sharp-move follow: the same moments the other way (buy the dip of a sharp rise, sell the bounce of a sharp fall).

Longer candles hide the small wiggles, so fewer, bigger swings are left to pay the costs. Each pair gets the bar
length where that trade-off worked best for each strategy (research/sharp_moves/study.py: picked on 2003-2012 data,
checked on 2013-2019; HKD and SGD from 2008-09; the app's own periods start in 2020, so none of them was used to
choose these).

Rules, on that pair's bars:
- Swings are found like a trailing stop: an up-swing ends once a bar closes `rev`% below its highest close (the peak is
  confirmed), a down-swing once a bar closes `rev`% above its lowest.
- When a swing ends, and it moved at least `sharp`% from start to end, trade: against it (reversal) or with it
  (follow). A swing smaller than that leaves the strategy flat.
- Hold until the next swing ends: it then trades again if that swing was sharp too, or goes flat.
- A trailing stop protects every trade; it replaces the app's 2.5% stop for these two. Each pair has its own stop %,
  tuned with the rest in the study, because the app tunes one parameter set per strategy, shared by its pairs. The
  app's parameter is a scale on those stops (Tuning page): 1 keeps each pair's stop, 1.5 widens all by half.
- A bar counts once its last hour has closed; the hourly engine fills at the next hour's open.

Both are on by default, like every strategy; a few of their strategy-pairs pass the 2023 estimate on a handful of
trades (research/sharp_moves).
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..engine import run_backtest
from .base import Strategy, carry_diff, register

STOP_SCALES = (0.75, 1.0, 1.5)   # the app tunes this: each pair's stop % times the scale. Edit to try others.

# Per pair: (bar hours, reversal %, sharp-move %, stop %), from research/sharp_moves/results/chosen.csv. USDHKD
# had no setting with 30 trades in the study (the peg keeps it inside about 1%), so it takes the mildest the study
# tried and seldom trades.
REVERSAL_SETTINGS = {
    "EURUSD": (36, 0.5, 1.5, 1.5),
    "GBPUSD": (16, 1.5, 2, 6),
    "AUDUSD": (36, 3, 4, 3),
    "USDCAD": (48, 1, 2, 2),
    "USDJPY": (72, 0.5, 1.5, 3),
    "USDCHF": (6, 1, 3, 6),
    "USDHKD": (24, 0.5, 1, 1.5),
    "USDSGD": (96, 0.5, 1, 1.5),
    "EURJPY": (8, 1.5, 2, 2),
}
FOLLOW_SETTINGS = {
    "EURUSD": (24, 1, 4, 4),
    "GBPUSD": (1, 1.5, 4, 6),
    "AUDUSD": (24, 1, 6, 1.5),
    "USDCAD": (12, 0.5, 2, 3),
    "USDJPY": (96, 0.5, 3, 1.5),
    "USDCHF": (72, 1.5, 6, 3),
    "USDHKD": (24, 0.5, 1, 1.5),
    "USDSGD": (2, 0.5, 1.5, 4),
    "EURJPY": (24, 0.5, 4, 1.5),
}
BAR_OFFSET = pd.Timedelta(hours=22)   # bars start at 22:00 UTC, near the New York close, so a daily bar is a trading day


def bars(frame: pd.DataFrame, hours: int) -> tuple[np.ndarray, np.ndarray]:
    """Closes of `hours`-long bars and, for each, the time it is complete (the end of its last hour)."""
    close = frame["close"].resample(f"{hours}h", origin="epoch", offset=BAR_OFFSET, label="left", closed="left").last()
    close = close.dropna()
    return close.to_numpy(), (close.index + pd.Timedelta(hours=hours)).as_unit("ns").asi8   # the app's index is in µs


def reversal_positions(close: np.ndarray, rev_pct: float, sharp_pct: float) -> np.ndarray:
    """Position wanted after each bar's close: -1 after a sharp rise has peaked, +1 after a sharp fall has bottomed."""
    rev, sharp = rev_pct / 100, sharp_pct / 100
    out = np.zeros(len(close), np.int8)
    if len(close) == 0:
        return out
    state, hi, lo, pos = 0, close[0], close[0], 0
    start = close[0]   # where the current swing began
    for j, x in enumerate(close):
        if state >= 0 and x > hi:
            hi = x
        if state <= 0 and x < lo:
            lo = x
        if state == 0:   # no swing yet: the first move of rev% sets one
            if x >= lo * (1 + rev):
                state, start, hi = 1, lo, x
            elif x <= hi * (1 - rev):
                state, start, lo = -1, hi, x
        elif state == 1 and x <= hi * (1 - rev):     # the rise ended at hi
            pos = -1 if hi / start - 1 >= sharp else 0
            state, start, lo = -1, hi, x
        elif state == -1 and x >= lo * (1 + rev):    # the fall ended at lo
            pos = 1 if 1 - lo / start >= sharp else 0
            state, start, hi = 1, lo, x
        out[j] = pos
    return out


def signal(frame: pd.DataFrame, hours: int, rev_pct: float, sharp_pct: float, side: int = -1) -> np.ndarray:
    """The position on the hourly clock: each hour takes the latest bar complete by that hour's close.
    side -1 trades the reversal; +1 the same moments the other way (with the sharp move: buy its dip, sell its bounce)."""
    close, ends = bars(frame, hours)
    pos = reversal_positions(close, rev_pct, sharp_pct) * np.int8(-side)
    t_close = frame.index.as_unit("ns").asi8 + 3_600_000_000_000
    j = np.searchsorted(ends, t_close, side="right") - 1
    return np.where(j >= 0, pos[np.maximum(j, 0)], 0).astype(np.int8)


@dataclass(frozen=True)
class SharpMoves(Strategy):
    side: int = -1            # -1 reversal, +1 follow
    settings: tuple = ()      # (pair, (bar hours, reversal %, sharp-move %, stop %)) pairs

    def backtest(self, market, frames, pair, params, rates, i0, i1, **options):
        (scale,) = params
        hours, rev, sharp, stop = dict(self.settings)[pair]
        sig = signal(frames[pair], hours, rev, sharp, self.side)
        shared = {k: options[k] for k in ("notional", "commission_pct", "slip_vol_mult") if k in options}
        return run_backtest(market, pair, sig, i0, i1, trail_pct=stop * scale, carry_diff_pct=carry_diff(pair, rates),
                            **shared)


def _notes(settings):
    return tuple((p, f"{h}-hour bars; a swing ends after a {r:g}% reversal; trades swings of at least {s:g}%; "
                     f"{st:g}% trailing stop") for p, (h, r, s, st) in settings.items())


for _key, _name, _short, _side, _settings, _what, _order in (
        ("sharp_rev", "Sharp-move reversal", "Sharp reversal", -1, REVERSAL_SETTINGS,
         "trades the move back: short after a sharp rise has peaked, long after a sharp fall has bottomed", 30),
        ("sharp_follow", "Sharp-move follow", "Sharp follow", 1, FOLLOW_SETTINGS,
         "trades with it: buys the dip of a sharp rise, sells the bounce of a sharp fall", 31)):
    register(SharpMoves(
        key=_key, name=_name, short=_short,
        description=(f"On each pair's own bar length (1 to 96 hours), waits for a sharp move to peak, confirmed by "
                     f"a trailing reversal, and {_what}. Holds until the next swing ends; each pair has its own trailing stop, "
                     f"times the tuned stop scale."),
        param_names=("stop scale",), grid=tuple((s,) for s in STOP_SCALES), default=(1.0,),
        pairs=tuple(_settings), no_trade_hint="no swing on its bars was sharp enough",
        notes=_notes(_settings), order=_order, side=_side, settings=tuple(_settings.items())))
