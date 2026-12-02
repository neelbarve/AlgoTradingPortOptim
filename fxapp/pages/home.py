"""Overview: the simulation result at a glance, five numbers and the few charts that matter, each linking to its step."""
from dash import Input, Output, dcc, html, no_update

from .. import charts
from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, graph, grid, metric, page, ret, tiles
from .portfolio import month_chart, monthly_pnl, pair_mix


def _more(text, href):
    return html.P(dcc.Link(text + " →", href=href), className="note")


def layout(run):
    r, s = run.result, run.settings
    sm = compute.summary(run)
    m, st = sm["m"], sm["stats"]
    ctx = F.context(s, "portfolio")
    names = ", ".join(compute.STRATEGIES[k].name.split(" (")[0] for k in r["keys"])
    by_month = monthly_pnl(run)
    dd = r["sim"]["hourly"]["drawdown"].resample("1D").min().dropna() * 100
    return page(
        "Overview",
        f"{r['ranges']['sim'][0]} to {r['ranges']['sim'][1]} · starting with {T.money(s['capital'])} · "
        f"leverage capped at {s['leverage_cap']:g}× · {names} on {len(r['pairs'])} pairs · checks every "
        f"{T.hours(s['rebalance_hours'])}",
        tiles([
            (metric("Total return", "total_return", ctx), ret(m["total_return"] * 100),
             f"{T.money(s['capital'])} → {T.money(sm['final'])}"),
            (metric("Annualized return", "annual_return", ctx), ret(m["annual_return"] * 100), "per year"),
            (metric("Max drawdown", "max_drawdown", ctx), T.pct(m["max_drawdown"] * 100), "deepest fall from a peak"),
            (metric("Sharpe", "sharpe", ctx), T.num(m["sharpe"], signed=True), "return per unit of risk, above cash"),
            (metric("Win rate", "win_rate", ctx), "—" if not st["trades"] else f"{st['win_rate'] * 100:.0f}%",
             f"of {st['trades']:,} trades made money"),
        ], min_width=190),
        card("Portfolio equity", charts.time_chart("home", run),
             note="Triangles are buys, circles are sales and crosses are stops; click one to open its trades.",
             extra="Dotted line: starting capital"),
        grid(
            card("Net P&L by month", graph(month_chart(by_month, height=230)),
                 _more("Returns, P&L and risk on the Portfolio page", "/portfolio"),
                 extra=f"{int((by_month > 0).sum())} of {len(by_month)} months up"),
            card("Drawdown", graph(T.lines(dd.index, [{"name": "Drawdown", "y": dd.values, "color": T.LOSS, "area": True}],
                                           height=230, ysuffix="%", dec=1, legend=False)),
                 _more("Every trade on the Trades page", "/trades"), extra="Below the last peak"),
            card("Where the equity sits, by pair", graph(pair_mix(run, height=230)),
                 _more("Replay it on the Rebalancing page", "/rebalancing"), extra="% of equity, weekly"),
            min_width=380,
        ),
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
