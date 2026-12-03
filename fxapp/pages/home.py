"""Overview: the simulation result at a glance, five numbers and the few charts that matter, each linking to its step."""
import plotly.graph_objects as go
from dash import Input, Output, dcc, html, no_update

from .. import charts
from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, graph, grid, metric, page, ret, tiles
from .portfolio import month_chart, monthly_pnl, pair_mix


def _more(text, href):
    return html.P(dcc.Link(text + " →", href=href), className="note")


def contribution(run):
    """Each pair's net P&L (after costs, with carry) and its share of the total gain; interest on idle cash is the rest,
    so the bars add up to final equity minus the starting capital. Also each pair's P&L built up over time."""
    sim = run.result["sim"]
    pnl = sim["pair_pnl"]
    last = pnl.iloc[-1]
    order = sorted(last.index, key=lambda p: last[p])
    gain = float(last.sum() + sim["totals"]["interest"])
    # Plotly draws a horizontal bar chart bottom up: interest at the bottom, the biggest pair at the top.
    interest = float(sim["totals"]["interest"])
    names = ["Interest on idle cash"] + [T.pair_name(p) for p in order]
    vals = [interest] + [float(last[p]) for p in order]
    traded = (sim["positions"].abs() > 1e-9).any()

    def share(v):
        return T.colored(T.money(v, 0, signed=True), v) + (f" · {v / gain * 100:.0f}%" if gain > 0 else "")
    text = [share(interest)] + ["not traded" if not traded.get(p, True) else share(float(last[p])) for p in order]
    colors = [T.MUTED] + [T.pair_color(p) if last[p] else T.GRID for p in order]
    bar = go.Figure(go.Bar(x=vals, y=names, orientation="h",
                           marker=dict(color=colors, line=dict(color=[T.GAIN if v >= 0 else T.LOSS for v in vals], width=2)),
                           hovertemplate="%{y}: %{x:$,.2f}<extra></extra>"))
    # Each bar's amount and share of the gain sit in a column right of the plot, level with the bar, so no label runs
    # over a bar, off the chart or into the pair names (negative bars used to push their labels into the names).
    for name, label in zip(names, text):
        bar.add_annotation(xref="paper", x=1, xanchor="left", xshift=10, yref="y", y=name, text=label, showarrow=False,
                           font=dict(color=T.INK2, size=12))
    T.style(bar, height=max(250, 40 + 26 * len(vals)), legend=False, hover="closest")
    bar.update_layout(margin=dict(r=150),
                      xaxis=dict(tickprefix="$", tickformat=",.0f", zeroline=True, zerolinecolor=T.AXIS, automargin=True),
                      yaxis=dict(automargin=True, showgrid=False), bargap=0.3)
    daily = pnl.resample("1D").last().dropna(how="all")
    held = [p for p in daily.columns if traded.get(p, True)]
    path = T.lines(daily.index, [{"name": T.pair_name(p), "y": daily[p].values, "color": T.pair_color(p), "signed": True}
                                 for p in held], height=max(250, 40 + 26 * len(vals)), yprefix="$", legend=True)
    return bar, path, gain


def layout(run):
    r, s = run.result, run.settings
    sm = compute.summary(run)
    m, st = sm["m"], sm["stats"]
    ctx = F.context(s, "portfolio")
    names = ", ".join(compute.STRATEGIES[k].name.split(" (")[0] for k in r["keys"])
    by_month = monthly_pnl(run)
    dd = r["sim"]["hourly"]["drawdown"].resample("1D").min().dropna() * 100
    bar, path, gain = contribution(run)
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
        card("What each pair contributed",
             grid(graph(bar), graph(path), min_width=420),
             _more("P&L, positions and exposure by pair on the Portfolio page", "/portfolio"),
             extra=f"Total gain {T.money(gain, 0, signed=True)}",
             note="Left: each pair's net P&L over the whole period, after slippage and transaction costs and with carry, "
                  "and its share of the total gain; interest earned on idle cash makes up the rest, so the bars add up "
                  "to the gain. Right: how each traded pair's P&L built up over time."),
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
