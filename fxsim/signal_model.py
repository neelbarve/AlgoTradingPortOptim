"""The integrated signal model: from the feature store (fxsim.features) to a daily bias per pair.

A logistic regression with a ridge penalty, pooled over the pairs, predicts whether each pair rises over the day.
It is refitted every January on all the years before (walk-forward, expanding window), each feature standardized on
the training rows only, so every prediction is out of sample. A feature with fewer than MIN_ROWS training rows (the
news, until its log is long enough) is left out of that year's fit and joins automatically once it has them.

The bias is +1 (bullish) when the probability of a rise is above 0.5 + margin, -1 (bearish) below 0.5 - margin, and
0 (no view) in between. The day-open strategy trades it, the "model agrees" improvement filters the other
strategies with it, and the Signals page shows how often it was right.
"""
import numpy as np
import pandas as pd

from .features import FEATURES

MIN_ROWS = 500
RIDGE = 5.0


def fit_logit(X: np.ndarray, y: np.ndarray, ridge: float = RIDGE, iters: int = 25) -> np.ndarray:
    """Ridge logistic regression by Newton steps (the intercept unpenalized). X has a leading column of ones."""
    w = np.zeros(X.shape[1])
    pen = np.full(X.shape[1], ridge)
    pen[0] = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X @ w, -30, 30)))
        g = X.T @ (p - y) + pen * w
        H = (X * (p * (1 - p))[:, None]).T @ X + np.diag(pen)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-7:
            break
    return w


def walk_forward(panel: pd.DataFrame, first_test_year: int = 2008, margin: float = 0.02) -> dict:
    """panel: fxsim.features.panel(). Returns predictions (day, pair, prob_up, bias, label), each year's
    coefficients, and the features used each year."""
    df = panel.dropna(subset=["label"]).copy()
    df["up"] = (df["label"] > 0).astype(float)
    preds, coefs = [], []
    for year in range(first_test_year, int(df["day"].dt.year.max()) + 1):
        train = df[df["day"].dt.year < year]
        test = df[df["day"].dt.year == year]
        if len(train) < 2000 or test.empty:
            continue
        use = [f for f in FEATURES if train[f].notna().sum() >= MIN_ROWS and train[f].std() > 0]
        mu, sd = train[use].mean(), train[use].std()

        def design(x):
            z = ((x[use] - mu) / sd).clip(-5, 5).fillna(0.0)   # missing: the training average
            return np.column_stack([np.ones(len(z)), z.to_numpy()])
        w = fit_logit(design(train), train["up"].to_numpy())
        p = 1 / (1 + np.exp(-(design(test) @ w)))
        preds.append(pd.DataFrame({"day": test["day"].to_numpy(), "pair": test["pair"].to_numpy(), "prob_up": p,
                                   "label": test["label"].to_numpy()}))
        coefs.append({"year": year, **dict(zip(["intercept"] + use, w))})
    P = pd.concat(preds, ignore_index=True) if preds else pd.DataFrame(columns=["day", "pair", "prob_up", "label"])
    P["bias"] = np.where(P["prob_up"] > 0.5 + margin, 1, np.where(P["prob_up"] < 0.5 - margin, -1, 0))
    return {"predictions": P, "coefs": pd.DataFrame(coefs), "margin": margin}


def evaluate(P: pd.DataFrame, cost_pct: float = 0.02) -> dict:
    """How the bias did out of sample: hit rate where it had a view, and the daily return of holding each pair on
    its bias for the day, less a round trip's cost (cost_pct, % of notional) each day it trades."""
    v = P[P["bias"] != 0]
    hit = float((np.sign(v["label"]) == v["bias"]).mean()) if len(v) else np.nan
    pnl = P["bias"] * P["label"] - (P["bias"] != 0) * cost_pct / 100
    daily = pnl.groupby(P["day"]).mean()
    by_year = pd.DataFrame({"hit_rate": v.groupby(v["day"].dt.year).apply(lambda g: (np.sign(g["label"]) == g["bias"]).mean()),
                            "days_with_view": v.groupby(v["day"].dt.year).size(),
                            "return_pct": 100 * daily.groupby(daily.index.year).sum()})
    t = daily.mean() / daily.std() * np.sqrt(len(daily)) if len(daily) > 1 else np.nan
    return {"hit_rate": hit, "share_with_view": len(v) / max(len(P), 1), "t_stat": float(t),
            "sharpe": float(daily.mean() / daily.std() * np.sqrt(260)) if daily.std() > 0 else np.nan,
            "by_year": by_year, "daily": daily}


def bias_series(P: pd.DataFrame, pair: str) -> pd.Series:
    """One pair's daily bias (-1, 0, +1), indexed by UTC day: what the day-open strategy and the filter read."""
    s = P[P["pair"] == pair].set_index("day")["bias"]
    s.index = pd.DatetimeIndex(s.index).tz_localize("UTC")
    return s.astype(float)
