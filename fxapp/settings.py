"""One run's settings: the Settings page's controls, their defaults, and the pipeline settings they make."""
import hashlib
import json

import pandas as pd

from fxsim.improve import IMPROVEMENTS, SIGNAL_TWEAKS
from fxsim.config import COMMISSION_PCT, REBALANCE_HOURS, SLIP_VOL_MULT, TRAIL_STOP_PCT
from fxsim.pipeline import Execution, PortfolioSettings, TuningSettings
from fxsim.strategies import STRATEGIES

REBALANCE_CHOICES = (1, 2, 4, 6, 8, 12, 24, 30, 48)

DEFAULTS = {
    "strategies": None,            # None = every registered strategy that is on by default
    "pairs": None,                 # None = every pair that has data
    "tune_from": "2020-07-01", "tune_to": "2022-12-31",
    "est_from": "2023-01-01", "est_to": "2023-12-31",
    "sim_from": "2024-01-01", "sim_to": "2025-06-30",
    "commission_pct": COMMISSION_PCT, "slip_vol_mult": SLIP_VOL_MULT,
    "trail_pct": TRAIL_STOP_PCT, "target_pct": 0.0,
    "measure": "sharpe", "train_months": 12, "test_months": 3, "folds": 5, "embargo": 48,
    "capital": 100_000.0, "leverage_cap": 2.0, "objective": "ratio",
    "rebalance_hours": REBALANCE_HOURS, "enter_between": True,
    "risk_cap_pct": 1.0, "floor_pct": 0.02, "expo_cap": 2.0, "min_trade_pct": 1.0,
    "frozen": {},                  # strategy -> parameter label picked on the Tuning page or in Settings
    "by_strategy": {},             # strategy -> its own pairs, stops or tuning objective (STRATEGY_FIELDS); missing = general
    "improve": [],                 # the research note's improvements switched on (fxsim.improve), set on the Improvements page
}
# What a strategy can set for itself. Anything it leaves unset follows the general setting of the same name.
STRATEGY_FIELDS = ("pairs", "trail_pct", "target_pct", "measure")


def normalize(s: dict | None, available_pairs) -> dict:
    """Fill in defaults and keep only what the data and the app support."""
    out = json.loads(json.dumps(DEFAULTS))
    for k, v in (s or {}).items():
        if k in out and v is not None:
            out[k] = v
    pairs = list(available_pairs)
    out["pairs"] = [p for p in (out["pairs"] or pairs) if p in pairs]
    on = [k for k, v in STRATEGIES.items() if v.on_by_default]
    out["strategies"] = [k for k in (on if out["strategies"] is None else out["strategies"]) if k in STRATEGIES]
    out["frozen"] = {k: v for k, v in out["frozen"].items() if k in out["strategies"] and v}
    by = {}
    for k, own in (out["by_strategy"] or {}).items():
        if k not in STRATEGIES:
            continue
        own = {f: v for f, v in (own or {}).items() if f in STRATEGY_FIELDS and v is not None and v != ""}
        for f in ("trail_pct", "target_pct"):
            if f in own:
                own[f] = float(own[f])
        if own.get("measure") == out["measure"]:
            own.pop("measure")
        if "pairs" in own:
            mine = [p for p in pairs if p in STRATEGIES[k].pairs]
            own["pairs"] = [p for p in mine if p in own["pairs"]]
            if own["pairs"] == mine:  # every pair it can trade: the same as not choosing
                own.pop("pairs")
        if own:
            by[k] = own
    out["by_strategy"] = by
    out["improve"] = [k for k in IMPROVEMENTS if k in (out["improve"] or [])]
    for k in ("commission_pct", "slip_vol_mult", "trail_pct", "target_pct", "capital", "leverage_cap", "risk_cap_pct",
              "floor_pct", "expo_cap", "min_trade_pct"):
        out[k] = float(out[k])
    for k in ("train_months", "test_months", "folds", "embargo", "rebalance_hours"):
        out[k] = int(round(float(out[k])))  # the boxes take any typed value; 12.6 months means 13
    out["enter_between"] = bool(out["enter_between"])
    return out


PERIODS = (("tune", "tuning"), ("est", "estimation"), ("sim", "simulation"))


def period_problems(s: dict) -> list[str]:
    """Why a run with these dates wouldn't be out of sample: periods that overlap, or a simulation that comes before
    the tuning or estimation period it depends on. Also dates that aren't dates, or a period that ends before it
    starts. Empty when the periods are apart and in order."""
    out, spans = [], {}
    for k, name in PERIODS:
        try:
            a, b = pd.Timestamp(str(s[f"{k}_from"])), pd.Timestamp(str(s[f"{k}_to"]))
        except (ValueError, TypeError, KeyError):
            out.append(f"The {name} dates aren't dates (YYYY-MM-DD).")
            continue
        if pd.isna(a) or pd.isna(b):
            out.append(f"The {name} dates aren't dates (YYYY-MM-DD).")
        elif b < a:
            out.append(f"The {name} period ends before it starts.")
        else:
            spans[k] = (a, b)
    names = dict(PERIODS)
    for x, y in (("tune", "est"), ("tune", "sim"), ("est", "sim")):
        if x not in spans or y not in spans:
            continue
        lo, hi = max(spans[x][0], spans[y][0]), min(spans[x][1], spans[y][1])
        if lo <= hi:
            out.append(f"The {names[x]} and {names[y]} periods share {lo:%Y-%m-%d} to {hi:%Y-%m-%d}.")
        elif y == "sim" and spans["sim"][1] < spans[x][0]:
            out.append(f"The simulation comes before the {names[x]} period, so it trades on what later data showed.")
    return out


def key(s: dict) -> str:
    return hashlib.sha1(json.dumps(s, sort_keys=True).encode()).hexdigest()[:16]


def own(s: dict, key: str | None) -> dict:
    """The settings one strategy runs with: the general ones, with whatever it sets for itself on top."""
    return {**s, **(s["by_strategy"].get(key, {}) if key else {})}


def execution(s: dict, key: str | None = None) -> Execution:
    o = own(s, key)
    return Execution(notional=100_000.0, trail_pct=o["trail_pct"], target_pct=o["target_pct"],
                     commission_pct=s["commission_pct"], slip_vol_mult=s["slip_vol_mult"],
                     tweaks=tuple(k for k in s["improve"] if k in SIGNAL_TWEAKS))


def tuning(s: dict, key: str | None = None) -> TuningSettings:
    return TuningSettings(measure=own(s, key)["measure"], train_months=s["train_months"], test_months=s["test_months"],
                          k=s["folds"], embargo=s["embargo"])


def portfolio(s: dict) -> PortfolioSettings:
    return PortfolioSettings(capital=s["capital"], leverage_cap=s["leverage_cap"], expo_cap=s["expo_cap"],
                             objective=s["objective"], risk_cap=s["risk_cap_pct"] / 100.0,
                             reward_floor=s["floor_pct"] / 100.0,
                             # cost-aware rebalancing: no resize under 10% of equity
                             min_trade_frac=max(s["min_trade_pct"] / 100.0, 0.10 if "band" in s["improve"] else 0.0),
                             rebalance_hours=s["rebalance_hours"],
                             enter_between_checks=s["enter_between"])
