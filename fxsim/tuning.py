"""Strategy tuning: grid search with walk-forward optimization and K-fold cross-validation.

Each parameter set is backtested once over the whole tuning period. Its hourly
returns (pooled across the tuning pairs at equal notional) are then sliced into
training and test windows. Slicing lets a trade span a window boundary, so the
K-fold scheme drops an embargo of bars on each side of the test block.

The frozen set is walk-forward's next pick: the best set over the last
training window of the tuning period, the one walk-forward would trade next.
The walk-forward windows before it and the K-fold folds show how that way of
choosing holds up out of sample.

Sharpe and Sortino are measured above cash: in each window, the USD rate's
time-weighted average over that window's hours (`cash`: a constant yearly
rate, or the per-row rate and years since the previous row).
"""
import numpy as np
import pandas as pd

from .data import Market
from .measures import compute_measures, utility
from .rates import cash_rate, mean_rate
from .runner import backtest_returns
from .strategies import STRATEGIES


def returns_matrix(
    market: Market,
    frames: dict[str, pd.DataFrame],
    strategy_key: str,
    pairs: list[str],
    rates: dict,
    i0: int,
    i1: int,
    grid=None,
    **engine_kwargs,
) -> pd.DataFrame:
    """Hourly pooled returns: one column per parameter set in `grid` (the strategy's own grid if None)."""
    strat = STRATEGIES[strategy_key]
    out = {}
    for params in grid or strat.grid:
        pooled = np.zeros(i1 - i0)
        for pair in pairs:
            pooled += backtest_returns(market, frames, strategy_key, pair, params, rates, i0, i1, **engine_kwargs)
        out[strat.label(params)] = pooled / len(pairs)
    return pd.DataFrame(out, index=market.index[i0:i1])


def cash_over(cash, mask=None) -> float:
    """The cash rate over the rows in `mask` (all rows if None): a constant as given, else the time-weighted
    mean of the per-row rates."""
    if np.isscalar(cash):
        return float(cash)
    rate, years = cash
    return mean_rate(np.asarray(rate, dtype=float), np.asarray(years, dtype=float), mask)


def _score(r: np.ndarray, measure: str, cash: float) -> float:
    return compute_measures(r, cash_rate=cash)[measure]


def _best(R: pd.DataFrame, mask: np.ndarray, measure: str, cash=0.0) -> tuple[str, float]:
    """Parameter set with the best score on the masked rows."""
    best_label, best_value, best_u = R.columns[0], float("nan"), -np.inf
    c = cash_over(cash, mask)
    for label in R.columns:
        v = _score(R[label].to_numpy()[mask], measure, c)
        u = utility(v, measure)
        if u > best_u:
            best_label, best_value, best_u = label, v, u
    return best_label, best_value


def walk_forward(
    R: pd.DataFrame, measure: str, train_months: int, test_months: int, cash=0.0
) -> tuple[pd.DataFrame, pd.Series]:
    """Tune on a trailing window, test on the next block, roll forward.

    Returns the per-window table and the stitched out-of-sample return series.
    """
    idx = R.index
    rows, oos_parts = [], []
    start = idx[0]
    while True:
        train_end = start + pd.DateOffset(months=train_months)
        test_end = train_end + pd.DateOffset(months=test_months)
        train = np.asarray((idx >= start) & (idx < train_end))
        test = np.asarray((idx >= train_end) & (idx < test_end))
        if test.sum() < 24:
            break
        label, is_score = _best(R, train, measure, cash)
        test_r = R[label][test]
        rows.append(
            {
                "Train from": start.date(), "Train to": (train_end - pd.Timedelta(days=1)).date(),
                "Test from": train_end.date(), "Test to": idx[test][-1].date(),
                "Chosen parameters": label,
                "In-sample": is_score,
                "Out-of-sample": _score(test_r.to_numpy(), measure, cash_over(cash, test)),
            }
        )
        oos_parts.append(test_r)
        start = start + pd.DateOffset(months=test_months)
    oos = pd.concat(oos_parts) if oos_parts else pd.Series(dtype=float)
    return pd.DataFrame(rows), oos


