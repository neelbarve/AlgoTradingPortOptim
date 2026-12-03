"""Run the fxsim pipeline for one set of settings in the background, and derive what the pages show.

Runs are cached by their settings, so switching pages never recomputes. A run takes about half a
minute (tuning, estimation, the simulation, the comparison of check intervals, and the blind book).
"""
import re
import threading
import time
import traceback

import numpy as np
import pandas as pd

import fxsim.strategies.carry  # noqa: F401  explicit imports register the app's strategies, also when frozen
import fxsim.strategies.macd  # noqa: F401
import fxsim.strategies.sma_macd  # noqa: F401
import fxsim.strategies.sma  # noqa: F401
import fxsim.strategies.sharp_moves  # noqa: F401
import fxsim.strategies.research  # noqa: F401
import fxsim.strategies.day_open  # noqa: F401
from fxsim.data import align, build_market, currencies, load_available, quality_table
from fxsim.measures import compute_measures, longest_underwater, trade_stats
from fxsim.pipeline import (estimate_stage, optimizer_steps, portfolio_stage, rebalance_sweep, strategy_pairs,
                            tune_stage)
from fxsim.portfolio import clock_schedule
from fxsim.rates import accrued, cash_rate, load_changes, mean_rate, on_clock
from fxsim.runner import backtest
from fxsim.strategies import STRATEGIES
from fxsim.strategies.base import REGISTRY
from fxsim import history as H
from fxsim import macro as M
from fxsim import research_data as RD
from fxsim.improve import MODEL_TWEAKS
from fxsim.garch import GarchSettings, fit_book, run_garch_book
from fxsim.stress import run_stressed

from . import cache
from . import settings as S
from . import theme as T
from .paths import data_dir, rates_file

# The registry is filled as strategy modules are imported; make the shared lookup complete.
STRATEGIES.update({k: v for k, v in sorted(REGISTRY.items(), key=lambda kv: (kv[1].order, kv[0]))})

_MARKET = None
_MARKET_LOCK = threading.Lock()


def market() -> dict:
    """The candle files, aligned onto one clock (loaded once). Every file in the folder is a pair; there is no fixed list."""
    global _MARKET
    with _MARKET_LOCK:
        if _MARKET is None:
            _MARKET = cache.load("market", "all")   # the files are only read once; a new or changed file reloads them
        if _MARKET is None:
            found = load_available(data_dir())
            raw = {p: found[p] for p in sorted(found, key=T.pair_sort_key)}
            frames = align(raw) if raw else {}
            mk = build_market(frames) if frames else None
            changes = load_changes(rates_file())
            ccys = sorted({c for p in frames for c in currencies(p)}, key=lambda c: (c not in T.CCY_ORDER,
                          T.CCY_ORDER.index(c) if c in T.CCY_ORDER else 0, c))
            _MARKET = {"raw": raw, "frames": frames, "market": mk,
                       "quality": quality_table(raw, frames) if raw else None, "dir": data_dir(),
                       # the policy rate of each currency at each bar, percent a year (fxsim.rates)
                       "rates": on_clock(changes, mk.index, ccys) if mk is not None else {},
                       "rate_changes": changes, "rates_file": rates_file()}
            if raw:
                cache.save("market", "all", _MARKET)
    return _MARKET


_HISTORY = None
_HISTORY_LOCK = threading.Lock()


def history() -> dict:
    """The 5-minute files' daily closes (all years) and 15-minute closes (over the hourly data's span), loaded on first
    use (about half a minute, then kept on disk), and the daily closes attached to each hourly frame
    (frame.attrs["daily"]) for the strategies that look back further than the hourly data."""
    global _HISTORY
    md = market()
    with _HISTORY_LOCK:
        if _HISTORY is None:
            key = "v2" + repr([(f.name, f.stat().st_size) for f in H.files(data_dir()).values()])
            _HISTORY = cache.load("history", key)
            if _HISTORY is None:
                ix = md["market"].index
                _HISTORY = H.load(data_dir(), list(md["frames"]), ix[0], ix[-1] + pd.Timedelta(hours=1))
                cache.save("history", key, _HISTORY)
        for pr, f in md["frames"].items():
            if pr in _HISTORY["daily"]:
                f.attrs["daily"] = _HISTORY["daily"][pr]
    return _HISTORY


