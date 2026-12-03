"""Pairs trading on cointegrated currencies, every price taken against the US dollar (USD as the base).

1. Scan. Each currency is the price of one dollar in it (USD/EUR, USD/JPY, ...; EUR/USD is inverted). For every two
   currencies, an Engle-Granger test on daily log prices over a formation window: regress A on B, test the residual
   for a unit root. A p-value under 5% (and a half-life of mean reversion between 1 and 60 days) qualifies.
2. Trade, walk-forward. Each quarter, pairs are picked and their hedge ratio beta fixed on the previous 12 months
   only; they are then traded on hourly bars for the next three months. The spread is log A - beta log B, as a
   z-score over the trailing 20 days. Entry at |z| >= 1.25 (short the spread when it is high, long when low); exit
   when it reverts to 0, or a stop when it stretches to |z| >= 2; a trailing stop on the trade's own P&L locks gains
   once it has made some. After a stop the pair waits until |z| is back under the entry level.
3. Costs. Each leg pays commission plus volatility-scaled slippage, as in the rest of the project. A pair that trades
   so often that costs eat more than half its gross P&L, or more than 4 round trips a month, is flagged.
4. Pressure. The z-scores of the spreads in the book, summed per currency (a spread above its mean pulls its first
   currency down and its second up): a daily feature for the models (fxsim.features), from walk-forward picks only.
HKD is left out of the trading: its peg makes any spread with it a bet on the other currency alone.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .tradingday import trading_day

QUOTED_PER_USD = {"EUR": False, "GBP": False, "AUD": False}   # quoted as XXXUSD; the rest as USDXXX
NO_TRADE = ("HKD",)


def _utc(x) -> pd.Timestamp:
    x = pd.Timestamp(x)
    return x.tz_localize("UTC") if x.tzinfo is None else x.tz_convert("UTC")


def _day(x) -> pd.Timestamp:
    """A date with no time zone, to compare with daily series indexed by trading day (fxsim.tradingday)."""
    x = pd.Timestamp(x)
    return (x.tz_convert("UTC").tz_localize(None) if x.tzinfo is not None else x).normalize()


def usd_base(prices: dict[str, pd.Series]) -> pd.DataFrame:
    """{pair name: closes} -> log price of one dollar in each currency, one column per currency."""
    out = {}
    for pair, s in prices.items():
        if pair.startswith("USD"):
            out[pair[3:]] = np.log(s)
        elif pair.endswith("USD"):
            out[pair[:3]] = -np.log(s)
    return pd.DataFrame(out).sort_index()


def engle_granger(a: np.ndarray, b: np.ndarray) -> dict:
    """OLS a = alpha + beta b, the residual's ADF p-value (MacKinnon), and its half-life in bars."""
    from statsmodels.tsa.stattools import coint
    X = np.column_stack([np.ones_like(b), b])
    alpha, beta = np.linalg.lstsq(X, a, rcond=None)[0]
    e = a - alpha - beta * b
    p = float(coint(a, b, trend="c", autolag="aic")[1])
    lag = np.polyfit(e[:-1], np.diff(e), 1)[0]   # de = lambda e + c
    half = float(-np.log(2) / lag) if lag < 0 else np.inf
    return {"alpha": float(alpha), "beta": float(beta), "p": p, "half_life": half}


