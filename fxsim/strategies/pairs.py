"""Pairs trading as a strategy: the walk-forward spread book of fxsim.pairs_trading, run on the nine pairs' own hourly
prices, each spread's two legs netted into one position per pair.

Each quarter, every two pairs are tested for cointegration (Engle-Granger) on the previous 12 months of daily log
closes; those under 5% with a half-life of 1 to 60 days are traded for the quarter on hourly bars, their spread
log A - beta log B as a z-score over the trailing 20 days. Short the spread at z >= entry, long at z <= -entry, out
when it is back at the mean or a stop when |z| reaches the stop level. A spread long one unit holds +1/(1+|beta|) of A
and -beta/(1+|beta|) of B; the pair's position is the sign of what its spreads add up to, and a leg under a fifth of a
unit is not traded (the engine trades whole positions). The app's stops and costs then apply like any strategy's.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .. import pairs_trading as PT
from ..tradingday import trading_day
from ..engine import run_backtest
from .base import ENGINE_OPTIONS, PAIRS, Strategy, carry_diff, register

MIN_LEG = 0.2
_SCANS: dict = {}   # (quarter start, hash of its formation data) -> qualifying spreads; the scan is the slow part
_BOOKS: dict = {}


def _scan(daily: pd.DataFrame, p0: pd.Timestamp, st: PT.PairsSettings) -> pd.DataFrame:
    day0 = p0.tz_convert("UTC").tz_localize(None) if p0.tzinfo is not None else p0   # daily is indexed by trading day
    form = daily[(daily.index >= day0 - pd.DateOffset(months=st.formation_months)) & (daily.index < day0)]
    key = (p0, int(pd.util.hash_pandas_object(form, index=True).sum()))
    if key not in _SCANS:
        c = PT.scan(form, form.index[0], form.index[-1]) if len(form) else pd.DataFrame(columns=["p", "half_life"])
        _SCANS[key] = c[(c["p"] < st.p_max) & c["half_life"].between(*st.half_life_days)] if len(c) else c
    return _SCANS[key]


def book(frames: dict, entry: float, stop: float, t0, t1) -> pd.DataFrame:
    """Position wanted after each hour's close (+1, -1 or 0), one column per pair, for the quarters covering [t0, t1]."""
    logp = pd.DataFrame({p: np.log(f["close"]) for p, f in frames.items()})
    key = (int(pd.util.hash_pandas_object(logp, index=True).sum()), entry, stop, t0, t1)
    if key in _BOOKS:
        return _BOOKS[key]
    st = PT.PairsSettings(entry_z=entry, stop_z=stop)
    daily = logp.groupby(trading_day(logp.index)).last().dropna(how="all")   # trading days, to the New York close
    vol = logp.diff().abs().rolling(24, min_periods=6).mean()   # hourly volatility, for the spread's own cost check
    net = np.zeros(logp.shape)
    col = {p: j for j, p in enumerate(logp.columns)}
    q0 = pd.Timestamp(t0.year, 3 * ((t0.month - 1) // 3) + 1, 1, tz="UTC")   # calendar quarters, so scans are shared
    for p0 in pd.date_range(q0, t1, freq=f"{st.trading_months}MS"):
        p1 = p0 + pd.DateOffset(months=st.trading_months)
        for row in _scan(daily, p0, st).itertuples():
            h = logp[[row.a, row.b]][(logp.index >= p0 - pd.Timedelta(hours=st.window_hours * 2)) & (logp.index < p1)]
            s = h[row.a] - row.beta * h[row.b]
            z = ((s - s.rolling(st.window_hours).mean()) / s.rolling(st.window_hours).std()).to_numpy()
            keep = np.asarray(h.index >= p0)
            if not keep.any():
                continue
            first = logp.index.get_loc(h.index[keep][0])
            v = vol.loc[h.index[keep]]
            _, trades = PT.trade_spread(h[row.a].to_numpy()[keep], h[row.b].to_numpy()[keep], row.beta, z[keep],
                                        v[row.a].fillna(0).to_numpy(), v[row.b].fillna(0).to_numpy(), st)
            gross = 1 + abs(row.beta)
            for t in trades:   # decided at entry_i's close, held until exit_i's close
                a, b = first + t["entry_i"], first + t["exit_i"]
                net[a:b, col[row.a]] += t["side"] / gross
                net[a:b, col[row.b]] -= t["side"] * row.beta / gross
    out = pd.DataFrame(np.where(np.abs(net) >= MIN_LEG, np.sign(net), 0).astype(np.int8), index=logp.index,
                       columns=logp.columns)
    if len(_BOOKS) > 64:
        _BOOKS.clear()
    _BOOKS[key] = out
    return out


@dataclass(frozen=True)
class PairsTrading(Strategy):
    def backtest(self, market, frames, pair, params, rates, i0, i1, **options):
        ix = frames[pair].index
        sig = book(frames, *params, ix[i0], ix[i1 - 1])[pair].to_numpy()
        engine_kw = {k: options[k] for k in ENGINE_OPTIONS if k in options}
        return run_backtest(market, pair, sig, i0, i1, carry_diff_pct=carry_diff(pair, rates), **engine_kw)


register(PairsTrading(
    key="pairs", name="Pairs trading", short="Pairs",
    description=("Each quarter, finds the pairs whose prices moved together over the past year (cointegration), and "
                 "trades their spread back to its mean: short it when stretched up, long when stretched down, out at "
                 "the mean or at a stop. Each pair holds what its spreads add up to."),
    param_names=("entry z", "stop z"), grid=tuple((e, s) for e in (1.0, 1.25, 1.5) for s in (2.0, 3.0)),
    default=(1.25, 2.0), pairs=PAIRS,
    no_trade_hint="no spread it is in was cointegrated, or its legs cancelled out",
    notes=(("Pairs trading", "Spreads picked each quarter on the past 12 months only; z-score over 20 days; a leg under "
                             "a fifth of a unit is not traded."),),
    order=45))
