"""Stress tests: the same portfolio run again on a market that has been pushed around.

A Shock changes the prices, the interest rates, the costs or the leverage cap from one date on. The strategies
then trade the changed prices with their frozen parameters, so their signals, stops and exits react to the shock,
and the portfolio is simulated on them as usual. The estimates stay as they were: they came from the estimation
period, before any shock, which is what the account would have known.

Price moves are made on each bar's close-to-close return, and each bar's open, high and low keep their distance
from its close (scaled by the volatility multiplier), so a jump at a bar gaps its whole candle, as a weekend or an
overnight gap would, and a stop can fill well past its level.
"""
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from .data import build_market, currencies
from .pipeline import portfolio_stage
from .runner import backtest

FOLLOW_MONTHS = 3   # a follow-through runs this long after the jump, then the market carries on as it was


@dataclass(frozen=True)
class Shock:
    at: str | None = None              # the date the shock hits (UTC); None: the start of the simulation
    jumps: tuple = ()                  # (currency, %): its jump against a neutral basket; + = it strengthens
    revert_hours: int = 0              # 0: the jump stays; else it unwinds evenly over this many hours
    follow: float = 0.0                # after the jump, the move keeps going by this share of it a month, 3 months
    vol_mult: float = 1.0              # every hourly move this many times larger, and
    cost_mult: float = 1.0             # slippage and transaction costs this many times higher,
    hours: int = 0                     # for this many hours from the shock (0: to the end)
    rate_shift: tuple = ()             # (currency, percentage points) added to its policy rate from the shock on
    leverage_cap: float | None = None  # None: as set
    replay: tuple | None = None        # (start, end) dates of a past stretch whose hourly moves play out from `at`

    def is_none(self) -> bool:
        return (not any(v for _, v in self.jumps) and self.vol_mult == 1 and not any(v for _, v in self.rate_shift)
                and self.cost_mult == 1 and self.leverage_cap is None and self.replay is None)


def _bar(index, date, lo, hi) -> int:
    i = int(index.searchsorted(pd.Timestamp(date, tz="UTC"))) if date else lo
    return min(max(i, lo, 1), hi - 1)


def _end(a: int, shock: Shock, i1: int) -> int:
    return i1 if shock.hours <= 0 else min(a + shock.hours, i1)


def pair_jump(pair: str, jumps: dict) -> float:
    """The log move of a pair when each currency jumps by jumps[c] % against a basket (USD included)."""
    base, quote = currencies(pair)
    return np.log1p(jumps.get(base, 0.0) / 100) - np.log1p(jumps.get(quote, 0.0) / 100)


def stressed_frames(frames: dict, dt_years: np.ndarray, shock: Shock, i0: int, i1: int) -> dict:
    """The candles with the shock applied from its bar on; bars before it are left exactly as they were."""
    index = next(iter(frames.values())).index
    a = _bar(index, shock.at, i0, i1)
    jumps = dict(shock.jumps)
    vol_end = _end(a, shock, i1)
    if shock.replay:
        e0, e1 = (int(index.searchsorted(pd.Timestamp(d, tz="UTC"))) for d in shock.replay)
        e1 = max(e1 + 24, e0 + 1)                       # the end date is inclusive
        n_rep = min(e1 - e0, i1 - a)
    out = {}
    for pair, df in frames.items():
        logc = np.log(df["close"].to_numpy())
        r = np.diff(logc, prepend=logc[0])              # r[i]: close i-1 to close i
        shape = np.log(df[["open", "high", "low"]].to_numpy() / df["close"].to_numpy()[:, None])
        r, shape = r.copy(), shape.copy()
        if shock.replay:
            r[a:a + n_rep] = r[e0:e0 + n_rep]
            shape[a:a + n_rep] = shape[e0:e0 + n_rep]
        r[a:vol_end] *= shock.vol_mult
        shape[a:vol_end] *= shock.vol_mult
        j = pair_jump(pair, jumps)
        if j:
            add = np.zeros(len(r))
            add[a] += j
            if shock.revert_hours > 0:
                back = min(shock.revert_hours, i1 - a - 1)
                if back > 0:
                    add[a + 1:a + 1 + back] -= j / back
            if shock.follow:
                months = np.cumsum(dt_years[a + 1:] * 12)
                add[a + 1:] += np.where(months <= FOLLOW_MONTHS, j * shock.follow * dt_years[a + 1:] * 12, 0.0)
            r += add
        c = df["close"].to_numpy().copy()               # exactly unchanged before the shock
        c[a:] = c[a - 1] * np.exp(np.cumsum(r[a:]))
        ohl = c[:, None] * np.exp(shape)
        new = df.copy()
        new["open"], new["high"], new["low"], new["close"] = ohl[:, 0], ohl[:, 1], ohl[:, 2], c
        new["high"] = new[["open", "high", "low", "close"]].max(axis=1)
        new["low"] = new[["open", "high", "low", "close"]].min(axis=1)
        out[pair] = new
    return out


def stressed_rates(rates: dict, index, shock: Shock, i0: int, i1: int) -> dict:
    a = _bar(index, shock.at, i0, i1)
    out = dict(rates)
    for c, pp in shock.rate_shift:
        if pp and c in out:
            out[c] = np.asarray(out[c], dtype=float).copy()
            out[c][a:] += pp
    return out


def run_stressed(market, frames, assets, params_of: dict, rates: dict, sim_range, execution, settings,
                 shock: Shock, exec_of: dict | None = None) -> dict:
    """The portfolio on the shocked market. params_of: strategy key -> its frozen parameters; exec_of: strategy key ->
    its own Execution (stops), else `execution` for all. Returns the simulation
    (as portfolio_stage does) plus the shocked closes and the shock's bar."""
    i0, i1 = market.window(*sim_range)
    frames2 = stressed_frames(frames, market.dt_years, shock, i0, i1)
    market2 = build_market(frames2)
    rates2 = stressed_rates(rates, market.index, shock, i0, i1)
    ex = execution
    if shock.cost_mult != 1 and ex.slip_vol_mult > 0:
        # A fill costs commission + slip_vol_mult * vol. Raising vol to vol * m + (m - 1) * commission / slip_vol_mult
        # makes that m times higher, only on the shock's bars (vol is used for nothing but costs).
        a = _bar(market.index, shock.at, i0, i1)
        end = _end(a, shock, i1)
        extra = (shock.cost_mult - 1) * ex.commission_pct / 100 / ex.slip_vol_mult
        for pa in market2.pairs.values():
            pa.vol = pa.vol.copy()
            pa.vol[a:end] = pa.vol[a:end] * shock.cost_mult + extra
    ps = settings if shock.leverage_cap is None else replace(settings, leverage_cap=shock.leverage_cap)
    # Only assets with a positive estimate ever trade; the others keep their (unused) trades.
    assets2 = [replace(a, trades=backtest(market2, frames2, a.strategy, a.pair, params_of[a.strategy], rates2, i0, i1,
                                          **(exec_of or {}).get(a.strategy, ex).kwargs()).trades)
               if a.qualifies else a for a in assets]
    sim = portfolio_stage(market2, assets2, sim_range, rates2, ex, ps)
    sim["closes"] = pd.DataFrame({p: f["close"].iloc[i0:i1] for p, f in frames2.items()})
    sim["shock_bar"] = market.index[_bar(market.index, shock.at, i0, i1)]
    return sim