_RESEARCH = {"value": None, "status": "idle", "message": "", "error": None}
_RESEARCH_LOCK = threading.Lock()


def _research_key() -> str:
    """Today's date and the data files behind the feature store: it is rebuilt once a day or when a file changes."""
    d = data_dir()
    files = [*H.files(d).values(), *sorted((d / "extra").glob("*.csv")), *sorted((d / "macro").glob("*.csv")), rates_file()]
    return f"{pd.Timestamp.now():%Y-%m-%d}" + repr([(f.name, f.stat().st_size) for f in files if f.exists()])


def research(wait: bool = True) -> dict | None:
    """The feature store, the integrated model and their parts (fxsim.research_data), built on first use (about two
    minutes, then kept on disk for the day), and each model pair's daily bias and volume-implied-volatility rank
    attached to its hourly frame (frame.attrs) for the strategies and overlays that read them. With wait=False it
    starts the build in the background and returns None until it is ready."""
    with _RESEARCH_LOCK:
        if _RESEARCH["value"] is None and _RESEARCH["status"] != "running":
            _RESEARCH["status"] = "running"
            threading.Thread(target=_build_research, daemon=True).start()
    if wait:
        while _RESEARCH["status"] == "running":
            time.sleep(0.5)
        if _RESEARCH["error"]:
            raise RuntimeError(_RESEARCH["error"])
    return _RESEARCH["value"]


def research_state() -> dict:
    return {k: _RESEARCH[k] for k in ("status", "message", "error")}


def _build_research() -> None:
    try:
        key = _research_key()
        value = cache.load("research", key)
        if value is None:
            from fxnews import engine as news
            md = market()
            _RESEARCH["message"] = "Loading the 5-minute history"
            value = RD.build(history(), data_dir(), md["rate_changes"], news.features(),
                             progress=lambda m: _RESEARCH.__setitem__("message", m))
            cache.save("research", key, value)
        frames = market()["frames"]
        P, panel = value["model"]["predictions"], value["panel"]
        for pr, f in frames.items():
            if pr in set(P["pair"]):
                f.attrs["bias"] = RD.SM.bias_series(P, pr)
                v = panel[panel["pair"] == pr].set_index("day")["viv_pct"]
                v.index = pd.DatetimeIndex(v.index).tz_localize("UTC")
                f.attrs["viv_pct"] = v
        _RESEARCH.update(value=value, status="done", message="", error=None)
    except Exception as exc:  # shown on the pages that need it
        traceback.print_exc()
        _RESEARCH.update(status="error", error=_general(f"{type(exc).__name__}: {exc}"))


def us_cpi_times() -> pd.DatetimeIndex:
    """When each US CPI was published (UTC), for the CPI rebalance check; empty if the macro files aren't there."""
    return pd.DatetimeIndex(M.load(data_dir() / "macro")["us_releases"]["time_utc"])


def available_pairs() -> list[str]:
    return list(market()["frames"])


def cash_mean(mk, rates, start, end) -> float:
    """The USD rate's time-weighted average over the bars from start to end, as a yearly fraction."""
    i0, i1 = mk.window(start, end)
    return mean_rate(cash_rate(rates, len(mk.index))[i0:i1], mk.dt_years[i0:i1])


def cash_pct(s: dict, period: str) -> float | None:
    """What idle cash earned (the USD policy rate) on average over one of the settings' periods, percent a year."""
    md = market()
    if md["market"] is None:
        return None
    return 100.0 * cash_mean(md["market"], md["rates"], s[f"{period}_from"], s[f"{period}_to"])


def defaults() -> dict:
    return S.normalize(None, available_pairs())


class Run:
    def __init__(self, settings: dict):
        self.settings = settings
        self.key = S.key(settings)
        self.status = "running"
        self.message = "Starting"
        self.started = time.time()
        self.finished = None
        self.result = None
        self.error = None
        self.cache: dict = {}

    @property
    def done(self) -> bool:
        return self.status == "done"