def kfold(
    R: pd.DataFrame, measure: str, k: int, embargo_bars: int, cash=0.0
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """K contiguous folds; each is the test block once.

    Training data is everything else, minus `embargo_bars` on each side of the
    test block. Returns the per-fold table and a per-parameter-set table of
    test-fold scores.
    """
    n = len(R)
    edges = np.linspace(0, n, k + 1).astype(int)
    pos = np.arange(n)
    fold_rows = []
    per_param = {label: [] for label in R.columns}
    for f in range(k):
        a, b = edges[f], edges[f + 1]
        test = (pos >= a) & (pos < b)
        train = (pos < a - embargo_bars) | (pos >= b + embargo_bars)
        label, is_score = _best(R, train, measure, cash)
        c_test = cash_over(cash, test)
        for col in R.columns:
            per_param[col].append(_score(R[col].to_numpy()[test], measure, c_test))
        fold_rows.append(
            {
                "Fold": f + 1,
                "Test from": R.index[a].date(), "Test to": R.index[b - 1].date(),
                "Chosen parameters": label,
                "In-sample": is_score,
                "Out-of-sample": per_param[label][-1],
            }
        )
    param_rows = []
    for label, scores in per_param.items():
        arr = np.array(scores, dtype=float)
        ok = np.isfinite(arr)
        param_rows.append(
            {
                "Parameters": label,
                "Mean test-fold score": float(arr[ok].mean()) if ok.any() else float("nan"),
                "Worst fold": float(min(arr[ok], key=lambda v: utility(v, measure))) if ok.any() else float("nan"),
                "Full-period score": _score(R[label].to_numpy(), measure, cash_over(cash)),
            }
        )
    return pd.DataFrame(fold_rows), pd.DataFrame(param_rows)


def suggest_from_kfold(param_table: pd.DataFrame, measure: str) -> str:
    """Parameter set with the best mean test-fold score (shown for comparison; not the frozen set)."""
    u = param_table["Mean test-fold score"].map(lambda v: utility(v, measure))
    return str(param_table.loc[u.idxmax(), "Parameters"])


def walk_forward_pick(R: pd.DataFrame, measure: str, train_months: int, cash=0.0) -> dict:
    """Walk-forward's next pick: the best set over the last `train_months` of the tuning period.

    This is the step after the last tested window: re-pick on the most recent training window
    and trade that set. Returns the label, its score on that window, and the window's dates.
    """
    start = R.index[-1] - pd.DateOffset(months=train_months)
    mask = np.asarray(R.index > start)
    label, score = _best(R, mask, measure, cash)
    return {"label": label, "score": score, "from": R.index[mask][0].date(), "to": R.index[-1].date()}


def tune(
    market: Market,
    frames: dict[str, pd.DataFrame],
    key: str,
    pairs: list[str],
    rates: dict,
    i0: int,
    i1: int,
    *,
    measure: str,
    train_months: int,
    test_months: int,
    k: int,
    embargo: int,
    **engine_kwargs,
) -> dict:
    """Grid search scored by walk-forward and K-fold. The suggested (frozen) set is walk-forward's
    next pick; the K-fold choice is reported as `kfold_suggested` for comparison."""
    R = returns_matrix(market, frames, key, list(pairs), dict(rates), i0, i1, **engine_kwargs)
    cash = (cash_rate(rates, len(market.index))[i0:i1], market.dt_years[i0:i1])   # idle cash earns the USD rate
    wf, oos = walk_forward(R, measure, train_months, test_months, cash)
    folds, params = kfold(R, measure, k, embargo, cash)
    pick = walk_forward_pick(R, measure, train_months, cash)
    oos_score = _score(oos.to_numpy(), measure, cash_over(cash, R.index.isin(oos.index))) if len(oos) else float("nan")
    return {"labels": list(R.columns), "wf": wf, "oos": oos, "oos_score": oos_score, "folds": folds, "params": params,
            "suggested": pick["label"], "pick": pick, "kfold_suggested": suggest_from_kfold(params, measure)}


def fast_slow(key: str) -> tuple[int, int] | None:
    """Where a strategy's first fast and slow parameters sit in its parameter tuple, or None if it has none."""
    names = [n.lower() for n in STRATEGIES[key].param_names]
    f = next((i for i, n in enumerate(names) if "fast" in n), None)
    s = next((i for i, n in enumerate(names) if "slow" in n), None)
    return (f, s) if f is not None and s is not None else None


def surface(market: Market, frames, key: str, pairs, rates: dict, i0: int, i1: int, at: tuple, *, measure: str,
            embargo: int, ks=range(2, 11), points: int = 7, **engine_kwargs) -> dict:
    """Mean test-fold score over a fast x slow grid finer than the tuning grid (each axis from half its smallest
    tuned value to a quarter past its largest, evenly in log terms), the other parameters held at `at`, for each
    number of folds in ks. z[k][i][j] is the score at slow[i], fast[j]; None where fast is not below slow."""
    fi, si = fast_slow(key)
    tuned = STRATEGIES[key].grid

    def axis(i):
        lo, hi = min(g[i] for g in tuned), max(g[i] for g in tuned)
        return sorted({int(round(v)) for v in np.geomspace(max(lo / 2, 2), hi * 1.25, points)})

    fast, slow = axis(fi), axis(si)
    grid = []
    for sv in slow:
        for fv in fast:
            if fv < sv:
                g = list(at)
                g[fi], g[si] = fv, sv
                grid.append(tuple(g))
    R = returns_matrix(market, frames, key, list(pairs), dict(rates), i0, i1, grid=grid, **engine_kwargs)
    cash = (cash_rate(rates, len(market.index))[i0:i1], market.dt_years[i0:i1])
    label = {(g[fi], g[si]): STRATEGIES[key].label(g) for g in grid}
    z = {}
    for k in ks:
        score = kfold(R, measure, k, embargo, cash)[1].set_index("Parameters")["Mean test-fold score"]
        z[k] = [[float(score[label[(fv, sv)]]) if (fv, sv) in label else None for fv in fast] for sv in slow]
    names = STRATEGIES[key].param_names
    return {"fast": fast, "slow": slow, "names": (names[fi], names[si]), "z": z, "at": (at[fi], at[si])}
