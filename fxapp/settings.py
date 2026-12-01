"""One run's settings: the Settings page's controls, their defaults, and the pipeline settings they make."""
import hashlib
import json

from fxsim.config import COMMISSION_PCT, PLACEHOLDER_RATES, REBALANCE_HOURS, SLIP_VOL_MULT, TRAIL_STOP_PCT
from fxsim.data import currencies
from fxsim.pipeline import Execution, PortfolioSettings, TuningSettings
from fxsim.strategies import STRATEGIES

REBALANCE_CHOICES = (1, 2, 4, 6, 8, 12, 24, 30, 48)

DEFAULTS = {
    "strategies": None,            # None = every registered strategy
    "pairs": None,                 # None = every pair that has data
    "tune_from": "2020-07-01", "tune_to": "2022-12-31",
    "est_from": "2023-01-01", "est_to": "2023-12-31",
    "sim_from": "2024-01-01", "sim_to": "2025-06-30",
    "commission_pct": COMMISSION_PCT, "slip_vol_mult": SLIP_VOL_MULT,
    "trail_pct": TRAIL_STOP_PCT, "target_pct": 0.0,
    "measure": "sharpe", "train_months": 12, "test_months": 3, "folds": 5, "embargo": 48,
    "capital": 100_000.0, "leverage_cap": 2.0, "cash_pct": 4.0, "objective": "ratio",
    "rebalance_hours": REBALANCE_HOURS, "enter_between": True,
    "risk_cap_pct": 1.0, "floor_pct": 0.02, "expo_cap": 2.0, "min_trade_pct": 1.0,
    "rates": dict(PLACEHOLDER_RATES),
    "frozen": {},                  # strategy -> parameter label picked on the Tuning page
}


def normalize(s: dict | None, available_pairs) -> dict:
    """Fill in defaults and keep only what the data and the app support."""
    out = json.loads(json.dumps(DEFAULTS))
    for k, v in (s or {}).items():
        if k in out and v is not None:
            out[k] = v
    pairs = list(available_pairs)
    out["pairs"] = [p for p in (out["pairs"] or pairs) if p in pairs]
    out["strategies"] = [k for k in (list(STRATEGIES) if out["strategies"] is None else out["strategies"]) if k in STRATEGIES]
    out["rates"] = {**DEFAULTS["rates"], **{c: float(v) for c, v in out["rates"].items()}}
    for p in pairs:  # a pair from a new file may bring a currency with no placeholder rate: it starts at 0%
        for c in currencies(p):
            out["rates"].setdefault(c, 0.0)
    out["frozen"] = {k: v for k, v in out["frozen"].items() if k in out["strategies"] and v}
    for k in ("commission_pct", "slip_vol_mult", "trail_pct", "target_pct", "capital", "leverage_cap", "cash_pct",
              "risk_cap_pct", "floor_pct", "expo_cap", "min_trade_pct"):
        out[k] = float(out[k])
    for k in ("train_months", "test_months", "folds", "embargo", "rebalance_hours"):
        out[k] = int(round(float(out[k])))  # the boxes take any typed value; 12.6 months means 13
    out["enter_between"] = bool(out["enter_between"])
    return out


def key(s: dict) -> str:
    return hashlib.sha1(json.dumps(s, sort_keys=True).encode()).hexdigest()[:16]


def execution(s: dict) -> Execution:
    return Execution(notional=100_000.0, trail_pct=s["trail_pct"], target_pct=s["target_pct"],
                     commission_pct=s["commission_pct"], slip_vol_mult=s["slip_vol_mult"])


def tuning(s: dict) -> TuningSettings:
    return TuningSettings(measure=s["measure"], train_months=s["train_months"], test_months=s["test_months"],
                          k=s["folds"], embargo=s["embargo"], cash_rate=s["cash_pct"] / 100.0)


def portfolio(s: dict) -> PortfolioSettings:
    return PortfolioSettings(capital=s["capital"], leverage_cap=s["leverage_cap"], expo_cap=s["expo_cap"],
                             objective=s["objective"], risk_cap=s["risk_cap_pct"] / 100.0,
                             reward_floor=s["floor_pct"] / 100.0, min_trade_frac=s["min_trade_pct"] / 100.0,
                             cash_rate=s["cash_pct"] / 100.0, rebalance_hours=s["rebalance_hours"],
                             enter_between_checks=s["enter_between"])
