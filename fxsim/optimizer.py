"""Portfolio optimizer over the open signals at one rebalance.

Weights are USD notional / equity, never negative. Reward is the weighted
per-trade expected return; risk is the per-trade standard deviation of the
mix, treating trades as independent (per-trade measurement gives no
correlations). Co-movement is handled through currency exposure instead: the
net exposure to any non-USD currency is capped (decision D3).
"""
import numpy as np
from scipy.optimize import linprog, minimize

OBJECTIVES = {
    "ratio": "Best Sharpe ratio, held at the leverage cap",
    "sortino": "Best Sortino ratio, held at the leverage cap",
    "max_return": "Highest expected return, at the leverage cap",
    "max_reward": "Most reward with risk under a cap",
    "min_risk": "Least risk with reward above a floor",
}
AT_CAP = ("ratio", "sortino", "max_return")  # objectives that hold the book at the leverage cap (decision D8)

_SCALE = 1e4  # work in basis points so the solver's tolerances bite


def portfolio_reward(w, mu):
    return float(np.dot(mu, w))


def portfolio_risk(w, sigma):
    return float(np.sqrt(np.sum((np.asarray(w) * sigma) ** 2)))


def _scale_to_limits(x, E, cap, expo_cap):
    """Largest multiple of mix x inside the leverage and currency-exposure caps."""
    k = cap / x.sum()
    if E.size:
        worst = np.abs(E @ x).max()
        if worst * k > expo_cap:
            k = expo_cap / worst
    return x * k


def _solve_max_return(m, E, cap, expo_cap):
    """The most expected return the caps allow: a linear program, so the answer is exact (a corner: the cap goes to
    the best signals, as far as the currency cap lets each one go)."""
    n = len(m)
    A, b = [np.ones(n)], [cap]
    if E.size:
        A += list(E) + list(-E)
        b += [expo_cap] * (2 * E.shape[0])
    res = linprog(-m, A_ub=np.array(A), b_ub=np.array(b), bounds=[(0.0, cap)] * n, method="highs")
    return np.clip(res.x, 0.0, cap) if res.success else _scale_to_limits(np.where(m == m.max(), 1.0, 0.0), E, cap, expo_cap)


def _solve_max_reward(m, s, wc, E, cap, expo_cap, risk_cap, slip, x0):
    def cost(x):
        return float(np.sum(slip * np.sqrt((x - wc) ** 2 + 1e-14)))

    cons = [{"type": "ineq", "fun": lambda x: cap - x.sum()}]
    if E.size:
        cons.append({"type": "ineq", "fun": lambda x: expo_cap - E @ x})
        cons.append({"type": "ineq", "fun": lambda x: expo_cap + E @ x})
    if np.isfinite(risk_cap):
        cons.append({"type": "ineq", "fun": lambda x: 1.0 - np.sqrt(np.sum((x * s) ** 2) + 1e-18) / risk_cap})
    res = minimize(
        lambda x: -(m @ x - cost(x)) * _SCALE, x0,
        bounds=[(0.0, cap)] * len(m), constraints=cons, method="SLSQP",
        options={"ftol": 1e-10, "maxiter": 300},
    )
    x = np.clip(res.x, 0.0, cap)
    ok = bool(res.success) and x.sum() <= cap * (1 + 1e-6)
    return (x if ok else x0), cost


