"""A time-series book: AR(1)-GARCH(p,q) forecasts per pair, combined by mean-variance optimization, rebalanced daily.

1. Model. Each pair's bar returns (hourly by default; bar_hours resamples the hourly closes to longer bars) get an
   AR(1) mean and a GARCH(p,q) variance, fitted by maximum likelihood over the estimation period for every
   p, q in 1..3; the order with the lowest BIC is kept. Here p counts the lagged squared shocks and q the lagged
   variances (sigma2_t = omega + sum alpha_i eps2_{t-i} + sum beta_j sigma2_{t-j}). The parameters stay fixed after
   the estimation period; the model is only run forward on the new data, so nothing from the future is used.
2. Forecasts. Once a day each pair's expected return and variance over the next day are summed from the model's
   step-ahead forecasts. Pairs are joined by the correlation of their standardized residuals over the estimation
   period (constant conditional correlation): Sigma = D R D.
3. Weights. Mean-variance: w proportional to inverse(Sigma) mu, scaled to a target daily volatility and cut to the
   leverage cap. The position is changed only when the new weights differ from the held ones by more than a band
   (the sum of absolute weight changes), so small changes do not pay transaction costs for nothing.
4. Trading. As everywhere in the project: costs are commission plus slippage proportional to the pair's hourly
   volatility, carry accrues on the notional held, idle equity earns the USD rate, and each position has the trailing
   stop, checked inside every hour. A stopped pair stays flat until a daily check trades it again.
"""
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import currencies
from .measures import drawdown_series
from .rates import cash_rate, per_bar

ORDERS = tuple((p, q) for p in (1, 2, 3) for q in (1, 2, 3))
BP = 1e4   # the models work in basis points, a scale the optimizer handles well


@dataclass(frozen=True)
class GarchSettings:
    bar_hours: int = 1          # bar length the models are fitted on (1, 2, 4, ...); the account still trades hourly
    target_vol: float = 0.006   # daily volatility the weights are scaled to (0.6% a day, about 9.5% a year)
    band: float = 0.30          # rebalance only when the weights move by more than this (sum of |change|, x equity)
    check_hour: int = 21        # the daily check, UTC (21:00 is about the New York close)


def _bars(close: pd.Series, bar_hours: int) -> pd.Series:
    """Closes on bars of bar_hours, indexed by the time the bar's last hour closes (when it is known)."""
    if bar_hours <= 1:
        return close
    b = close.resample(f"{bar_hours}h", label="left", closed="left").last().dropna()
    return b.set_axis(b.index + pd.Timedelta(hours=bar_hours - 1))


def fit_pair(r_bp: pd.Series) -> dict:
    """Every AR(1)-GARCH(p,q), p and q in 1..3, on returns in basis points; the lowest BIC wins."""
    from arch import arch_model
    table, best = [], None
    for p, q in ORDERS:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = arch_model(r_bp, mean="AR", lags=1, vol="GARCH", p=p, q=q, dist="normal", rescale=False).fit(disp="off")
        table.append({"p": p, "q": q, "bic": float(res.bic), "loglik": float(res.loglikelihood)})
        if best is None or res.bic < best[0].bic:
            best = (res, p, q)
    res, p, q = best
    v = res.params.to_numpy()
    return {"p": p, "q": q, "bic": float(res.bic), "table": table, "mu": float(v[0]), "phi": float(v[1]),
            "omega": float(v[2]), "alpha": v[3:3 + p].astype(float), "beta": v[3 + p:3 + p + q].astype(float),
            "params": {k: float(x) for k, x in res.params.items()}}


def run_filter(r: np.ndarray, m: dict) -> tuple[np.ndarray, np.ndarray]:
    """The fitted model run over a return series: shocks eps_t and conditional variances sigma2_t (known at t-1)."""
    n, p, q = len(r), m["p"], m["q"]
    a, b = m["alpha"], m["beta"]
    eps = np.zeros(n)
    eps[1:] = r[1:] - m["mu"] - m["phi"] * r[:-1]
    sig2 = np.full(n, np.var(r))
    for t in range(max(p, q), n):
        sig2[t] = m["omega"] + a @ eps[t - p:t][::-1] ** 2 + b @ sig2[t - q:t][::-1]
    return eps, sig2


