"""The pipeline: data -> strategy blocks -> tuning -> estimation -> portfolio -> results.

Each stage is a plain function with a fixed signature, and each replaceable piece is a parameter:

  strategies  any block registered in fxsim.strategies (add a module there; see strategies/base.py)
  tuner       fxsim.tuning.tune by default
  estimator   fxsim.estimation.estimate_asset by default
  optimizer   fxsim.optimizer.optimize_weights by default
  schedule    fxsim.portfolio.clock_schedule by default (when the portfolio checks for rebalancing)

optimizer_steps compares the portfolio with a blind book (the same signals, the leverage cap split equally,
no estimates) through a chain of runs that adds the portfolio's rules one at a time.

Swapping one piece never requires editing another. The desktop app (fxapp/compute.py) calls these same
stage functions; run_pipeline chains them for scripts and notebooks. A strategy runs only on the pairs
its file lists (strategy_pairs).
"""
from dataclasses import asdict, dataclass, field, replace

import pandas as pd

from .config import COMMISSION_PCT, REBALANCE_HOURS, SLIP_VOL_MULT, TRAIL_STOP_PCT
from .data import Market
from .estimation import cash_while_open, estimate_asset
from .optimizer import equal_split, optimize_weights
from .portfolio import Asset, clock_schedule, every_bar, simulate
from .rates import cash_rate, policy_rates
from .runner import backtest
from .strategies import STRATEGIES
from .tuning import tune

REBALANCE_INTERVALS = (1, 2, 4, 6, 8, 12, 24, 30, 48)   # hours