_RUNS: dict[str, Run] = {}
_RUNS_LOCK = threading.Lock()


def ensure(settings: dict | None) -> Run:
    """The run for these settings, started in the background if it isn't cached yet."""
    s = S.normalize(settings, available_pairs())
    k = S.key(s)
    with _RUNS_LOCK:
        run = _RUNS.get(k)
        if run is None or run.status == "error":
            run = Run(s)
            _RUNS[k] = run
            threading.Thread(target=_work, args=(run,), daemon=True).start()
    return run


_PATH = re.compile(r"([A-Za-z]:[\\/][^\s'\"]*|(?<![\w.])/(?:[^/\s'\"]+/)+[^/\s'\"]*)")


def _general(message: str) -> str:
    """A failure message without file paths: the app is shown on other people's computers."""
    return _PATH.sub("(a file)", message).strip() or "Something went wrong."


def _work(run: Run) -> None:
    try:
        run.result = _compute(run.settings, lambda m: setattr(run, "message", m))
        run.status = "done"
    except Exception as exc:  # shown on the page instead of crashing the app
        traceback.print_exc()  # the details, for whoever started the app from a terminal
        run.error = _general(f"{type(exc).__name__}: {exc}" if not isinstance(exc, (RuntimeError, ValueError)) else str(exc))
        run.status = "error"
    run.finished = time.time()


def _compute(s: dict, progress) -> dict:
    md = market()
    mk, frames = md["market"], md["frames"]
    if mk is None:
        raise RuntimeError("No hourly candle data was found.")
    chosen = tuple(p for p in s["pairs"] if p in frames)
    # Each strategy runs on the chosen pairs that its file lists.
    pairs_of = {k: strategy_pairs(k, S.own(s, k)["pairs"]) for k in s["strategies"] if k in STRATEGIES}
    pairs_of = {k: tuple(p for p in ps if p in chosen) for k, ps in pairs_of.items()}
    keys = tuple(k for k, ps in pairs_of.items() if ps)
    pairs = tuple(p for p in chosen if any(p in pairs_of[k] for k in keys))
    if not keys:
        raise ValueError("Select at least one strategy and one of the pairs it trades in Settings.")
    if any(STRATEGIES[k].history for k in keys):
        progress("Loading the long price history")
        history()
    if "day_open" in keys or set(MODEL_TWEAKS) & set(s["improve"]):
        progress("Building the feature store and the integrated model")
        research()
    rates = md["rates"]
    ex, ts, ps = S.execution(s), S.tuning(s), S.portfolio(s)
    ex_of = {k: S.execution(s, k) for k in keys}  # each strategy's own stops; costs are the same for all
    ranges = {"tune": (s["tune_from"], s["tune_to"]), "est": (s["est_from"], s["est_to"]),
              "sim": (s["sim_from"], s["sim_to"])}
    # Idle cash earns the USD rate; Sharpe and Sortino measure above its average over the same hours.
    cash = {k: cash_mean(mk, rates, *rg) for k, rg in ranges.items()}
    tuned, frozen = {}, {}
    for k in keys:
        progress(f"Tuning {STRATEGIES[k].name}")
        rep = tune_stage(mk, frames, k, pairs_of[k], rates, ranges["tune"], ex_of[k], S.tuning(s, k))["report"]
        label = s["frozen"].get(k)
        if label not in rep["labels"]:
            label = rep["suggested"]
        tuned[k] = rep
        frozen[k] = (label, STRATEGIES[k].grid[rep["labels"].index(label)])
    progress("Estimating each strategy–pair's return and risk")
    parts = [estimate_stage(mk, frames, tuple((k, p, frozen[k][1]) for p in pairs_of[k]), rates, ranges["est"],
                            ranges["sim"], ex_of[k], ps.leverage_cap) for k in keys]
    assets = [a for part, _ in parts for a in part]
    est = pd.concat([e for _, e in parts], ignore_index=True)
    # with the CPI improvement, the clock's checks plus one right after each US CPI release
    sched = M.with_events(clock_schedule, us_cpi_times()) if "cpi_check" in s["improve"] else clock_schedule
    progress("Simulating the portfolio")
    sim = portfolio_stage(mk, assets, ranges["sim"], rates, ex, ps, schedule=sched)
    progress("Comparing check intervals")
    sweep = rebalance_sweep(mk, assets, ranges["sim"], rates, ex, ps, schedule=sched)
    progress("Following the same signals blindly")
    steps = optimizer_steps(mk, assets, ranges["sim"], rates, ex, ps, schedule=sched, portfolio=sim)
    return {"pairs": pairs, "keys": keys, "pairs_of": {k: pairs_of[k] for k in keys}, "rates": rates, "cash": cash,
            "ex": ex, "ex_of": ex_of, "ps": ps, "ranges": ranges,
            "tuned": tuned, "frozen": frozen, "assets": assets, "est": est, "sim": sim, "sweep": sweep, "steps": steps}


