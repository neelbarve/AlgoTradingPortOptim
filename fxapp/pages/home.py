"""Home: the simulation result at a glance."""
from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, graph, metric, page, tiles


def layout(run):
    r, s = run.result, run.settings
    sm = compute.summary(run)
    m, st = sm["m"], sm["stats"]
    ctx = F.context(s, "portfolio")
    h = r["sim"]["hourly"]
    eq = h["equity"].resample("1D").last().dropna()
    names = ", ".join(compute.STRATEGIES[k].name.split(" (")[0] for k in r["keys"])
    fig = T.lines(eq.index, [{"name": "Equity", "y": eq.values, "color": T.BLUE}], height=340, yprefix="$",
                  refs=[(s["capital"], f"Start {T.money(s['capital'])}")])
    return page(
        "Simulation result",
        f"{r['ranges']['sim'][0]} to {r['ranges']['sim'][1]} · starting with {T.money(s['capital'])} · "
        f"leverage capped at {s['leverage_cap']:g}× · {names} on {len(r['pairs'])} pairs · checks every "
        f"{T.hours(s['rebalance_hours'])}",
        tiles([
            ("Final equity", T.money(sm["final"]), f"from {T.money(s['capital'])}"),
            (metric("Total return", "total_return", ctx), T.pct(m["total_return"] * 100, signed=True), "over the simulation"),
            (metric("Max drawdown", "max_drawdown", ctx), T.pct(m["max_drawdown"] * 100), "deepest fall from a peak"),
            (metric("Sharpe", "sharpe", ctx), T.num(m["sharpe"], signed=True), f"against the {s['cash_pct']:g}% cash rate"),
            ("Trades taken", f"{st['trades']:,}", "positions opened and closed"),
            (metric("Win rate", "win_rate", ctx), "—" if not st["trades"] else f"{st['win_rate'] * 100:.0f}%", "of trades made money"),
            ("Fills sent to market", f"{len(r['sim']['fills']):,}", "one net order per pair each time"),
            ("Costs paid", T.money(sm["costs"]), "slippage plus transaction costs"),
        ], min_width=210),
        card("Portfolio equity", graph(fig), extra="Daily closes · dotted line: starting capital"),
    )
