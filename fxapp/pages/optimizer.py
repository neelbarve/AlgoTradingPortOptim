"""Optimizer: what the rebalance checks decided, apart from what the strategies did."""
import numpy as np
import plotly.graph_objects as go
from dash import dcc, html

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, data_table, formula, graph, grid, metric, note, page, simple_table, tiles


def layout(run):
    r = run.result
    sim = r["sim"]
    o = compute.optimizer_stats(run)
    ctx = F.context(run.settings)
    nv = o["never"]
    never_total = sum(nv.values())
    decided = o["late"] + o["closed"]
    callout = None
    if decided == 0:
        n_ok = sum(1 for a in r["assets"] if np.isfinite(a.mu) and a.mu > 0)
        callout = note(f"On this run the optimizer has little to decide. Only {n_ok} strategy–pair"
                       f"{'s' if n_ok != 1 else ''} qualify for money, so every qualifying signal is funded when it opens: "
                       "nothing was opened late or closed early.")

    reb = sim["rebalances"].copy()
    log = reb.copy()
    if len(log):
        log["time"] = log["time"].dt.strftime("%Y-%m-%d %H:%M")
        for c in ("trigger", "old_weights", "new_weights"):
            for p in T.PAIR_ORDER:
                log[c] = log[c].str.replace(p, T.pair_name(p), regex=False)
        log["reward"] = (log["reward"] * 100).round(4)
        log["risk"] = (log["risk"] * 100).round(4)
    n_unreach = int(reb["unreachable"].sum()) if len(reb) else 0

    front = sim["frontier"]
    if front is not None:
        fig = go.Figure()
        fig.add_scatter(x=front["risks"] * 100, y=front["rewards"] * 100, mode="lines", name="Frontier",
                        line=dict(color=T.BLUE, width=2), hovertemplate="risk %{x:.3f}%<br>reward %{y:.4f}%<extra></extra>")
        fig.add_scatter(x=[front["risk"] * 100], y=[front["reward"] * 100], mode="markers", name="Chosen point",
                        marker=dict(color=T.ORANGE, size=12, line=dict(color=T.SURFACE, width=2)),
                        hovertemplate="chosen<br>risk %{x:.3f}%<br>reward %{y:.4f}%<extra></extra>")
        T.style(fig, height=300, ysuffix="%", hover="closest").update_xaxes(ticksuffix="%", title=dict(text="Standard deviation per trade"))
        fig.update_yaxes(title=dict(text="Expected return per trade"))
        held = ", ".join(f"{T.asset_name(l)} {w:.2f}×" for l, w in zip(front["labels"], front["weights"]) if w > 0)
        frontier = card(metric("Efficient frontier at the latest rebalance that held a position", "frontier", ctx), graph(fig),
                        note=f"{front['time']:%Y-%m-%d %H:%M} UTC, {len(front['labels'])} open signals. Held: {held}.")
    else:
        frontier = card("Efficient frontier", html.P("No rebalance held a position, so there is no frontier to show.", className="note"))

    away_n, away_cost, away_reasons, away_exits = o["away"]
    away_parts = [f"{away_exits:,} strategy exits at a bar with no check"] + \
                 [f"{n:,} {k}" + ("s" if n != 1 and not k.endswith("s") else "") for k, n in away_reasons.items() if k != "rebalance"]
    return page(
        "Optimizer",
        html.Span(["What the rebalance checks decided, apart from what the strategies did. A trade counts as ",
                   html.Strong("opened by rebalancing"), " when it opened at a later check than the first one after its signal, "
                   "and as ", html.Strong("closed by rebalancing"), " when the optimizer gave it zero weight. Fills are every "
                   "order sent at a check, split by cause. Entries between checks are on the ",
                   dcc.Link("Trades", href="/trades"), " page."]),
        callout,
        tiles([("Trades opened by rebalancing", f"{o['late']:,}", f"{o['rebuy']:,} buy back a signal the optimizer had dropped"),
               ("Trades closed by rebalancing", f"{o['closed']:,}", "given zero weight by the optimizer"),
               ("Opened at the first check", f"{o['on_time']:,}", "the signal set the timing"),
               ("Opened between checks", f"{o['between']:,}", "into capital an exit freed"),
               ("Signals never held", f"{never_total:,}", f"of {o['signals']:,} in the simulation")], min_width=200),
        grid(
            card("Signals never held",
                 simple_table(["Why", "Qualifies", "Doesn't qualify", "All"], [
                     ["Open at a check, given zero weight (the optimizer's choice)", f"{nv['zero_ok']:,}", f"{nv['zero_no']:,}",
                      f"{nv['zero_ok'] + nv['zero_no']:,}"],
                     ["Closed before any check came (the schedule's effect)", f"{nv['before_ok']:,}", f"{nv['before_no']:,}",
                      f"{nv['before_ok'] + nv['before_no']:,}"]],
                     total=["Total", f"{nv['zero_ok'] + nv['before_ok']:,}", f"{nv['zero_no'] + nv['before_no']:,}", f"{never_total:,}"]),
                 note=['"Qualifies" means a positive estimate after costs and cash ', formula("est_excess", ctx), "."]),
            card("Fills sent at a check, by cause",
                 simple_table(["Cause", "Fills", "Costs"], [[c, f"{n:,}", T.money(cost)] for c, n, cost in o["causes"]],
                              total=["Total at a check", f"{o['at_check'][0]:,}", T.money(o["at_check"][1])]),
                 note=f"Away from a check: {away_n:,} fills ({T.money(away_cost)}): " + ", ".join(away_parts) + "."),
            min_width=520,
        ),
        card("Rebalance log",
             data_table(log, [("time", "Time (UTC)", "text"), ("trigger", "Trigger", "text"), ("open_signals", "Open signals", "num"),
                              ("old_weights", "Old weights (× equity)", "text"), ("new_weights", "New weights (× equity)", "text"),
                              ("reward", "Expected return (%)", "num"), ("risk", "Risk (%)", "num"),
                              ("unreachable", "Unreachable", "text"), ("note", "Note", "text")], page_size=12),
             extra=[f"{len(reb):,} rebalances, {n_unreach:,} flagged unreachable · expected return and risk ",
                    formula("rebalance", ctx)]),
        frontier,
    )