# ---- Derived figures (computed once per run, on first use) ------------------------------------
def _cached(run: Run, name: str, fn):
    if name not in run.cache:
        run.cache[name] = fn()
    return run.cache[name]


def summary(run: Run) -> dict:
    def make():
        r = run.result
        sim = r["sim"]
        h, tot, trips = sim["hourly"], sim["totals"], sim["round_trips"]
        dd = h["drawdown"].to_numpy()
        w = int(np.argmin(dd))
        return {
            "m": compute_measures(h["ret"].to_numpy(), cash_rate=r["cash"]["sim"], compound=True),
            "stats": trade_stats(trips["net_pnl"].to_numpy(), trips["hours_held"].to_numpy()),
            "final": float(h["equity"].iloc[-1]), "costs": tot["slippage"] + tot["commission"],
            "dd": {"deepest": float(dd[w] * 100), "date": h.index[w], "days": longest_underwater(dd) / 24.0,
                   "now": float(dd[-1] * 100)},
        }
    return _cached(run, "summary", make)


def exposure(run: Run):
    """Net exposure per currency (× equity), USD included as the other side of every position."""
    def make():
        e = run.result["sim"]["exposure"].copy()
        e["USD"] = -e.sum(axis=1)
        order = [c for c in ("USD", "EUR", "GBP", "AUD", "CAD", "JPY") if c in e.columns]
        return e[order + [c for c in e.columns if c not in order]]
    return _cached(run, "exposure", make)


def sweep_rows(run: Run) -> list[dict]:
    def make():
        rows = []
        cash = run.result["cash"]["sim"]
        for hrs, rr in run.result["sweep"].items():
            hh = rr["hourly"]
            mm = compute_measures(hh["ret"].to_numpy(), cash_rate=cash, compound=True)
            rows.append({"hours": hrs, "final": float(hh["equity"].iloc[-1]), "ret": mm["total_return"] * 100,
                         "sharpe": mm["sharpe"], "mdd": mm["max_drawdown"] * 100, "rebalances": len(rr["rebalances"]),
                         "between": len(rr["between_entries"]), "fills": len(rr["fills"]),
                         "trades": len(rr["round_trips"]),
                         "costs": rr["totals"]["slippage"] + rr["totals"]["commission"],
                         "leverage": float(hh["leverage"].mean()), "over": int(rr["hours_over_cap"])})
        return rows
    return _cached(run, "sweep", make)


