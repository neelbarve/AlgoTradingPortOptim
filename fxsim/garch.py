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

Options (the research note's improvements, fxsim.improve): Student-t errors; a monthly refit on a trailing window
of the estimation period's length (the order BIC picked is kept); DCC(1,1) correlations instead of constant ones;
mean forecasts shrunk by how well their mean is measured; the strategies' direction with GARCH sizing; moving only
part of the way to the new weights. Bars shorter than an hour (15 or 30 minutes) come from the 5-minute files.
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
    dist: str = "normal"        # "t": Student-t errors
    refit: bool = False         # refit monthly on a trailing window as long as the estimation period
    dcc: bool = False           # DCC(1,1) correlations instead of constant ones
    shrink: bool = False        # scale each mean forecast by t^2 / (1 + t^2) of its fitted mean
    partial: float = 1.0        # how far towards the new weights a rebalance moves (1 = all the way)


def _bars(close: pd.Series, bar_hours: int) -> pd.Series:
    """Closes on bars of bar_hours, indexed by the time the bar's last hour closes (when it is known)."""
    if bar_hours <= 1:   # an hour, or finer bars already made (fxsim.history.bars)
        return close
    b = close.resample(f"{bar_hours}h", label="left", closed="left").last().dropna()
    return b.set_axis(b.index + pd.Timedelta(hours=bar_hours - 1))


def fit_pair(r_bp: pd.Series, dist: str = "normal", orders=ORDERS) -> dict:
    """Every AR(1)-GARCH(p,q) in `orders` (p and q in 1..3 by default), on returns in basis points; the lowest BIC wins."""
    from arch import arch_model
    table, best = [], None
    for p, q in orders:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = arch_model(r_bp, mean="AR", lags=1, vol="GARCH", p=p, q=q, dist=dist, rescale=False).fit(disp="off")
        table.append({"p": p, "q": q, "bic": float(res.bic), "loglik": float(res.loglikelihood)})
        if best is None or res.bic < best[0].bic:
            best = (res, p, q)
    res, p, q = best
    v = res.params.to_numpy()
    return {"p": p, "q": q, "bic": float(res.bic), "table": table, "mu": float(v[0]), "phi": float(v[1]),
            "omega": float(v[2]), "alpha": v[3:3 + p].astype(float), "beta": v[3 + p:3 + p + q].astype(float),
            "t_mu": float(res.tvalues.iloc[0]), "params": {k: float(x) for k, x in res.params.items()}}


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


def _std_resid(series: dict) -> pd.DataFrame:
    return pd.DataFrame({pr: pd.Series(s["eps"] / np.sqrt(s["sig2"]), index=s["t"]) for pr, s in series.items()})


def fit_dcc(z: np.ndarray) -> tuple[float, float]:
    """DCC(1,1) parameters (a, b) by maximum likelihood on standardized residuals (rows: bars, columns: pairs):
    Q_t = (1-a-b) Qbar + a z_{t-1} z_{t-1}^T + b Q_{t-1}, and R_t is Q_t scaled to a correlation matrix."""
    from scipy.optimize import minimize
    qbar = z.T @ z / len(z)

    def nll(x):
        a, b = x
        if a < 0 or b < 0 or a + b >= 0.999:
            return 1e12
        q, ll = qbar.copy(), 0.0
        for zt in z:
            d = 1 / np.sqrt(np.diag(q))
            r = q * np.outer(d, d)
            ll += np.linalg.slogdet(r)[1] + zt @ np.linalg.solve(r, zt)
            q = (1 - a - b) * qbar + a * np.outer(zt, zt) + b * q
        return 0.5 * ll
    res = minimize(nll, [0.02, 0.95], method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-2, "maxiter": 120})
    return float(res.x[0]), float(res.x[1])


def dcc_path(z: np.ndarray, qbar: np.ndarray, a: float, b: float) -> np.ndarray:
    """R_t for every row of z, each known before that row's shock (built from the rows before it)."""
    out = np.empty((len(z), *qbar.shape))
    q = qbar.copy()
    for t, zt in enumerate(z):
        d = 1 / np.sqrt(np.diag(q))
        out[t] = q * np.outer(d, d)
        q = (1 - a - b) * qbar + a * np.outer(zt, zt) + b * q
    return out