def forecast(m: dict, r_t: float, eps: np.ndarray, sig2: np.ndarray, t: int, steps: int) -> tuple[float, float]:
    """Expected return and variance summed over the next `steps` bars, standing at the close of bar t."""
    mu, phi = m["mu"], m["phi"]
    mean, x = 0.0, r_t
    for _ in range(steps):
        x = mu + phi * x
        mean += x
    p, q = m["p"], m["q"]
    e2 = list(eps[t - p + 1:t + 1] ** 2)        # known squared shocks, oldest first
    s2 = list(sig2[t - q + 1:t + 1])            # known variances, oldest first
    var = 0.0
    for _ in range(steps):
        nxt = m["omega"] + m["alpha"] @ np.array(e2[-p:][::-1]) + m["beta"] @ np.array(s2[-q:][::-1])
        var += nxt
        e2.append(nxt)                          # a future squared shock is expected to equal its variance
        s2.append(nxt)
    return mean, var


def fit_book(frames: dict, est_range, bar_hours: int = 1) -> dict:
    """Step 1: each pair fitted on the estimation period and run forward over all the data, and the correlation of
    the standardized residuals over the estimation period."""
    e0, e1 = (pd.Timestamp(d, tz="UTC") for d in est_range)
    e1 = e1 + pd.Timedelta(days=1)
    models, series = {}, {}
    for pr in frames:
        bars = _bars(frames[pr]["close"], bar_hours)
        r = (np.log(bars).diff() * BP).dropna()
        m = fit_pair(r[(r.index >= e0) & (r.index < e1)])
        eps, sig2 = run_filter(r.to_numpy(), m)
        models[pr] = m
        series[pr] = {"t": r.index, "r": r.to_numpy(), "eps": eps, "sig2": sig2}
    z = pd.DataFrame({pr: pd.Series(s["eps"] / np.sqrt(s["sig2"]), index=s["t"]) for pr, s in series.items()})
    corr = z[(z.index >= e0) & (z.index < e1)].dropna().corr()
    return {"models": models, "series": series, "corr": corr, "bar_hours": bar_hours}