def optimizer_stats(run: Run) -> dict:
    """Which trades the checks opened late or closed, fills at a check by cause, and signals never held."""
    def make():
        r = run.result
        mk = market()["market"]
        sim, assets, ps = r["sim"], r["assets"], r["ps"]
        trips, fills = sim["round_trips"].copy(), sim["fills"].copy()
        s0, s1 = mk.window(*r["ranges"]["sim"])
        is_check = clock_schedule(mk.index, s0, s1, ps.rebalance_hours)
        ci = np.nonzero(is_check)[0]
        pos = {t: i for i, t in enumerate(mk.index)}
        by_key = {a.key: a for a in assets}
        opened, sig_of, used = [], [], set()
        for t in trips.itertuples(index=False):
            tr = by_key[t.asset].trades
            ei = pos[t.entry_time]
            sx = tr["exit_reason"] == "signal"
            live = tr[(tr["entry_i"] <= ei) & ((sx & (tr["exit_i"] > ei)) | (~sx & (tr["exit_i"] >= ei)))]
            live = live[live["direction"] == (1 if t.side == "long" else -1)]
            sg = int(live.iloc[0]["entry_i"]) if len(live) else ei
            used.add((t.asset, sg))
            sig_of.append(sg)
            j = np.searchsorted(ci, sg)
            first = ci[j] if j < len(ci) else -1
            opened.append("first" if ei == first else ("between" if not is_check[ei] else "late"))
        trips["opened"], trips["sig"] = opened, sig_of
        late = trips[trips["opened"] == "late"]
        rebuy = sum(bool(((trips["asset"] == x.asset) & (trips["sig"] == x.sig) & (trips["exit_time"] <= x.entry_time)
                          & (trips["exit_reason"] == "rebalanced out")).any()) for x in late.itertuples())
        # Only qualifying strategy-pairs send signals; the others' are counted as not sent.
        never = {"zero": 0, "before": 0}
        never_ids = {"zero": [], "before": []}  # (asset, signal row): to look up what the blind book made on them
        n_sig = not_sent = 0
        for a in assets:
            tr = a.trades[(a.trades["entry_i"] >= s0) & (a.trades["entry_i"] < s1)]
            if not a.qualifies:
                not_sent += len(tr)
                continue
            n_sig += len(tr)
            for k, e, x, why in zip(tr.index, tr["entry_i"], tr["exit_i"], tr["exit_reason"]):
                if (a.key, int(e)) in used:
                    continue
                j = np.searchsorted(ci, int(e))
                before = j >= len(ci) or (ci[j] >= int(x) if why == "signal" else ci[j] > int(x))
                never["before" if before else "zero"] += 1
                never_ids["before" if before else "zero"].append((a.key, int(k)))
        fills["cost"] = fills["slippage"] + fills["commission"]
        at_check = fills["time"].isin(set(mk.index[ci])) & (fills["reason"] == "rebalance")
        keyset = lambda mask, col: set(zip(trips.loc[mask, col], trips.loc[mask, "pair"]))  # noqa: E731
        sets = {"strategy exit": keyset(trips["exit_reason"] == "signal", "exit_time"),
                "optimizer exit": keyset(trips["exit_reason"] == "rebalanced out", "exit_time"),
                "first entry": keyset(trips["opened"] == "first", "entry_time"),
                "late entry": keyset(trips["opened"] == "late", "entry_time")}

        def cause(t, p):
            parts = [n for n, st in sets.items() if (t, p) in st]
            if not parts:
                return CAUSES[0]
            if "strategy exit" in parts:
                return CAUSES[5] if parts == ["strategy exit"] else CAUSES[6]
            if "optimizer exit" in parts:
                return CAUSES[4]
            if parts == ["first entry"]:
                return CAUSES[1]
            if parts == ["late entry"]:
                return CAUSES[2]
            return CAUSES[3]

        atc = fills[at_check].copy()
        atc["cause"] = [cause(t, p) for t, p in zip(atc["time"], atc["pair"])]
        g = atc.groupby("cause")["cost"].agg(["size", "sum"])
        away = fills[~at_check]
        return {
            "trips": trips, "late": len(late), "rebuy": int(rebuy),
            "on_time": int((trips["opened"] == "first").sum()), "between": int((trips["opened"] == "between").sum()),
            "closed": int((trips["exit_reason"] == "rebalanced out").sum()),
            "signals": n_sig, "held": len(used), "never": never, "never_ids": never_ids, "not_sent": not_sent,
            "n_ok": sum(a.qualifies for a in assets), "n_assets": len(assets),
            "causes": [(c, int(g.loc[c, "size"]) if c in g.index else 0, float(g.loc[c, "sum"]) if c in g.index else 0.0)
                       for c in CAUSES],
            "at_check": (len(atc), float(atc["cost"].sum())),
            "away": (len(away), float(away["cost"].sum()), away["reason"].value_counts().to_dict(),
                     int(((~fills["time"].isin(set(mk.index[ci]))) & (fills["reason"] == "rebalance")).sum())),
        }
    return _cached(run, "optimizer", make)