@dataclass(frozen=True)
class Execution:
    notional: float = 100_000.0
    trail_pct: float = TRAIL_STOP_PCT
    target_pct: float = 0.0
    commission_pct: float = COMMISSION_PCT
    slip_vol_mult: float = SLIP_VOL_MULT
    tweaks: tuple = ()   # signal-level improvements the strategies apply (fxsim.improve.SIGNAL_TWEAKS)

    def kwargs(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class TuningSettings:
    measure: str = "sharpe"
    train_months: int = 12
    test_months: int = 3
    k: int = 5
    embargo: int = 48

    def kwargs(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class PortfolioSettings:
    capital: float = 100_000.0
    leverage_cap: float = 2.0
    expo_cap: float = 2.0
    objective: str = "ratio"
    risk_cap: float = 0.01
    reward_floor: float = 0.0002
    min_trade_frac: float = 0.01
    rebalance_hours: float = REBALANCE_HOURS
    enter_between_checks: bool = True


@dataclass(frozen=True)
class PipelineConfig:
    strategies: tuple[str, ...]
    pairs: tuple[str, ...]
    tune_range: tuple
    est_range: tuple
    sim_range: tuple
    execution: Execution = field(default_factory=Execution)
    tuning: TuningSettings = field(default_factory=TuningSettings)
    portfolio: PortfolioSettings = field(default_factory=PortfolioSettings)
    overrides: tuple = ()   # (key, pair, params): parameters that replace the tuned ones


def strategy_pairs(key: str, pairs) -> tuple[str, ...]:
    """The pairs among `pairs` that a strategy trades (the ones its file lists), in the order given."""
    return tuple(p for p in pairs if p in STRATEGIES[key].pairs)


# ---- Stage 1: tuning ------------------------------------------------------
def tune_stage(market: Market, frames, key: str, pairs, rates, tune_range, execution: Execution,
               tuning: TuningSettings, tuner=tune) -> dict:
    """One frozen parameter set per strategy, shared by its pairs: the tuner's pick with those pairs pooled."""
    strat = STRATEGIES[key]
    pairs = strategy_pairs(key, pairs)
    if not pairs:
        raise ValueError(f"{strat.name} trades none of the pairs given")
    i0, i1 = market.window(*tune_range)
    report = tuner(market, frames, key, list(pairs), dict(rates), i0, i1, **tuning.kwargs(), **execution.kwargs())
    params = strat.grid[report["labels"].index(report["suggested"])]
    return {"frozen": {p: params for p in pairs}, "report": report}


# ---- Stage 2: estimation --------------------------------------------------
def estimate_stage(market: Market, frames, specs, rates, est_range, sim_range, execution: Execution,
                   leverage_cap: float, estimator=estimate_asset) -> tuple[list[Asset], pd.DataFrame]:
    """One portfolio asset per (strategy, pair, params): estimates from est_range, signals in sim_range. Each
    estimate is above the cash (the USD rate) that the trade's margin gave up while it was open."""
    e0, e1 = market.window(*est_range)
    s0, s1 = market.window(*sim_range)
    cash = cash_rate(rates, len(market.index))
    assets, rows = [], []
    for key, pair, params in specs:
        est_trades = backtest(market, frames, key, pair, params, rates, e0, e1, **execution.kwargs()).trades
        sim_trades = backtest(market, frames, key, pair, params, rates, s0, s1, **execution.kwargs()).trades
        est = estimator(est_trades, cash_while_open(est_trades, cash, market.dt_years), 1.0 / leverage_cap)
        name = f"{STRATEGIES[key].short} · {pair}"
        assets.append(Asset(name, key, pair, sim_trades, est["excess_ret"], est["std_ret"], est["downside_ret"]))
        rows.append({"Asset": name, **est, "sim_trades": len(sim_trades)})
    return assets, pd.DataFrame(rows)


# ---- Stage 3: portfolio ---------------------------------------------------
def portfolio_stage(market: Market, assets, sim_range, rates, execution: Execution, settings: PortfolioSettings,
                    optimizer=optimize_weights, schedule=clock_schedule, resize_on_drift: bool = True) -> dict:
    s0, s1 = market.window(*sim_range)
    return simulate(
        market, assets, s0, s1, capital=settings.capital, leverage_cap=settings.leverage_cap,
        expo_cap=settings.expo_cap, objective=settings.objective, risk_cap=settings.risk_cap,
        reward_floor=settings.reward_floor, commission_pct=execution.commission_pct,
        slip_vol_mult=execution.slip_vol_mult, min_trade_frac=settings.min_trade_frac,
        rates=dict(rates), rebalance_hours=settings.rebalance_hours,
        enter_between_checks=settings.enter_between_checks, optimizer=optimizer, schedule=schedule,
        resize_on_drift=resize_on_drift,
    )


# The steps from the blind book to the portfolio, each adding one of the portfolio's rules (optimizer_steps).
OPTIMIZER_STEPS = (
    ("blind", "Blind book"),
    ("checks", "Wait for the rebalance checks"),
    ("between", "Enter between checks into freed capital"),
    ("drift", "Resize at checks when leverage drifts above the cap"),
    ("weights", "The optimizer's weights (the portfolio)"),
)


def optimizer_steps(market: Market, assets, sim_range, rates, execution: Execution, settings: PortfolioSettings,
                    optimizer=optimize_weights, schedule=clock_schedule, portfolio: dict | None = None) -> list[dict]:
    """What the optimizer did, against following the signals blindly, one rule at a time. Each step is a full run of
    the same qualifying signals with the same account, costs, carry and interest, and adds one rule to the step
    before it. The first is the blind book: every signal bought at its own fill, the leverage cap split equally
    among the signals open and reset whenever one opens or closes, no estimate used and no resizing for drift. The
    last is the portfolio itself; pass its run as `portfolio` to reuse it. The steps' effects add up to the gap."""
    off = replace(settings, enter_between_checks=False)
    runs = [
        portfolio_stage(market, assets, sim_range, rates, execution, off, equal_split, every_bar, resize_on_drift=False),
        portfolio_stage(market, assets, sim_range, rates, execution, off, equal_split, schedule, resize_on_drift=False),
        portfolio_stage(market, assets, sim_range, rates, execution, settings, equal_split, schedule, resize_on_drift=False),
        portfolio_stage(market, assets, sim_range, rates, execution, settings, equal_split, schedule),
        portfolio if portfolio is not None else
        portfolio_stage(market, assets, sim_range, rates, execution, settings, optimizer, schedule),
    ]
    return [{"key": key, "name": name, "sim": sim} for (key, name), sim in zip(OPTIMIZER_STEPS, runs)]


def rebalance_sweep(market: Market, assets, sim_range, rates, execution: Execution, settings: PortfolioSettings,
                    intervals=REBALANCE_INTERVALS, optimizer=optimize_weights, schedule=clock_schedule) -> dict:
    """The same portfolio run once per rebalance-check interval (hours)."""
    return {h: portfolio_stage(market, assets, sim_range, rates, execution,
                               replace(settings, rebalance_hours=h), optimizer, schedule)
            for h in intervals}


# ---- The whole chain ------------------------------------------------------
def run_pipeline(market: Market, frames, cfg: PipelineConfig, *, rates: dict | None = None, tuner=tune,
                 estimator=estimate_asset, optimizer=optimize_weights, schedule=clock_schedule) -> dict:
    """rates: percent a year per currency, one value per bar or a constant; by default the policy-rate history
    (fxsim.rates). Idle cash earns the USD rate."""
    rates = policy_rates(market) if rates is None else rates
    keys = tuple(k for k in cfg.strategies if strategy_pairs(k, cfg.pairs))
    frozen, reports = {}, {}
    for key in keys:
        t = tune_stage(market, frames, key, cfg.pairs, rates, cfg.tune_range, cfg.execution, cfg.tuning, tuner)
        frozen[key], reports[key] = t["frozen"], t["report"]
    for key, pair, params in cfg.overrides:
        if pair in frozen.get(key, {}):
            frozen[key][pair] = params
    specs = tuple((k, p, frozen[k][p]) for k in keys for p in frozen[k])
    assets, estimates = estimate_stage(market, frames, specs, rates, cfg.est_range, cfg.sim_range,
                                       cfg.execution, cfg.portfolio.leverage_cap, estimator)
    sim = portfolio_stage(market, assets, cfg.sim_range, rates, cfg.execution, cfg.portfolio, optimizer, schedule)
    return {"frozen": frozen, "tuning": reports, "specs": specs, "estimates": estimates, "simulation": sim}