def run_garch_book(market, frames: dict, rates: dict, est_range, sim_range, *, capital: float, leverage_cap: float,
                   commission_pct: float, slip_vol_mult: float, trail_pct: float,
                   settings: GarchSettings = GarchSettings(), fitted: dict | None = None) -> dict:
    """The book over sim_range. fitted: fit_book's result for the same data and bar length, to skip the fitting."""
    index = market.index
    pairs = list(frames)
    s0, s1 = market.window(*sim_range)

    fitted = fitted or fit_book(frames, est_range, settings.bar_hours)
    models, series, corr = fitted["models"], fitted["series"], fitted["corr"].to_numpy()
    steps = max(1, round(24 / settings.bar_hours))

    # 2. The account, hour by hour.
    k = len(pairs)
    P = [market.pairs[pr] for pr in pairs]
    dt = market.dt_years
    comm, trail = commission_pct / 100, trail_pct / 100
    cash = cash_rate(rates, len(index))
    carry = np.array([per_bar(rates[currencies(pr)[0]] - rates[currencies(pr)[1]], len(index)) / 100 for pr in pairs])
    day = (index - pd.Timedelta(hours=settings.check_hour)).normalize()

    units, mark, best = np.zeros(k), np.zeros(k), np.zeros(k)
    equity = float(capital)
    n = s1 - s0
    eq_path, gross_path = np.zeros(n), np.zeros(n)
    pos_path, pnl_path = np.zeros((n, k)), np.zeros((n, k))
    totals = {"price_pnl": 0.0, "carry": 0.0, "interest": 0.0, "slippage": 0.0, "commission": 0.0}
    fills, checks = [], []

    def fill(i, j, d_units, price, reason):
        traded = abs(d_units) * price * P[j].q_usd[i]
        slip, com = slip_vol_mult * P[j].vol[i] * traded, comm * traded
        fills.append({"time": index[i], "pair": pairs[j], "side": "buy" if d_units > 0 else "sell", "notional": traded,
                      "price": price, "slippage": slip, "commission": com, "reason": reason})
        totals["slippage"] += slip
        totals["commission"] += com
        return slip + com

    for i in range(s0, s1):
        bar = np.zeros(k)
        cost = 0.0
        # carry and cash interest for the time since the previous bar
        cr = units * mark * np.array([pa.q_usd[i - 1] for pa in P]) * carry[:, i - 1] * dt[i]
        bar += cr
        totals["carry"] += cr.sum()
        gross_prev = float(np.abs(units * mark * np.array([pa.q_usd[i - 1] for pa in P])).sum())
        interest = max(equity - gross_prev / leverage_cap, 0.0) * cash[i - 1] * dt[i]
        totals["interest"] += interest

        # the daily check, on what was known at the previous close; trades at this bar's open
        if i == s0 or day[i] != day[i - 1]:
            mu, sd = np.zeros(k), np.zeros(k)
            for j, pr in enumerate(pairs):
                s = series[pr]
                t = int(s["t"].searchsorted(index[i - 1], side="right")) - 1
                mean, var = forecast(models[pr], s["r"][t], s["eps"], s["sig2"], t, steps)
                mu[j], sd[j] = mean / BP, np.sqrt(var) / BP
            cov = corr * np.outer(sd, sd)
            raw = np.linalg.solve(cov, mu)
            risk = float(np.sqrt(raw @ cov @ raw))
            w = raw * (settings.target_vol / risk) if risk > 0 else np.zeros(k)
            if np.abs(w).sum() > leverage_cap:
                w *= leverage_cap / np.abs(w).sum()
            px = np.array([pa.open[i] for pa in P])
            q_now = np.array([pa.q_usd[i] for pa in P])
            w_now = units * px * q_now / equity
            change = float(np.abs(w - w_now).sum())
            trade = i == s0 or change > settings.band
            checks.append({"time": index[i], "traded": trade, "change": change,
                           **{f"w_{pr}": w[j] for j, pr in enumerate(pairs)},
                           **{f"mu_{pr}": mu[j] for j, pr in enumerate(pairs)},
                           **{f"vol_{pr}": sd[j] for j, pr in enumerate(pairs)}})
            if trade:
                target = w * equity / (px * q_now)
                for j in range(k):
                    d = target[j] - units[j]
                    if abs(d * px[j] * q_now[j]) < 1e-6 * equity:
                        continue
                    if units[j] != 0:   # value the old position up to the open before resizing
                        g = units[j] * (px[j] - mark[j]) * q_now[j]
                        bar[j] += g
                        totals["price_pnl"] += g
                    cost += fill(i, j, d, px[j], "rebalance")
                    if units[j] == 0 or np.sign(target[j]) != np.sign(units[j]):
                        best[j] = px[j]
                    units[j], mark[j] = target[j], px[j]

        # trailing stops inside the bar
        for j in range(k):
            if units[j] == 0 or trail <= 0:
                continue
            pa, side = P[j], np.sign(units[j])
            stop = best[j] * (1 - side * trail)
            hit = (side > 0 and pa.low[i] <= stop) or (side < 0 and pa.high[i] >= stop)
            if hit:
                price = min(pa.open[i], stop) if side > 0 else max(pa.open[i], stop)
                g = units[j] * (price - mark[j]) * pa.q_usd[i]
                bar[j] += g
                totals["price_pnl"] += g
                cost += fill(i, j, -units[j], price, "trailing stop")
                units[j] = 0.0
            else:
                best[j] = max(best[j], pa.high[i]) if side > 0 else min(best[j], pa.low[i])

        # value what is open at the close
        for j in range(k):
            if units[j] != 0:
                g = units[j] * (P[j].close[i] - mark[j]) * P[j].q_usd[i]
                bar[j] += g
                totals["price_pnl"] += g
                mark[j] = P[j].close[i]
        equity += bar.sum() + interest - cost
        notional = units * mark * np.array([pa.q_usd[i] for pa in P])
        eq_path[i - s0], gross_path[i - s0] = equity, np.abs(notional).sum()
        pos_path[i - s0] = notional / equity
        pnl_path[i - s0] = bar

    # costs belong to the pairs that paid them, as in the portfolio's pair P&L
    f = pd.DataFrame(fills, columns=["time", "pair", "side", "notional", "price", "slippage", "commission", "reason"])
    idx = index[s0:s1]
    pair_pnl = pd.DataFrame(pnl_path, index=idx, columns=pairs)
    if len(f):
        paid = (f["slippage"] + f["commission"]).groupby([f["time"], f["pair"]]).sum().unstack(fill_value=0.0)
        pair_pnl = pair_pnl.sub(paid.reindex(index=idx, columns=pairs, fill_value=0.0), fill_value=0.0)
    hourly = pd.DataFrame({"equity": eq_path, "gross_notional": gross_path}, index=idx)
    hourly["ret"] = hourly["equity"].pct_change().fillna(eq_path[0] / capital - 1.0)
    hourly["leverage"] = hourly["gross_notional"] / hourly["equity"]
    hourly["drawdown"] = drawdown_series(eq_path, capital)
    return {"hourly": hourly, "positions": pd.DataFrame(pos_path, index=idx, columns=pairs),
            "pair_pnl": pair_pnl.cumsum(), "fills": f, "checks": pd.DataFrame(checks), "totals": totals,
            "models": models, "corr": fitted["corr"], "settings": settings, "fitted": fitted}