def versus_blind(run: Run) -> dict:
    """The blind book, and the chain of runs from it to the portfolio (fxsim.pipeline.optimizer_steps). The run makes
    them in the background (four more simulations, about a third of a second each), so Home can draw the blind book."""
    def make():
        r = run.result
        steps = r.get("steps") or optimizer_steps(market()["market"], r["assets"], r["ranges"]["sim"], r["rates"], r["ex"],
                                                  r["ps"], portfolio=r["sim"])
        rows = []
        for st in steps:
            sim, f = st["sim"], st["sim"]["fills"]
            rows.append({"key": st["key"], "name": st["name"], "final": float(sim["hourly"]["equity"].iloc[-1]),
                         "fills": len(f), "costs": float((f["slippage"] + f["commission"]).sum()) if len(f) else 0.0,
                         "carry": sim["totals"]["carry"], "interest": sim["totals"]["interest"]})
        return {"blind": steps[0]["sim"], "steps": rows}
    return _cached(run, "versus_blind", make)


def trip_signals(run: Run) -> pd.Series:
    """Each portfolio trade's signal, as "asset|k" (the Optimizer's every-signal ids): the signal of the same
    strategy–pair that was open when the trade opened (the later one if one closed as the next opened)."""
    def make():
        sim = run.result["sim"]
        trips, sig = sim["round_trips"], sim["signals"]
        out = []
        for t in trips.itertuples(index=False):
            g = sig[(sig["asset"] == t.asset) & (sig["signal_entry"] <= t.entry_time) & (sig["signal_exit"] >= t.entry_time)]
            out.append(f"{t.asset}|{int(g.sort_values('signal_entry')['signal'].iloc[-1])}" if len(g) else None)
        return pd.Series(out, index=trips.index, dtype=object)
    return _cached(run, "trip_signals", make)


def cash_path(run: Run):
    """Equity if the capital had sat as idle cash: the USD rate on all of it, for the clock time each bar covers,
    exactly as the simulation credits interest on idle equity."""
    def make():
        r = run.result
        mk = market()["market"]
        s0, s1 = mk.window(*r["ranges"]["sim"])
        growth = 1.0 + accrued(cash_rate(r["rates"], len(mk.index)), mk.dt_years)[s0:s1]
        growth[0] = 1.0  # the first bar earns nothing, as in the simulation
        return pd.Series(r["ps"].capital * np.cumprod(growth), index=mk.index[s0:s1])
    return _cached(run, "cash_path", make)


def versus_signals(run: Run):
    """Every signal of the qualifying strategy–pairs in both books, side by side: columns end _p for the portfolio
    and _b for the blind book."""
    def make():
        p, b = run.result["sim"]["signals"], versus_blind(run)["blind"]["signals"]
        return p.merge(b, on=["asset", "signal"], suffixes=("_p", "_b"))
    return _cached(run, "versus_signals", make)


CAUSES = [
    "Resize only (no trade starts or ends)",
    "Entry only, at the first check after its signal",
    "Entry only, late (the optimizer's timing)",
    "Two entries on one pair, one on time and one late",
    "Optimizer exit, netted with an entry on the same pair",
    "Strategy exit that landed on a check, alone",
    "Strategy exit that landed on a check, netted with other orders",
]


def strategy_runs(run: Run, key: str, period: str) -> dict:
    """Each pair's standalone backtest of one strategy over one period, with its frozen parameters."""
    def make():
        r = run.result
        md = market()
        mk, frames = md["market"], md["frames"]
        i0, i1 = mk.window(*r["ranges"][period])
        params = r["frozen"][key][1]
        return {p: backtest(mk, frames, key, p, params, dict(r["rates"]), i0, i1, **r["ex_of"][key].kwargs())
                for p in r["pairs_of"][key]}
    return _cached(run, f"strategy:{key}:{period}", make)


# ---- Stress tests (fxsim.stress; the scenarios in fxapp/scenarios.py) ---------------------------------------------
_STRESS_LOCK = threading.Lock()


