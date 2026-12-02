"""Home: the simulation result at a glance."""
from dash import Input, Output, no_update

from .. import charts
from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, formula, metric, page, ret, tiles


def layout(run):
    r, s = run.result, run.settings
    sm = compute.summary(run)
    m, st = sm["m"], sm["stats"]
    ctx = F.context(s, "portfolio")
    names = ", ".join(compute.STRATEGIES[k].name.split(" (")[0] for k in r["keys"])
    return page(
        "Simulation result",
        f"{r['ranges']['sim'][0]} to {r['ranges']['sim'][1]} · starting with {T.money(s['capital'])} · "
        f"leverage capped at {s['leverage_cap']:g}× · {names} on {len(r['pairs'])} pairs · checks every "
        f"{T.hours(s['rebalance_hours'])}",
        tiles([
            ("Final equity", T.money(sm["final"]), f"from {T.money(s['capital'])}"),
            (metric("Total return", "total_return", ctx), ret(m["total_return"] * 100), "over the simulation"),
            (metric("Max drawdown", "max_drawdown", ctx), T.pct(m["max_drawdown"] * 100), "deepest fall from a peak"),
            (metric("Sharpe", "sharpe", ctx), T.num(m["sharpe"], signed=True),
             f"above cash at the USD rate, {r['cash']['sim'] * 100:.2f}% on average"),
            ("Trades taken", f"{st['trades']:,}", "positions opened and closed"),
            (metric("Win rate", "win_rate", ctx), "—" if not st["trades"] else f"{st['win_rate'] * 100:.0f}%", "of trades made money"),
            ("Fills sent to market", f"{len(r['sim']['fills']):,}", "one net order per pair each time"),
            ("Costs paid", T.money(sm["costs"]), "slippage plus transaction costs"),
        ], columns=4),
        card("Portfolio equity", charts.time_chart("home", run),
             note=["Triangles are buys (up for a long, down for a short), circles are sales and crosses are stops; hover a "
                   "day for its trades and what each sale realized ", formula("sale_pnl", ctx), ", and click a marker to "
                   "open its trades in the trade list (the blind book's, in the Optimizer's list of signals). Daily points; "
                   "zoom in to "
                   f"{charts.HOURLY_DAYS} days or less for every hour, and double-click to see it all again. Click the "
                   "legend to show the blind book, with its buys and sales (the same signals without the optimizer ",
                   formula("blind_book", ctx), "), or idle cash earning the USD policy rate."],
             extra="Dotted line: starting capital"),
    )


def register(app):
    @app.callback(Output("url", "href", allow_duplicate=True), Input("chart-pick", "data"), prevent_initial_call=True)
    def open_trades(pick):
        """A click on a trade marker opens its trades: the portfolio's in the Trades page's trade list, the blind book's
        (shown from the legend) in the Optimizer's every-signal table."""
        picked = charts.picked(pick, "home")
        if picked.get("Portfolio"):
            return charts.href("/trades", picked["Portfolio"])
        if picked.get("Blind book"):
            return charts.href("/optimizer", picked["Blind book"])
        return no_update

