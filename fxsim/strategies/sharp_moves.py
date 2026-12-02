"""Sharp moves: on each pair's own bar length, wait for a big move to peak, then trade it. Two strategies:

- Sharp-move reversal: trade the move back (short after a sharp rise has peaked, long after a sharp fall has bottomed).
- Sharp-move follow: the same moments the other way (buy the dip of a sharp rise, sell the bounce of a sharp fall).

Longer candles hide the small wiggles, so fewer, bigger swings are left to pay the costs. Each pair gets the bar
length where that trade-off worked best for each strategy (research/sharp_moves/study.py: picked on 2003-2012 data,
checked on 2013-2019; the app's own periods start in 2020, so none of them was used to choose these).

Rules, on that pair's bars:
- Swings are found like a trailing stop: an up-swing ends once a bar closes `rev`% below its highest close (the peak is
  confirmed), a down-swing once a bar closes `rev`% above its lowest.
- When a swing ends, and it moved at least `sharp`% from start to end, trade: against it (reversal) or with it
  (follow). A swing smaller than that leaves the strategy flat.
- Hold until the next swing ends: it then trades again if that swing was sharp too, or goes flat.
- A trailing stop of STOP_PCT (4% by default) protects every trade; it replaces the app's 2.5% stop for these two.
- A bar counts once its last hour has closed; the hourly engine fills at the next hour's open.

Both are listed in Settings unticked. Ticked, five of their strategy-pairs pass the 2023 estimate on 4-33 trades and
take money in the simulation; the default run then ends at $100,789 instead of $127,896 (2 Dec 2026).
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..engine import run_backtest
from .base import Strategy, carry_diff, register

STOP_PCT = 4.0   # the trailing stop-loss in %, for both strategies. Change it here.
STOP_CHOICES = (STOP_PCT,)   # list several, e.g. (2.0, 4.0, 6.0), to let the tuner choose (each adds a backtest per pair)

# Per pair: (bar hours, reversal %, sharp-move %), from research/sharp_moves/results/chosen.csv.
REVERSAL_SETTINGS = {
    "EURUSD": (96, 3.0, 4.0),
    "GBPUSD": (16, 1.5, 2.0),
    "AUDUSD": (48, 1.5, 3.0),
    "USDCAD": (6, 2.0, 4.0),
    "USDJPY": (8, 1.5, 6.0),
    "EURJPY": (8, 1.0, 6.0),
}
FOLLOW_SETTINGS = {
    "EURUSD": (24, 1.0, 4.0),
    "GBPUSD": (1, 2.0, 4.0),
    "AUDUSD": (2, 0.5, 4.0),
    "USDCAD": (12, 0.5, 2.0),
    "USDJPY": (1, 1.0, 2.0),
    "EURJPY": (24, 1.0, 4.0),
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
    settings: tuple = ()      # (pair, (bar hours, reversal %, sharp-move %)) pairs

    def backtest(self, market, frames, pair, params, rates, i0, i1, **options):
        (stop_pct,) = params
        hours, rev, sharp = dict(self.settings)[pair]
        sig = signal(frames[pair], hours, rev, sharp, self.side)
        shared = {k: options[k] for k in ("notional", "commission_pct", "slip_vol_mult") if k in options}
        return run_backtest(market, pair, sig, i0, i1, trail_pct=stop_pct, carry_diff_pct=carry_diff(pair, rates),
                            **shared)


def _notes(settings):
    return tuple((p, f"{h}-hour bars; a swing ends after a {r:g}% reversal; trades swings of at least {s:g}%")
                 for p, (h, r, s) in settings.items())


for _key, _name, _short, _side, _settings, _what, _order in (
        ("sharp_rev", "Sharp-move reversal", "SharpRev", -1, REVERSAL_SETTINGS,
         "trades the move back: short after a sharp rise has peaked, long after a sharp fall has bottomed", 30),
        ("sharp_follow", "Sharp-move follow", "SharpFol", 1, FOLLOW_SETTINGS,
         "trades with it: buys the dip of a sharp rise, sells the bounce of a sharp fall", 31)):
    register(SharpMoves(
        key=_key, name=_name, short=_short,
        description=(f"On each pair's own bar length (1 to 96 hours), waits for a sharp move to peak, confirmed by "
                     f"a trailing reversal, and {_what}. Holds until the next swing ends; {STOP_PCT:g}% trailing stop."),
        param_names=("stop %",), grid=tuple((s,) for s in STOP_CHOICES), default=(STOP_PCT,),
        pairs=tuple(_settings), no_trade_hint="no swing on its bars was sharp enough",
        notes=_notes(_settings), order=_order, side=_side, settings=tuple(_settings.items()),
        on_by_default=False))   # unticked in Settings: they would change the default run (research/sharp_moves)