def optimize_weights(
    mu: np.ndarray,
    sigma: np.ndarray,
    w_cur: np.ndarray,
    E: np.ndarray,
    *,
    cap: float,
    expo_cap: float,
    objective: str,
    risk_cap: float,
    reward_floor: float,
    slip: float,
    allowed: np.ndarray | None = None,
    downside: np.ndarray | None = None,
) -> tuple[np.ndarray, dict]:
    """Weights for the open signals.

    mu, sigma: per-trade expected (excess) return and standard deviation. mu is
    after costs, so it already pays for a trade's entry and exit.
    w_cur: current weights. E: rows = non-USD currencies, columns = signals,
    entries +1 / -1 / 0 for the signal's exposure to that currency.
    slip: trading cost per unit of weight changed (a number, or one per signal).
    It is charged only on positions already held (w_cur > 0), since a new
    position's entry cost is already in mu.
    downside: per-trade downside deviation after costs and cash, for "sortino".
    """
    n = len(mu)
    w = np.zeros(n)
    info = {"unreachable": False, "note": "", "reward": 0.0, "risk": 0.0}
    ok = (mu > 0) & np.isfinite(sigma) & (sigma > 0)
    if objective == "sortino":
        dn = np.full(n, np.nan) if downside is None else np.asarray(downside, dtype=float)
        ok &= np.isfinite(dn)
    if allowed is not None:
        ok &= allowed
    if not ok.any():
        info["note"] = "no open signal has a positive expected return"
        return w, info

    idx = np.where(ok)[0]
    m, s, wc, Ee = mu[idx], sigma[idx], w_cur[idx], E[:, idx]
    slip = np.broadcast_to(np.asarray(slip, dtype=float), (n,))[idx]  # cost per unit of weight traded
    slip = np.where(wc > 0, slip, 0.0)  # new positions: entry cost already in mu
    mix = m / s**2  # best Sharpe mix when trades are independent
    at_cap = _scale_to_limits(mix, Ee, cap, expo_cap)

    if objective == "ratio":
        x = at_cap
    elif objective == "sortino":
        # Best Sortino mix when trades are independent: weights in proportion to mu / downside², at the cap. A signal
        # whose trades never fell short (downside 0) has no downside to weigh, so it takes the cap first.
        d = np.maximum(dn[idx], 1e-12)
        x = _scale_to_limits(m / d**2, Ee, cap, expo_cap)
    elif objective == "max_return":
        x = _solve_max_return(m, Ee, cap, expo_cap)
    elif objective == "max_reward":
        x0 = at_cap.copy()
        r0 = portfolio_risk(x0, s)
        if r0 > risk_cap:
            x0 *= 0.95 * risk_cap / r0
        x, _ = _solve_max_reward(m, s, wc, Ee, cap, expo_cap, risk_cap, slip, x0)
    elif objective == "min_risk":
        # Highest reward reachable at all; if it misses the floor, flag it.
        x_top, cost = _solve_max_reward(m, s, wc, Ee, cap, expo_cap, np.inf, slip, at_cap)
        if m @ x_top - cost(x_top) < reward_floor:
            info["unreachable"] = True
            info["note"] = "reward floor is above anything the open signals can reach; positions kept"
            w = w_cur.copy()
            info["reward"], info["risk"] = portfolio_reward(w, mu), portfolio_risk(w[idx], s)
            return w, info
        cons = [
            {"type": "ineq", "fun": lambda x: cap - x.sum()},
            {"type": "ineq", "fun": lambda x: (m @ x - cost(x) - reward_floor) * _SCALE},
        ]
        if Ee.size:
            cons.append({"type": "ineq", "fun": lambda x: expo_cap - Ee @ x})
            cons.append({"type": "ineq", "fun": lambda x: expo_cap + Ee @ x})
        res = minimize(
            lambda x: np.sqrt(np.sum((x * s) ** 2) + 1e-18) * _SCALE, x_top,
            bounds=[(0.0, cap)] * len(m), constraints=cons, method="SLSQP",
            options={"ftol": 1e-10, "maxiter": 300},
        )
        x = np.clip(res.x, 0.0, cap) if res.success else x_top
    else:
        raise KeyError(objective)

    x = np.where(x < 1e-6, 0.0, x)
    w[idx] = x
    info["reward"], info["risk"] = portfolio_reward(x, m), portfolio_risk(x, s)
    return w, info


def equal_split(mu, sigma, w_cur, E, *, cap: float, **_) -> tuple[np.ndarray, dict]:
    """The blind book's sizing: the leverage cap shared equally among the open signals. No estimate is used, and
    opposite signals on one pair are both kept (they net out in the account)."""
    n = len(mu)
    return np.full(n, cap / n) if n else np.zeros(0), {"unreachable": False, "note": "equal split", "reward": 0.0, "risk": 0.0}


def frontier(mu, sigma, E, *, cap, expo_cap, points: int = 25) -> tuple[np.ndarray, np.ndarray]:
    """Efficient frontier (risk, reward) for one set of open signals: after-cost expected returns, with no charge for
    changing weights. For each reward from zero up to the most the caps allow (an exact linear program), the least
    risk that reaches it (a quadratic program with linear constraints, which the solver handles reliably). A point the
    solver can't settle is left out rather than drawn wrong, and the points come back in order of risk."""
    ok = (mu > 0) & np.isfinite(sigma) & (sigma > 0)
    if not ok.any():
        return np.zeros(1), np.zeros(1)
    m, s, Ee = mu[ok], sigma[ok], E[:, ok]
    top = _solve_max_return(m, Ee, cap, expo_cap)
    r_top = float(m @ top)
    base = [{"type": "ineq", "fun": lambda x: cap - x.sum()}]
    if Ee.size:
        base += [{"type": "ineq", "fun": lambda x: expo_cap - Ee @ x}, {"type": "ineq", "fun": lambda x: expo_cap + Ee @ x}]
    risks, rewards = [0.0], [0.0]
    # Evenly spaced rewards, plus the best-Sharpe mix's own reward, so the bend where the leverage cap starts to bind
    # (where that objective's choice sits) is drawn exactly.
    sharpe = float(m @ _scale_to_limits(m / s**2, Ee, cap, expo_cap))
    for target in sorted({*np.linspace(0.0, r_top, points)[1:], min(sharpe, r_top)}):
        cons = base + [{"type": "ineq", "fun": lambda x, t=target: (m @ x - t) * _SCALE}]
        x0 = top * (target / r_top)   # reaches the target inside every cap: a feasible start
        res = minimize(lambda x: float(np.sum((x * s * _SCALE) ** 2)), x0, bounds=[(0.0, cap)] * len(m),
                       constraints=cons, method="SLSQP", options={"ftol": 1e-10, "maxiter": 500})
        x = np.clip(res.x, 0.0, cap)
        # SLSQP often reports "positive directional derivative" at a solution it can't polish further; what counts is
        # that the answer meets the target and the caps.
        fits = (m @ x >= target - 1e-8 and x.sum() <= cap * (1 + 1e-6)
                and (not Ee.size or np.abs(Ee @ x).max() <= expo_cap * (1 + 1e-6)))
        if not fits:
            continue
        risks.append(portfolio_risk(x, s))
        rewards.append(portfolio_reward(x, m))
    order = np.argsort(risks, kind="stable")
    return np.array(risks)[order], np.array(rewards)[order]