def stress(run: Run, shock) -> dict:
    """The portfolio on a shocked market, about two seconds a run; the last 40 shocks are kept per run."""
    if shock.is_none():
        return run.result["sim"]
    memo = run.cache.setdefault("stress", {})
    if shock not in memo:
        r, md = run.result, market()
        sim = run_stressed(md["market"], md["frames"], r["assets"], {k: v[1] for k, v in r["frozen"].items()},
                           r["rates"], r["ranges"]["sim"], r["ex"], r["ps"], shock, exec_of=r["ex_of"])
        with _STRESS_LOCK:
            if len(memo) >= 40:
                memo.pop(next(iter(memo)))
            memo[shock] = sim
    return memo[shock]


def stress_measures(run: Run, sim: dict, at=None) -> dict:
    """What a stressed run comes to: return, deepest drawdown, worst day, lowest equity, and the first day's change
    from the shock on."""
    h = sim["hourly"]
    eq = h["equity"]
    cap = float(run.settings["capital"])
    daily = eq.resample("1D").last().dropna()
    day = daily.pct_change().fillna(daily.iloc[0] / cap - 1) * 100
    t0 = pd.Timestamp(at, tz="UTC") if at else eq.index[0]
    before = eq[eq.index < t0]
    start = float(before.iloc[-1]) if len(before) else cap
    after = eq[(eq.index >= t0) & (eq.index < t0 + pd.Timedelta(days=1))]
    return {"final": float(eq.iloc[-1]), "ret": (float(eq.iloc[-1]) / cap - 1) * 100,
            "mdd": float(h["drawdown"].min()) * -100, "worst_day": float(day.min()), "worst_date": day.idxmin(),
            "low": float(eq.min()), "first_day": (float(after.iloc[-1]) / start - 1) * 100 if len(after) else 0.0}


def scenario_results(run: Run, at: str) -> dict:
    """Every scenario hitting on `at`, worked through in the background (about two seconds each); the page polls this.
    {"done": n, "total": N, "rows": {scenario id: stress_measures}}."""
    from .scenarios import FUTURE, PAST, shock_of
    jobs = run.cache.setdefault("scenarios", {})
    with _STRESS_LOCK:
        job = jobs.get(at)
        if job is None:
            ids = [x[0] for x in PAST] + [x[0] for x in FUTURE]
            job = jobs[at] = {"done": 0, "total": len(ids), "rows": {}}

            def work():
                for sid in ids:
                    try:
                        job["rows"][sid] = stress_measures(run, stress(run, shock_of(sid, at)), at)
                    except Exception:   # one scenario failing leaves the others
                        traceback.print_exc()
                    job["done"] += 1
            threading.Thread(target=work, daemon=True).start()
    return job


# ---- The GARCH + mean-variance book (fxsim.garch) ----------------------------------------------------------------
GARCH_BANDS = (0.0, 0.1, 0.2, 0.3, 0.5, 1.0)


GARCH_BARS = (0.25, 0.5, 1, 2, 4)   # hours; under an hour comes from the 5-minute files


def garch_settings(s: dict, band: float, target_vol: float, bar_hours: float) -> GarchSettings:
    """The book's settings, with the run's improvements (fxsim.improve) applied."""
    on = set(s["improve"])
    return GarchSettings(band=band, target_vol=target_vol, bar_hours=bar_hours, dist="t" if "garch_t" in on else "normal",
                         refit="garch_refit" in on, dcc="garch_dcc" in on, shrink="garch_shrink" in on,
                         partial=0.5 if "band" in on else 1.0, check_hour=17 if "rollover" in on else 21)


def garch_frames(bar_hours: float) -> dict:
    """What the models are fitted on: the hourly frames, or the 15- or 30-minute closes from the 5-minute files."""
    frames = market()["frames"]
    if bar_hours >= 1:
        return frames
    m15 = history()["m15"]
    missing = [p for p in frames if p not in m15]
    if missing:
        raise ValueError(f"No 5-minute file for {', '.join(missing)}, so bars under an hour can't be made.")
    return {p: pd.DataFrame({"close": H.bars(m15[p], round(bar_hours * 60))}) for p in frames}


