"""Portfolio simulation: a margin account holding the strategies' open signals.

A signal's life (entry, exit, trailing stop, target) comes from the strategy's
own backtest. The portfolio decides only how much of each open signal to hold.
Only strategy-pairs that qualify (a positive estimate after costs and cash) send
signals; the others' signals never reach the portfolio.

Exits are immediate: a strategy exit closes the position at the next bar's
open and a stop or target closes it inside the bar. Everything else waits for
the rebalance check, which runs on a fixed clock schedule (every 4 hours by
default). A check does nothing unless a signal opened or closed since the
previous check, or leverage has drifted above the cap; then it re-optimizes
over the open signals. New
signals are therefore entered at the first check after they appear, if they
are still open. Rebalance trades fill at that bar's open.

Entering between checks (on by default): when exits since the last check have
freed capital, a signal that appeared since that check can take it at once,
at the next bar's open, instead of waiting. A signal on a pair where the account holds the other side still
waits. Several such signals share the freed capital in the optimizer's mix
(estimated return / variance). Positions already held are not resized; the
next check re-optimizes everything as usual.

The account holds one net position per pair. When several strategies trade the
same pair, only the net change is sent to market, so moving weight between
them costs nothing unless the pair's net position changes. Every fill pays a
transaction cost and volatility-scaled slippage.

Average cost: every position (one signal's life, however often it is resized,
dropped or bought back) keeps the P&L of the units it holds that no sale has
taken out yet (price moves, carry and the cost of buying them) and what its
sales have realized. A sale realizes the sold units' share of the first, less
the sale's own cost. The average cost is the break-even price: what was paid,
plus adds, minus what sales took out, with costs and carry, per unit held, so
closing the rest there leaves the signal's whole P&L at zero.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import REBALANCE_HOURS
from .data import Market
from .data import currencies as pair_currencies
from .measures import drawdown_series
from .optimizer import frontier, optimize_weights
from .rates import cash_rate, per_bar
from .strategies import carry_diff


def clock_schedule(index: pd.DatetimeIndex, i0: int, i1: int, hours: float) -> np.ndarray:
    """Rebalance checks every `hours` of clock time, counted from midnight UTC of the first day.

    A check fires on the first bar at or after each scheduled time, so one that lands while the
    market is shut fires at the next open. With hourly bars, a 1-hour interval checks on every bar.
    """
    flags = np.zeros(len(index), dtype=bool)
    if i1 <= i0:
        return flags
    start = index[i0].normalize()
    elapsed = ((index[i0:i1] - start) / pd.Timedelta(hours=1)).to_numpy()
    slot = np.floor(elapsed / float(hours))
    new = np.ones(i1 - i0, dtype=bool)
    new[1:] = slot[1:] != slot[:-1]
    flags[i0:i1] = new
    return flags


def every_bar(index: pd.DatetimeIndex, i0: int, i1: int, hours: float = 1.0) -> np.ndarray:
    """A check on every bar, so each signal is acted on at its own fill (the blind book's schedule)."""
    flags = np.zeros(len(index), dtype=bool)
    flags[i0:i1] = True
    return flags


# What a position's log records for each buy and sale (positions_log), and the sales among them.
EVENT_COLS = ["time", "asset", "signal", "kind", "side", "units", "price", "cost", "realized", "signal_total",
              "units_after", "avg_cost"]
SALE_KINDS = ("trim", "signal", "rebalanced out", "trailing stop", "target", "end of simulation")
# The fills and rebalance logs keep their columns when empty (a run where nothing qualifies trades nothing).
FILL_COLS = ["time", "pair", "side", "notional", "price", "slippage", "commission", "reason"]
REBALANCE_COLS = ["time", "trigger", "open_signals", "old_weights", "new_weights", "reward", "risk", "unreachable", "note"]
# One row per signal (signals): how the account took it ("entered": first check, later check, between checks or
# never) and what it made.
SIGNAL_COLS = ["asset", "pair", "signal", "side", "signal_entry", "signal_exit", "exit_reason", "entered", "first_held",
               "entry_price", "avg_cost", "peak_weight", "adds", "trims", "price_pnl", "carry", "costs", "net_pnl"]


@dataclass
class Asset:
    """One strategy on one pair, with its fixed per-trade estimates."""

    key: str
    strategy: str
    pair: str
    trades: pd.DataFrame  # the strategy's trades over the simulation window
    mu: float             # per-trade expected return above cash
    sigma: float          # per-trade standard deviation
    downside: float = np.nan  # per-trade downside deviation, after costs and cash (best-Sortino objective)

    @property
    def qualifies(self) -> bool:
        """A positive estimate after costs and cash. Only these send signals to the portfolio."""
        return bool(np.isfinite(self.mu) and self.mu > 0)


def simulate(
    market: Market,
    assets: list[Asset],
    i0: int,
    i1: int,
    *,
    capital: float,
    leverage_cap: float,
    expo_cap: float,
    objective: str,
    risk_cap: float,
    reward_floor: float,
    commission_pct: float,
    slip_vol_mult: float,
    min_trade_frac: float,
    rates: dict,
    rebalance_hours: float = REBALANCE_HOURS,
    enter_between_checks: bool = True,
    optimizer=optimize_weights,
    schedule=None,
    resize_on_drift: bool = True,
) -> dict:
    """optimizer and schedule are replaceable stages: optimizer(mu, sigma, w_cur, E, **settings) returns
    (weights, info) like optimizer.optimize_weights; schedule(index, i0, i1, hours) returns a boolean
    array marking the bars where a rebalance check happens (default: clock_schedule).
    enter_between_checks: let new signals take capital freed by exits before the next check
    (see the module docstring); False gives the original check-only behaviour.
    resize_on_drift: a check also re-optimizes when leverage has drifted above the cap (False: only when
    a signal opened or closed, as the blind book does)."""
    A = len(assets)
    is_check = (schedule or clock_schedule)(market.index, i0, i1, rebalance_hours)
    comm = commission_pct / 100.0
    dt = market.dt_years
    index = market.index
    arr = [market.pairs[a.pair] for a in assets]
    pair_list = list(dict.fromkeys(a.pair for a in assets))
    members = [np.array([j for j, a in enumerate(assets) if a.pair == p]) for p in pair_list]
    pair_of = np.array([pair_list.index(a.pair) for a in assets])
    N = len(index)
    carry = np.array([per_bar(carry_diff(a.pair, rates), N) / 100.0 for a in assets]).reshape(A, N)
    cash = cash_rate(rates, N)   # idle cash earns the USD rate
    mu = np.array([a.mu for a in assets], dtype=float)
    sigma = np.array([a.sigma for a in assets], dtype=float)
    downside = np.array([a.downside for a in assets], dtype=float)
    mu = np.where(np.isfinite(mu), mu, -1.0)  # no estimate -> never held
    currencies = sorted({c for a in assets for c in pair_currencies(a.pair)} - {"USD"})
    base = [pair_currencies(a.pair)[0] for a in assets]
    quote = [pair_currencies(a.pair)[1] for a in assets]

    # Index each asset's signal events by bar. A strategy-pair that doesn't qualify sends none:
    # the portfolio never sees its signals, so they can't trigger a check or affect anything.
    entries: dict[int, list] = {}
    exits_open: dict[int, list] = {}
    exits_intra: dict[int, list] = {}
    exits_end: dict[int, list] = {}
    for a, asset in enumerate(assets):
        if not asset.qualifies:
            continue
        for k, t in enumerate(asset.trades.itertuples(index=False)):  # k: the signal's row in the asset's trades
            entries.setdefault(int(t.entry_i), []).append((a, int(t.direction), k))
            if t.exit_reason == "signal":
                exits_open.setdefault(int(t.exit_i), []).append(a)
            elif t.exit_reason == "end":
                exits_end.setdefault(int(t.exit_i), []).append(a)
            else:
                exits_intra.setdefault(int(t.exit_i), []).append((a, float(t.exit_price), t.exit_reason))

    units = np.zeros(A)
    mark = np.zeros(A)
    dirn = np.zeros(A, dtype=int)
    active = np.zeros(A, dtype=bool)
    equity = capital

    n = i1 - i0
    eq_path = np.zeros(n)
    gross_path = np.zeros(n)
    expo_path = np.zeros((n, len(currencies)))
    pos_path = np.zeros((n, len(pair_list)))
    pair_pnl = np.zeros((n, len(pair_list)))
    totals = {"price_pnl": 0.0, "carry": 0.0, "interest": 0.0, "slippage": 0.0, "commission": 0.0}
    rebalances: list[dict] = []
    between: list[dict] = []
    fills: list[dict] = []
    round_trips: list[dict] = []
    open_rt: list[dict | None] = [None] * A
    last_solved = None
    pending: list[str] = []
    freed = 0.0                    # USD notional closed by exits since the last check and not yet re-used
    since_check: set[int] = set()  # assets whose signal appeared after the last check

    # Average cost (module docstring). Per asset: the P&L of the units held that no sale has taken out yet, what
    # the current signal's sales have realized, the signal (its row in the asset's trades), and whether it has been
    # held. Per signal: its P&L split and counts. Per qualifying asset and hour: average cost and USD size.
    unreal = np.zeros(A)
    realized = np.zeros(A)
    sig = np.full(A, -1)
    bought = np.zeros(A, dtype=bool)
    last_avg = np.full(A, np.nan)              # average cost just before the latest sale
    per_signal: dict[tuple[int, int], dict] = {}
    events: list[dict] = []
    tracked = [a for a in range(A) if assets[a].qualifies]
    avg_path = {a: np.full(i1 - i0, np.nan) for a in tracked}
    size_path = {a: np.zeros(i1 - i0) for a in tracked}

    # Per-bar P&L by asset, also credited to the asset's open round trip and its signal.
    b_price, b_carry, b_cost = np.zeros(A), np.zeros(A), np.zeros(A)

    def credit(a: int, price: float = 0.0, carry_: float = 0.0, cost: float = 0.0) -> None:
        b_price[a] += price
        b_carry[a] += carry_
        b_cost[a] += cost
        r = open_rt[a]
        if r is not None:
            r["price_pnl"] += price
            r["carry"] += carry_
            r["costs"] += cost
        unreal[a] += price + carry_  # a fill's cost goes in through buy() or sell()
        if sig[a] >= 0:
            st = per_signal[(a, int(sig[a]))]
            st["price_pnl"] += price
            st["carry"] += carry_
            st["costs"] += cost

    def begin(a: int, k: int) -> None:
        """A new signal for asset a: its position starts empty."""
        sig[a], unreal[a], realized[a], bought[a] = k, 0.0, 0.0, False
        per_signal[(a, k)] = {"price_pnl": 0.0, "carry": 0.0, "costs": 0.0, "first_i": None,
                              "entry_price": np.nan, "avg_cost": np.nan, "adds": 0, "trims": 0}

    def avg_cost(a: int, d: int, held: float, price: float, qv: float) -> float:
        """The price at which closing `held` units leaves the signal's whole P&L at zero."""
        return price - (unreal[a] + realized[a]) / (d * held * qv) if held > 0 else np.nan

    def log(i: int, a: int, kind: str, d: int, change: float, price: float, cost: float, pnl: float,
            after: float, avg: float) -> None:
        events.append({"time": index[i], "asset": assets[a].key, "signal": int(sig[a]), "kind": kind,
                       "side": "long" if d > 0 else "short", "units": change, "price": price, "cost": cost,
                       "realized": pnl, "signal_total": realized[a], "units_after": after, "avg_cost": avg})

    def buy(i: int, a: int, d: int, held: float, added: float, price: float, qv: float, cost: float) -> None:
        """Units added to a position: their cost joins the P&L still held."""
        kind = "add" if held > 0 else ("re-entry" if bought[a] else "entry")
        bought[a] = True
        unreal[a] -= cost
        st = per_signal[(a, int(sig[a]))]
        if st["first_i"] is None:
            st["first_i"], st["entry_price"] = i, price
        st["adds"] += kind == "add"
        log(i, a, kind, d, added, price, cost, np.nan, held + added, avg_cost(a, d, held + added, price, qv))

    def sell(i: int, a: int, d: int, held: float, sold: float, price: float, qv: float, cost: float, kind: str) -> None:
        """A sale realizes the sold units' share of the P&L still held, less its own cost."""
        last_avg[a] = avg_cost(a, d, held, price, qv)
        f = min(sold / held, 1.0)
        pnl = f * unreal[a] - cost
        unreal[a] -= f * unreal[a]
        realized[a] += pnl
        st = per_signal[(a, int(sig[a]))]
        st["avg_cost"] = last_avg[a]
        st["trims"] += kind == "trim"
        log(i, a, kind, d, -sold, price, cost, pnl, held - sold, avg_cost(a, d, held - sold, price, qv))

    def start_rt(a: int, i: int, notional: float) -> None:
        open_rt[a] = {"asset": assets[a].key, "pair": assets[a].pair,
                      "side": "long" if dirn[a] > 0 else "short", "entry_time": index[i],
                      "entry_price": arr[a].open[i], "peak_notional": notional,
                      "price_pnl": 0.0, "carry": 0.0, "costs": 0.0}

    def end_rt(a: int, i: int, price: float, reason: str) -> None:
        r = open_rt[a]
        if r is None:
            return
        r["exit_time"], r["exit_price"], r["exit_reason"] = index[i], price, reason
        r["avg_cost"] = last_avg[a]  # sell() runs just before
        r["hours_held"] = (r["exit_time"] - r["entry_time"]).total_seconds() / 3600.0
        r["net_pnl"] = r["price_pnl"] + r["carry"] - r["costs"]
        round_trips.append(r)
        open_rt[a] = None

    def exposure_matrix(ids):
        E = np.zeros((len(currencies), len(ids)))
        for j, a in enumerate(ids):
            if base[a] != "USD":
                E[currencies.index(base[a]), j] = dirn[a]
            if quote[a] != "USD":
                E[currencies.index(quote[a]), j] = -dirn[a]
        return E

    def fund_between(i: int, px: np.ndarray, eq_now: float) -> dict[int, float]:
        """Between checks: give the capital freed by exits to signals that appeared since the last check.

        Every signal here qualifies (the others are never sent); one on a pair where the account holds the
        other side waits for the check, and if new signals disagree on a pair only the side with the
        best estimate qualifies (the check's rule). They share the room in proportion to
        estimated return / variance, cut back to the currency cap; a size under the smallest
        trade worth making is skipped. Returns {asset: USD notional} for the positions opened."""
        room = min(freed, leverage_cap * eq_now - float(np.sum(units * px)))
        if room <= max(min_trade_frac, 1e-9) * eq_now:
            return {}
        cand = [a for a in sorted(since_check)
                if active[a] and units[a] == 0 and mu[a] > 0 and np.isfinite(sigma[a]) and sigma[a] > 0
                and not any(units[b] > 0 and dirn[b] != dirn[a] for b in members[pair_of[a]])]
        for p in {pair_of[a] for a in cand}:
            same = [a for a in cand if pair_of[a] == p]
            if len({dirn[a] for a in same}) > 1:
                keep = dirn[max(same, key=lambda a: mu[a])]
                cand = [a for a in cand if pair_of[a] != p or dirn[a] == keep]
        if not cand:
            return {}
        mix = np.array([mu[a] / sigma[a] ** 2 for a in cand])
        size = room * mix / mix.sum()
        # Currency cap: scale the new positions down until no currency's net exposure passes it.
        if currencies:
            held_e = exposure_matrix(range(A)) @ (units * px)
            add_e = exposure_matrix(cand) @ size
            k = 1.0
            for e, d in zip(held_e, add_e):
                if abs(d) > 1e-12:
                    limit = expo_cap * eq_now - (abs(e) if e * d >= 0 else -abs(e))
                    k = min(k, max(limit, 0.0) / abs(d))
            size *= k
        return {a: float(s) for a, s in zip(cand, size) if s >= min_trade_frac * eq_now and s > 1e-6}

    def market_fill(i: int, a: int, signed_notional: float, price: float, reason: str) -> float:
        """Send one order to market. Returns its total cost and logs the fill."""
        size = abs(signed_notional)
        s = slip_vol_mult * arr[a].vol[i] * size
        c = comm * size
        totals["slippage"] += s
        totals["commission"] += c
        fills.append({"time": index[i], "pair": assets[a].pair,
                      "side": "buy" if signed_notional > 0 else "sell", "notional": size,
                      "price": price, "slippage": s, "commission": c, "reason": reason})
        return s + c

    for i in range(i0, i1):
        b_price[:] = 0.0
        b_carry[:] = 0.0
        b_cost[:] = 0.0
        interest = 0.0
        held = np.nonzero(units)[0]

        # Carry and cash interest for the time since the previous bar.
        gross = 0.0
        if i > i0:
            for a in held:
                notional = units[a] * mark[a] * arr[a].q_usd[i - 1]
                gross += notional
                credit(a, carry_=notional * dirn[a] * carry[a, i - 1] * dt[i])
            idle = max(equity - gross / leverage_cap, 0.0)
            interest = idle * cash[i - 1] * dt[i]

        triggers, pending = pending, []
        exiting = exits_open.get(i, ())
        entering = entries.get(i, ())

        # A rebalance check happens only on the schedule, and only acts when the
        # open signals changed since the last check or leverage drifted past the cap.
        # Drift smaller than the smallest trade worth making is left alone.
        drifted = (resize_on_drift and bool(is_check[i]) and equity > 0
                   and gross / equity > leverage_cap + max(min_trade_frac, 1e-4))
        if drifted:
            triggers.append("leverage above cap")
        do_rebalance = bool(is_check[i]) and bool(triggers or exiting or entering)
        # A signal from an earlier bar may still be waiting for capital that a stop has since freed.
        waiting = (enter_between_checks and not do_rebalance and freed > 0
                   and any(active[a] and units[a] == 0 for a in since_check))

        # ---- Open of the bar: signal exits (always immediate), new signals, and the rebalance if due.
        funded: dict[int, float] = {}
        if exiting or entering or do_rebalance or waiting:
            for a in held:
                op = arr[a].open[i]
                credit(a, price=units[a] * dirn[a] * (op - mark[a]) * arr[a].q_usd[i])
                mark[a] = op
            px = np.array([p.open[i] * p.q_usd[i] for p in arr])  # USD per base unit
            before = units * dirn * px                            # signed notional per asset
            units0, dirn0 = units.copy(), dirn.copy()             # for the positions' log
            closing: dict[int, str] = {}
            starting: dict[int, int] = {}                         # asset -> the signal starting now

            for a in exiting:
                if units[a] > 0:
                    closing[a] = "signal"
                    freed += abs(before[a])
                units[a], active[a] = 0.0, False
                triggers.append(f"exit {assets[a].key}")
            for a, d, k in entering:
                active[a], dirn[a] = True, d
                since_check.add(a)
                starting[a] = k
                triggers.append(f"entry {assets[a].key}")

            eq_now = equity + b_price.sum() + b_carry.sum() + interest
            ids = np.nonzero(active)[0] if do_rebalance else np.array([], dtype=int)
            row = {"time": index[i], "trigger": "; ".join(triggers), "open_signals": len(ids),
                   "old_weights": "", "new_weights": "", "reward": 0.0, "risk": 0.0,
                   "unreachable": False, "note": ""}
            if len(ids) and eq_now > 0:
                cur = units[ids] * px[ids]
                w_cur = cur / eq_now
                # Opposite signals on one pair: only the side with the best estimate may be held.
                allowed = np.ones(len(ids), dtype=bool)
                for pair in {assets[a].pair for a in ids}:
                    same = [j for j, a in enumerate(ids) if assets[a].pair == pair]
                    if len({dirn[ids[j]] for j in same}) > 1:
                        keep = dirn[ids[max(same, key=lambda j: mu[ids[j]])]]
                        for j in same:
                            allowed[j] = dirn[ids[j]] == keep
                E = exposure_matrix(ids)
                cost_rate = comm + slip_vol_mult * np.array([arr[a].vol[i] for a in ids])
                w_new, info = optimizer(
                    mu[ids], sigma[ids], w_cur, E,
                    cap=leverage_cap, expo_cap=expo_cap, objective=objective,
                    risk_cap=risk_cap, reward_floor=reward_floor, slip=cost_rate, allowed=allowed,
                    downside=downside[ids],
                )
                for j, a in enumerate(ids):
                    target = w_new[j] * eq_now
                    # Resizing an existing position by less than the minimum is skipped.
                    if cur[j] > 0 and target > 0 and abs(target - cur[j]) < min_trade_frac * eq_now:
                        w_new[j] = w_cur[j]
                        continue
                    if abs(target - cur[j]) > 1e-6:
                        units[a] = target / px[a]
                        mark[a] = arr[a].open[i]
                        if target == 0.0:
                            closing[a] = "rebalanced out"
                labels = [assets[a].key for a in ids]
                row.update(
                    old_weights=", ".join(f"{l} {w:.2f}" for l, w in zip(labels, w_cur) if w > 1e-6),
                    new_weights=", ".join(f"{l} {w:.2f}" for l, w in zip(labels, w_new) if w > 1e-6),
                    reward=info["reward"], risk=info["risk"],
                    unreachable=info["unreachable"], note=info["note"],
                )
                if (w_new > 0).any():
                    last_solved = {"time": index[i], "mu": mu[ids].copy(), "sigma": sigma[ids].copy(),
                                   "E": E, "allowed": allowed, "labels": labels, "weights": w_new.copy(),
                                   "reward": info["reward"], "risk": info["risk"]}
            elif enter_between_checks and not do_rebalance and freed > 0 and eq_now > 0:
                room = min(freed, leverage_cap * eq_now - float(np.sum(units * px)))
                funded = fund_between(i, px, eq_now)
                for a, notional in funded.items():
                    units[a] = notional / px[a]
                    mark[a] = arr[a].open[i]
                    freed -= notional
                    between.append({"time": index[i], "asset": assets[a].key, "pair": assets[a].pair,
                                    "side": "long" if dirn[a] > 0 else "short",
                                    "weight": notional / eq_now, "room": room / eq_now})
            # One net order per pair; its cost is shared among the assets that changed.
            change = units * dirn * px - before
            # A check prompted only by drift that ends up trading nothing is not logged.
            if do_rebalance and (triggers != ["leverage above cap"] or np.abs(change).max() > 1e-6):
                rebalances.append(row)
            share = np.zeros(A)
            for k, mem in enumerate(members):
                net = change[mem].sum()
                if abs(net) < 1e-6:
                    continue
                reason = "entry between checks" if any(a in funded for a in mem) else "rebalance"
                cost = market_fill(i, int(mem[0]), net, arr[mem[0]].open[i], reason)
                moved = np.abs(change[mem])
                share[mem] = cost * moved / moved.sum()

            # Round-trip bookkeeping, and each position's buys and sales (a signal ending hands over to the next here).
            for a in range(A):
                size_before, size_after = abs(before[a]), units[a] * px[a]
                op, qv = arr[a].open[i], arr[a].q_usd[i]
                if a in closing:
                    part = share[a] * size_before / (size_before + size_after) if size_before + size_after > 0 else 0.0
                    credit(a, cost=part)
                    sell(i, a, int(dirn0[a]), units0[a], units0[a], op, qv, part, closing[a])
                    end_rt(a, i, op, closing[a])
                    if a in starting:
                        begin(a, starting[a])
                    if size_after > 0:
                        start_rt(a, i, size_after)
                        credit(a, cost=share[a] - part)
                        buy(i, a, int(dirn[a]), 0.0, units[a], op, qv, share[a] - part)
                elif size_after > 0 or share[a] > 0:
                    if a in starting:
                        begin(a, starting[a])
                    if open_rt[a] is None and size_after > 0:
                        start_rt(a, i, size_after)
                    credit(a, cost=share[a])
                    if units[a] > units0[a]:
                        buy(i, a, int(dirn[a]), units0[a], units[a] - units0[a], op, qv, share[a])
                    elif units[a] < units0[a]:
                        sell(i, a, int(dirn[a]), units0[a], units0[a] - units[a], op, qv, share[a], "trim")
                    if open_rt[a] is not None:
                        open_rt[a]["peak_notional"] = max(open_rt[a]["peak_notional"], size_after)
                elif a in starting:
                    begin(a, starting[a])  # a signal waiting for capital

        # Between checks, entries and exits wait in the queue for the next one.
        if not do_rebalance:
            pending = triggers
        # A check has seen every signal and set every weight, so nothing freed before it carries over.
        if is_check[i]:
            freed = 0.0
            since_check.clear()

        # ---- Inside the bar: trailing stops and targets close at once; the rest waits for the next check.
        for a, px_exit, reason in exits_intra.get(i, ()):
            qv = arr[a].q_usd[i]
            if units[a] > 0:
                freed += units[a] * px_exit * qv
                credit(a, price=units[a] * dirn[a] * (px_exit - mark[a]) * qv)
                cost = market_fill(i, a, -dirn[a] * units[a] * px_exit * qv, px_exit, reason)
                credit(a, cost=cost)
                sell(i, a, int(dirn[a]), units[a], units[a], px_exit, qv, cost, reason)
                end_rt(a, i, px_exit, reason)
            units[a], active[a] = 0.0, False
            pending.append(f"{reason} {assets[a].key}")

        # ---- Close of the bar: value open positions.
        gross_close = 0.0
        for a in np.nonzero(units)[0]:
            cl, qv = arr[a].close[i], arr[a].q_usd[i]
            credit(a, price=units[a] * dirn[a] * (cl - mark[a]) * qv)
            mark[a] = cl
            notional = units[a] * cl * qv
            gross_close += notional
            if a in avg_path:
                avg_path[a][i - i0] = avg_cost(a, int(dirn[a]), units[a], cl, qv)
                size_path[a][i - i0] = notional
            pos_path[i - i0, pair_of[a]] += notional * dirn[a]
            if base[a] != "USD":
                expo_path[i - i0, currencies.index(base[a])] += notional * dirn[a]
            if quote[a] != "USD":
                expo_path[i - i0, currencies.index(quote[a])] -= notional * dirn[a]

        # Signals still open when the window ends are closed at the last close.
        for a in exits_end.get(i, ()):
            if units[a] > 0:
                cl, qv = arr[a].close[i], arr[a].q_usd[i]
                cost = market_fill(i, a, -dirn[a] * units[a] * cl * qv, cl, "end of simulation")
                credit(a, cost=cost)
                sell(i, a, int(dirn[a]), units[a], units[a], cl, qv, cost, "end of simulation")
                end_rt(a, i, cl, "end of simulation")
            units[a], active[a] = 0.0, False

        equity += b_price.sum() + b_carry.sum() + interest - b_cost.sum()
        totals["price_pnl"] += b_price.sum()
        totals["carry"] += b_carry.sum()
        totals["interest"] += interest
        net_by_asset = b_price + b_carry - b_cost
        for k, mem in enumerate(members):
            pair_pnl[i - i0, k] = net_by_asset[mem].sum()
        eq_path[i - i0] = equity
        gross_path[i - i0] = gross_close
        scale = equity if equity > 0 else 1.0
        expo_path[i - i0] /= scale
        pos_path[i - i0] /= scale

    idx = index[i0:i1]
    hourly = pd.DataFrame({"equity": eq_path, "gross_notional": gross_path}, index=idx)
    hourly["ret"] = hourly["equity"].pct_change().fillna(eq_path[0] / capital - 1.0)
    hourly["leverage"] = hourly["gross_notional"] / hourly["equity"]
    hourly["drawdown"] = drawdown_series(eq_path, capital)

    front = None
    if last_solved is not None:
        m = np.where(last_solved["allowed"], last_solved["mu"], -1.0)
        risks, rewards = frontier(m, last_solved["sigma"], last_solved["E"], cap=leverage_cap, expo_cap=expo_cap)
        front = {**last_solved, "risks": risks, "rewards": rewards}

    # One row per signal of the qualifying strategy-pairs, held or not: how the account took it and what it made.
    check_bars = np.nonzero(is_check[i0:i1])[0] + i0
    signal_rows = []
    for a in tracked:
        for k, t in enumerate(assets[a].trades.itertuples(index=False)):
            st = per_signal.get((a, k)) or {"price_pnl": 0.0, "carry": 0.0, "costs": 0.0, "first_i": None,
                                            "entry_price": np.nan, "avg_cost": np.nan, "adds": 0, "trims": 0}
            e, x, first = int(t.entry_i), int(t.exit_i), st["first_i"]
            if first is None:
                entered = "never"
            else:
                j = np.searchsorted(check_bars, e)
                first_check = int(check_bars[j]) if j < len(check_bars) else -1
                entered = "first check" if first == first_check else ("later check" if is_check[first] else "between checks")
            w = slice(max(e, i0) - i0, min(x, i1 - 1) - i0 + 1)
            peak = float(np.max(size_path[a][w] / eq_path[w])) if w.stop > w.start else 0.0
            signal_rows.append({
                "asset": assets[a].key, "pair": assets[a].pair, "signal": k, "side": "long" if t.direction > 0 else "short",
                "signal_entry": index[e], "signal_exit": index[x], "exit_reason": t.exit_reason, "entered": entered,
                "first_held": index[first] if first is not None else pd.NaT, "entry_price": st["entry_price"],
                "avg_cost": st["avg_cost"], "peak_weight": peak, "adds": st["adds"], "trims": st["trims"],
                "price_pnl": st["price_pnl"], "carry": st["carry"], "costs": st["costs"],
                "net_pnl": st["price_pnl"] + st["carry"] - st["costs"]})

    rt_cols = ["asset", "pair", "side", "entry_time", "exit_time", "hours_held", "entry_price",
               "exit_price", "exit_reason", "avg_cost", "peak_notional", "price_pnl", "carry", "costs", "net_pnl"]
    return {
        "hourly": hourly,
        "exposure": pd.DataFrame(expo_path, index=idx, columns=currencies),
        "positions": pd.DataFrame(pos_path, index=idx, columns=pair_list),
        "pair_pnl": pd.DataFrame(pair_pnl, index=idx, columns=pair_list).cumsum(),
        "rebalances": pd.DataFrame(rebalances, columns=REBALANCE_COLS),
        "between_entries": pd.DataFrame(between, columns=["time", "asset", "pair", "side", "weight", "room"]),
        "fills": pd.DataFrame(fills, columns=FILL_COLS),
        "round_trips": pd.DataFrame(round_trips, columns=rt_cols),
        "signals": pd.DataFrame(signal_rows, columns=SIGNAL_COLS),
        "positions_log": pd.DataFrame(events, columns=EVENT_COLS),
        "position_paths": {assets[a].key: pd.DataFrame({"avg_cost": avg_path[a], "notional": size_path[a]}, index=idx)
                           for a in tracked},
        "totals": {k: float(v) for k, v in totals.items()},
        "frontier": front,
        "hours_over_cap": int((hourly["leverage"] > leverage_cap * 1.0001).sum()),
    }
