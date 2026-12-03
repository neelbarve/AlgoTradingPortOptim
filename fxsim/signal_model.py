"""The integrated signal model: from the feature store (fxsim.features) to a daily bias per pair.

A logistic regression with a ridge penalty, pooled over the pairs, predicts whether each pair rises over the day.
It is refitted every January on all the years before (walk-forward, expanding window), each feature standardized on
the training rows only, so every prediction is out of sample. A feature with fewer than MIN_ROWS training rows (the
news, until its log is long enough) is left out of that year's fit and joins automatically once it has them.

The bias is +1 (bullish) when the probability of a rise is above 0.5 + margin, -1 (bearish) below 0.5 - margin, and
0 (no view) in between. The day-open strategy trades it.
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


def walk_forward(panel: pd.DataFrame, first_test_year: int = 2017, margin: float = 0.02) -> dict:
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


def bias_series(P: pd.DataFrame, pair: str) -> pd.Series:
    """One pair's daily bias (-1, 0, +1), indexed by trading day (a date ending at the New York close, no time zone):
    what the day-open strategy reads."""
    s = P[P["pair"] == pair].set_index("day")["bias"]
    s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
    return s.astype(float)