def garch_book(run: Run, band: float, target_vol: float, bar_hours: float) -> dict:
    """The GARCH book for these settings on the run's periods, account and costs. The fit (seconds; up to a minute
    for 15-minute bars or the monthly refit) is kept per bar length and each run (seconds) per setting."""
    r, s, md = run.result, run.settings, market()
    gs = garch_settings(s, band, target_vol, bar_hours)
    with _STRESS_LOCK:
        fits = run.cache.setdefault("garch_fit", {})
        lock = run.cache.setdefault("garch_lock", threading.Lock())
    with lock:   # two callbacks asking for the same new fit fit it once
        if bar_hours not in fits:
            fits[bar_hours] = fit_book(garch_frames(bar_hours), r["ranges"]["est"], bar_hours, gs.dist, gs.refit,
                                       gs.dcc, r["ranges"]["sim"])
    memo = run.cache.setdefault("garch", {})
    key = (band, target_vol, bar_hours)
    if key not in memo:
        memo[key] = run_garch_book(md["market"], md["frames"], r["rates"], r["ranges"]["est"], r["ranges"]["sim"],
                                   capital=float(s["capital"]), leverage_cap=r["ps"].leverage_cap,
                                   commission_pct=r["ex"].commission_pct, slip_vol_mult=r["ex"].slip_vol_mult,
                                   trail_pct=r["ex"].trail_pct, fitted=fits[bar_hours], settings=gs,
                                   direction=r["sim"]["positions"] if "garch_hybrid" in s["improve"] else None)
    return memo[key]


def garch_timeframes(run: Run, band: float, target_vol: float) -> list[dict]:
    """The book once per bar length, everything else the same."""
    out = []
    for b in GARCH_BARS:
        book = garch_book(run, band, target_vol, b)
        out.append({"bars": b, **book_measures(run, book), "rebalanced": int(book["checks"]["traded"].sum()),
                    "orders": {p: f"({m['p']},{m['q']})" for p, m in book["models"].items()}})
    return out


def book_measures(run: Run, sim: dict) -> dict:
    """The headline numbers of any book with an hourly equity path and fills."""
    h, f = sim["hourly"], sim["fills"]
    m = compute_measures(h["ret"].to_numpy(), cash_rate=run.result["cash"]["sim"], compound=True)
    return {"final": float(h["equity"].iloc[-1]), "ret": m["total_return"] * 100, "annual": m["annual_return"] * 100,
            "mdd": m["max_drawdown"] * 100, "sharpe": m["sharpe"], "fills": len(f),
            "costs": float((f["slippage"] + f["commission"]).sum()) if len(f) else 0.0}


# ---- The research note's strategies and improvements (Improvements page) ------------------------------------------
RESEARCH = tuple(k for k, v in STRATEGIES.items() if v.history)   # the strategies it adds


def variants(s: dict) -> list[tuple[str, dict]]:
    """The runs the Improvements page compares: without anything from the note, with its strategies only, and with
    its strategies and improvements (the active run). Steps that would repeat the one before are left out."""
    base = {**s, "improve": [], "strategies": [k for k in s["strategies"] if k not in RESEARCH]}
    out = [("Without the research", base)]
    if base["strategies"] != s["strategies"]:
        out.append(("With its strategies", {**s, "improve": []}))
    if s["improve"]:
        out.append(("With its strategies and improvements" if len(out) > 1 else "With its improvements", s))
    return out


def validation(run: Run) -> list[dict]:
    """Every parameter set of every strategy traded over the simulation period on each of its pairs, alone, with the
    run's own stops and costs: did tuning's pick hold up on data it never saw, and on every pair?"""
    def make():
        r, md = run.result, market()
        i0, i1 = md["market"].window(*r["ranges"]["sim"])
        rows = []
        for k in r["keys"]:
            strat = STRATEGIES[k]
            for g in strat.grid:
                pnl = {p: float(backtest(md["market"], md["frames"], k, p, g, dict(r["rates"]), i0, i1,
                                         **r["ex_of"][k].kwargs()).trades["net_pnl"].sum()) for p in r["pairs_of"][k]}
                rows.append({"key": k, "label": strat.label(g), "picked": strat.label(g) == r["frozen"][k][0], "pnl": pnl})
        return rows
    return _cached(run, "validation", make)