def scan(daily: pd.DataFrame, start, end) -> pd.DataFrame:
    """Every two currencies over [start, end] of daily log prices."""
    ix = daily.index.tz_convert("UTC").tz_localize(None) if daily.index.tz is not None else daily.index
    d = daily[(ix >= _day(start)) & (ix <= _day(end))]
    rows = []
    cols = list(d.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            x = d[[a, b]].dropna()
            if len(x) < 150:
                continue
            r = engle_granger(x[a].to_numpy(), x[b].to_numpy())
            rows.append({"a": a, "b": b, "days": len(x), **r})
    return pd.DataFrame(rows).sort_values("p").reset_index(drop=True)


@dataclass(frozen=True)
class PairsSettings:
    entry_z: float = 1.25
    stop_z: float = 2.0
    exit_z: float = 0.0          # take profit when z gets back to this side of the mean
    window_hours: int = 480      # z-score window (20 trading days)
    trail_pct: float = 0.5       # trailing stop on the trade's P&L, % of gross notional, once it is in profit
    formation_months: int = 12
    trading_months: int = 3
    p_max: float = 0.05
    half_life_days: tuple = (1.0, 60.0)
    commission_pct: float = 0.01
    slip_vol_mult: float = 0.05
    max_trips_month: float = 4.0  # more round trips a month than this flags the pair


def trade_spread(a: np.ndarray, b: np.ndarray, beta: float, z: np.ndarray, vol_a: np.ndarray, vol_b: np.ndarray,
                 st: PairsSettings) -> tuple[np.ndarray, list]:
    """Hourly returns on gross notional (|1| + |beta|) of one spread, and its trades. a, b: log prices."""
    n = len(a)
    ret = np.zeros(n)
    trades = []
    pos, peak, pnl, wait, start, paid = 0, 0.0, 0.0, False, 0, 0.0
    gross = 1.0 + abs(beta)
    comm = st.commission_pct / 100

    def cost(i):
        return (2 * comm + st.slip_vol_mult * (vol_a[i] + abs(beta) * vol_b[i])) / gross

    for i in range(1, n):
        if pos:
            r = pos * ((a[i] - a[i - 1]) - beta * (b[i] - b[i - 1])) / gross
            ret[i] += r
            pnl += r
            peak = max(peak, pnl)
            reason = None
            if (pos > 0 and z[i] >= -st.exit_z) or (pos < 0 and z[i] <= st.exit_z):
                reason = "reverted"
            elif abs(z[i]) >= st.stop_z:
                reason, wait = "stop", True
            elif peak > st.trail_pct / 100 and pnl < peak - st.trail_pct / 100:
                reason = "trailing stop"
            if reason:
                c = cost(i)
                ret[i] -= c
                trades.append({"entry_i": start, "exit_i": i, "side": pos, "pnl": pnl - c - paid, "cost": c + paid,
                               "reason": reason})
                pos = 0
            continue
        if wait and abs(z[i]) < st.entry_z:
            wait = False
        if not wait and np.isfinite(z[i]) and abs(z[i]) >= st.entry_z and abs(z[i]) < st.stop_z:
            pos = -1 if z[i] > 0 else 1
            paid = cost(i)
            ret[i] -= paid
            pnl, peak, start = 0.0, 0.0, i
    if pos:   # still open when the window ends: recorded without an exit cost, so callers see every holding
        trades.append({"entry_i": start, "exit_i": n - 1, "side": pos, "pnl": pnl - paid, "cost": paid,
                       "reason": "period end"})
    return ret, trades


def backtest(hourly: pd.DataFrame, daily: pd.DataFrame, start, end, st: PairsSettings = PairsSettings()) -> dict:
    """Walk-forward pairs book from start to end. hourly, daily: log price of a dollar in each currency."""
    t0, t1 = _utc(start), _utc(end)
    vol = hourly.diff().abs().rolling(24, min_periods=6).mean()   # hourly volatility for slippage
    periods = pd.date_range(t0, t1, freq=f"{st.trading_months}MS")
    rets, trades, picks, hours, pull = {}, [], [], {}, {}
    for p0 in periods:
        p1 = min(p0 + pd.DateOffset(months=st.trading_months), t1)
        f0 = p0 - pd.DateOffset(months=st.formation_months)
        cand = scan(daily[[c for c in daily if c in hourly and c not in NO_TRADE]], f0, p0 - pd.Timedelta(days=1))
        cand = cand[(cand["p"] < st.p_max) & cand["half_life"].between(*st.half_life_days)]
        for row in cand.itertuples():
            h = hourly[[row.a, row.b]].dropna()
            h = h[(h.index >= p0 - pd.Timedelta(hours=st.window_hours * 2)) & (h.index < p1)]
            s = h[row.a] - row.beta * h[row.b]
            z = ((s - s.rolling(st.window_hours).mean()) / s.rolling(st.window_hours).std()).to_numpy()
            keep = np.asarray(h.index >= p0)
            idx = h.index[keep]
            v = vol.reindex(idx)
            r, tr = trade_spread(h[row.a].to_numpy()[keep], h[row.b].to_numpy()[keep], row.beta, z[keep],
                                 v[row.a].fillna(0).to_numpy(), v[row.b].fillna(0).to_numpy(), st)
            name = f"{row.a}/{row.b}"
            rets.setdefault(name, []).append(pd.Series(r, index=idx))
            zz = pd.Series(z[keep], index=idx).clip(-4, 4).fillna(0.0)   # a spread above its mean pulls A down, B up
            pull.setdefault(row.a, []).append(-zz)
            pull.setdefault(row.b, []).append(np.sign(row.beta) * zz)
            hours[name] = hours.get(name, 0) + len(idx)
            trades += [{"pair": name, "entry": idx[t["entry_i"]], "exit": idx[t["exit_i"]], "side": t["side"],
                        "pnl_pct": 100 * t["pnl"], "cost_pct": 100 * t["cost"], "reason": t["reason"]} for t in tr]
            picks.append({"from": p0.date(), "pair": name, "beta": row.beta, "p": row.p, "half_life_days": row.half_life})
    R = pd.DataFrame({k: pd.concat(v) for k, v in rets.items()}).sort_index().fillna(0.0) if rets else pd.DataFrame()
    T = pd.DataFrame(trades, columns=["pair", "entry", "exit", "side", "pnl_pct", "cost_pct", "reason"])
    P = pd.DataFrame({c: pd.concat(v).groupby(level=0).sum() for c, v in pull.items()}).sort_index().fillna(0.0)
    return {"returns": R, "trades": T, "picks": pd.DataFrame(picks), "settings": st, "summary": summarize(R, T, st, hours),
            "pressure": P.groupby(trading_day(P.index)).last().dropna(how="all") if len(P) else P}


def summarize(R: pd.DataFrame, T: pd.DataFrame, st: PairsSettings, hours: dict) -> pd.DataFrame:
    """Per pair: trades, round trips per month in the book, hit rate, net P&L and costs (% of gross notional, summed
    over trades), costs' share of the gross, and the too-many-trades flag."""
    if R.empty:
        return pd.DataFrame()
    rows = []
    for name in R.columns:
        t = T[T["pair"] == name]
        months = max(hours.get(name, 0) / (24 * 21), 1e-9)
        net, costs = float(t["pnl_pct"].sum()), float(t["cost_pct"].sum())
        gross = net + costs
        rows.append({"pair": name, "months_in_book": months, "trades": len(t), "trips_per_month": len(t) / months,
                     "hit_rate": float((t["pnl_pct"] > 0).mean()) if len(t) else np.nan,
                     "gross_pct": gross, "costs_pct": costs, "net_pct": net,
                     "cost_share": costs / gross if gross > 0 else np.inf})
    out = pd.DataFrame(rows)
    out["flag"] = np.where((out["trips_per_month"] > st.max_trips_month) | (out["cost_share"] > 0.5),
                           "too many trades for the costs", "")
    return out.sort_values("net_pct", ascending=False).reset_index(drop=True)


def book_returns(R: pd.DataFrame) -> pd.Series:
    """Hourly return of the book: the spreads open each hour share the capital equally."""
    if R.empty:
        return pd.Series(dtype=float)
    active = R.ne(0).sum(axis=1).clip(lower=1)
    return R.sum(axis=1) / active