def fit_book(frames: dict, est_range, bar_hours: float = 1, dist: str = "normal", refit: bool = False,
             dcc: bool = False, sim_range=None) -> dict:
    """Step 1: each pair fitted on the estimation period and run forward over all the data, and the correlation of
    the standardized residuals over the estimation period. With refit, the models are fitted again at the start of
    every month of sim_range on the trailing window (as long as the estimation period), each run forward to the next
    refit. With dcc, the correlation moves (DCC(1,1), fitted on the estimation period's last 3,000 bars).
    frames: each pair's hourly frame, or a frame of finer closes already stamped as fxsim.history.bars does."""
    e0, e1 = (pd.Timestamp(d, tz="UTC") for d in est_range)
    e1 = e1 + pd.Timedelta(days=1)
    models, series, rets = {}, {}, {}
    for pr in frames:
        bars = _bars(frames[pr]["close"], bar_hours)
        r = (np.log(bars).diff() * BP).dropna()
        m = fit_pair(r[(r.index >= e0) & (r.index < e1)], dist)
        eps, sig2 = run_filter(r.to_numpy(), m)
        models[pr], rets[pr] = m, r
        series[pr] = {"t": r.index, "r": r.to_numpy(), "eps": eps, "sig2": sig2}
    z = _std_resid(series)
    corr = z[(z.index >= e0) & (z.index < e1)].dropna().corr()
    segments = [(None, models, series, corr)]
    if refit and sim_range is not None:
        span = e1 - e0
        first = pd.Timestamp(sim_range[0], tz="UTC")
        end = pd.Timestamp(sim_range[1], tz="UTC") + pd.Timedelta(days=1)
        starts = sorted({first, *pd.date_range(first, end, freq="MS", inclusive="left")})
        for a, b in zip(starts, starts[1:] + [end]):
            ms, ss = {}, {}
            for pr, r in rets.items():
                m = fit_pair(r[(r.index >= a - span) & (r.index < a)], dist, [(models[pr]["p"], models[pr]["q"])])
                part = r[(r.index >= a - span) & (r.index < b)]
                eps, sig2 = run_filter(part.to_numpy(), m)
                ms[pr], ss[pr] = m, {"t": part.index, "r": part.to_numpy(), "eps": eps, "sig2": sig2}
            zz = _std_resid(ss)
            segments.append((a, ms, ss, zz[zz.index < a].dropna().corr()))
    out = {"models": models, "series": series, "corr": corr, "bar_hours": bar_hours, "segments": segments, "dcc": None}
    if dcc:
        zz = z.dropna()
        ze = zz[(zz.index >= e0) & (zz.index < e1)].to_numpy()[-3000:]
        a, b = fit_dcc(ze)
        out["dcc"] = {"a": a, "b": b, "t": zz.index, "R": dcc_path(zz.to_numpy(), ze.T @ ze / len(ze), a, b)}
    return out


def run_garch_book(market, frames: dict, rates: dict, est_range, sim_range, *, capital: float, leverage_cap: float,
                   commission_pct: float, slip_vol_mult: float, trail_pct: float,
                   settings: GarchSettings = GarchSettings(), fitted: dict | None = None,
                   direction: pd.DataFrame | None = None) -> dict:
    """The book over sim_range. fitted: fit_book's result for the same data and options, to skip the fitting.
    direction: each pair's net position in another book (columns: pairs); when given, the book takes each pair's
    side from it and uses the GARCH forecasts only for size."""
    index = market.index
    pairs = list(frames)
    s0, s1 = market.window(*sim_range)

    fitted = fitted or fit_book(frames, est_range, settings.bar_hours, settings.dist, settings.refit, settings.dcc,
                                sim_range)
    segments = fitted.get("segments") or [(None, fitted["models"], fitted["series"], fitted["corr"])]
    seg_start = [pd.Timestamp.min.tz_localize("UTC") if a is None else a for a, *_ in segments]
    dcc = fitted.get("dcc")
    steps = max(1, round(24 / settings.bar_hours))
    if direction is not None:
        direction = np.sign(direction.reindex(columns=pairs, fill_value=0.0))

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
            _, models, series, corr = segments[int(np.searchsorted(seg_start, index[i], side="right")) - 1]
            corr = corr.to_numpy()
            if dcc is not None:
                corr = dcc["R"][max(int(dcc["t"].searchsorted(index[i - 1], side="right")) - 1, 0)]
            mu, sd = np.zeros(k), np.zeros(k)
            for j, pr in enumerate(pairs):
                s = series[pr]
                t = int(s["t"].searchsorted(index[i - 1], side="right")) - 1
                mean, var = forecast(models[pr], s["r"][t], s["eps"], s["sig2"], t, steps)
                if settings.shrink:
                    mean *= models[pr]["t_mu"] ** 2 / (1 + models[pr]["t_mu"] ** 2)
                mu[j], sd[j] = mean / BP, np.sqrt(var) / BP
            if direction is not None:   # the other book's side, at one unit of risk per pair
                at = int(direction.index.searchsorted(index[i - 1], side="right")) - 1
                mu = (direction.iloc[at].to_numpy() if at >= 0 else np.zeros(k)) * sd
            cov = corr * np.outer(sd, sd)
            raw = np.linalg.solve(cov, mu) if mu.any() else np.zeros(k)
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
                if i != s0:
                    target = units + settings.partial * (target - units)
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
