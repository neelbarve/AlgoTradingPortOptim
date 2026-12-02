"""Strategy trades: each strategy on its own, outside the portfolio."""
from dash import Input, Output, State, dcc, html, no_update

from .. import charts
from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, data_table, formula, graph, grid, metric, page, pnl, ret, simple_table, tiles
from fxsim.measures import compute_measures, drawdown_series, longest_underwater, trade_stats

PERIODS = [("tune", "Tuning"), ("est", "Estimation"), ("sim", "Simulation")]


def trade_view(tr):
    """A strategy's trades as its trade list shows them; "id" is the trade's row, which the chart's markers carry."""
    view = tr.drop(columns=[c for c in ("entry_i", "exit_i", "pair") if c in tr.columns]).copy()
    view["id"] = list(range(len(view)))
    view["direction"] = view["direction"].map({1: "long", -1: "short"})
    for c in ("entry_time", "exit_time"):
        view[c] = view[c].dt.strftime("%Y-%m-%d %H:%M")
    for c in ("ret_gross", "ret_net"):
        view[c] = (view[c] * 100).round(3)
    view["hours_held"] = view["hours_held"].round(0)
    for c in ("price_pnl", "carry", "slippage", "commission", "net_pnl"):
        view[c] = view[c].round(2)
    if "avg_cost" in view.columns:
        view["avg_cost"] = view["avg_cost"].round(5)
    return view


def trade_columns(view):
    return [("entry_time", "Entry", "text"), ("exit_time", "Exit", "text"), ("direction", "Side", "side"),
            ("hours_held", "Hours", "num"), ("entry_price", "Entry price", "num"), ("exit_price", "Exit price", "num"),
            *([("avg_cost", "Average cost", "num")] if "avg_cost" in view.columns else []),
            ("exit_reason", "Exit reason", "text"), ("price_pnl", "Price P&L", "pnl"), ("carry", "Carry", "pnl"),
            ("slippage", "Slippage", "money"), ("commission", "Transaction cost", "money"),
            ("net_pnl", "Net P&L", "pnl"), ("ret_gross", "Return before costs (%)", "signed"),
            ("ret_net", "Net return (%)", "signed")]


def picked_note(picked, shown: int):
    if not picked:
        return None
    noun = "trade" if shown == 1 else "trades"
    return html.Div([html.Span(f"Showing the {shown:,} {noun} picked on the chart."),
                     html.Button("Show every trade", id="st-show-all", className="button small")], className="picked-note")


def layout(run):
    r = run.result
    keys = list(r["keys"])
    first = "carry" if "carry" in keys else keys[0]
    pairs = r["pairs_of"][first]
    pair = "USDJPY" if "USDJPY" in pairs else pairs[0]
    controls = html.Div(className="controls", children=[
        html.Label(["Strategy", dcc.Dropdown(id="st-key", options=[{"label": compute.STRATEGIES[k].name, "value": k} for k in keys],
                                             value=first, clearable=False)], className="control"),
        html.Label(["Period", dcc.Dropdown(id="st-period", options=[{"label": n, "value": k} for k, n in PERIODS],
                                           value="sim", clearable=False)], className="control"),
        html.Label(["Pair, for the trade-by-trade view", dcc.Dropdown(
            id="st-pair", options=_pair_options(pairs), value=pair, clearable=False)],
            className="control"),
    ])
    return page(
        "Strategy trades",
        f"Each strategy on its own, outside the portfolio: every trade at a fixed {T.money(r['ex'].notional)} notional, with "
        f"its own trailing stop and take-profit (Settings), "
        f"{r['ex'].commission_pct:g}% transaction cost per fill and slippage that follows the hour.",
        controls,
        dcc.Loading(html.Div(id="st-body", children=body(run, first, "sim", pair)), type="dot", color="var(--accent)"),
    )


def _pair_options(pairs):
    return [{"label": T.pair_name(p), "value": p} for p in pairs]


def _stops(ex) -> str:
    stop = f"Trailing stop {ex.trail_pct:g}%" if ex.trail_pct > 0 else "No trailing stop"
    return stop + (f", take-profit {ex.target_pct:g}%." if ex.target_pct > 0 else ", no take-profit.")


def body(run, key, period, pair):
    r = run.result
    s = compute.STRATEGIES[key]
    runs = compute.strategy_runs(run, key, period)
    cash = r["cash"][period]
    notional = r["ex"].notional
    ctx = F.context(run.settings, "strategy", period)
    series, rows = [], []
    for p, res in runs.items():
        tr, hr = res.trades, res.hourly
        eq = hr["equity"].resample("1D").last().dropna()
        series.append({"name": T.pair_name(p), "x": eq.index, "y": eq.values, "color": T.pair_color(p)})
        m = compute_measures(hr["ret"].to_numpy(), cash_rate=cash)
        st = trade_stats(tr["net_pnl"].to_numpy(), tr["hours_held"].to_numpy())
        rows.append([html.Span([html.Span(className="swatch", style={"background": T.css_color(T.pair_color(p))}), T.pair_name(p)]),
                     f"{st['trades']:,}", "—" if not st["trades"] else f"{st['win_rate'] * 100:.0f}%", T.num(st["profit_factor"]),
                     pnl(tr["net_pnl"].sum()), ret(m["total_return"] * 100),
                     T.pct(m["max_drawdown"] * 100), T.num(m["sharpe"], signed=True),
                     T.money(tr["slippage"].sum() + tr["commission"].sum()), f"{int((tr['exit_reason'] == 'trailing stop').sum())}"])
    over = card(f"Equity curve by pair, {s.name}",
                graph(T.lines(None, series, height=300, yprefix="$", refs=[(notional, f"Start {T.money(notional)}")])),
                simple_table(["Pair", "Trades", metric("Win rate", "win_rate", ctx), metric("Profit factor", "profit_factor", ctx),
                              "Net P&L", metric("Return", "total_return", ctx), metric("Max drawdown", "max_drawdown", ctx),
                              metric("Sharpe", "sharpe", ctx), "Costs", "Stopped out"], rows),
                extra=f"{s.description} Frozen parameters: {r['frozen'][key][0]}. {_stops(r['ex_of'][key])}")
    return html.Div([over, one_pair(run, key, period, pair, runs[pair])], className="stack")


def one_pair(run, key, period, pair, res):
    r = run.result
    s = compute.STRATEGIES[key]
    tr, hr = res.trades, res.hourly
    ctx = F.context(run.settings, "strategy", period)
    title = f"One pair, trade by trade: {s.name} on {T.pair_name(pair)}"
    if tr.empty:
        return card(title, html.P("No trades in this period" + (f": {s.no_trade_hint}." if s.no_trade_hint else "."), className="note"))
    m = compute_measures(hr["ret"].to_numpy(), cash_rate=r["cash"][period])
    st = trade_stats(tr["net_pnl"].to_numpy(), tr["hours_held"].to_numpy())
    dd = drawdown_series(hr["equity"].to_numpy(), r["ex"].notional)
    w = int(dd.argmin())
    eq = hr["equity"].resample("1D").last().dropna()
    ddd = (hr.assign(dd=dd)["dd"].resample("1D").min().dropna()) * 100
    color = T.pair_color(pair)
    view = trade_view(tr)
    return card(title,
                html.P(["Triangles are entries (up for a long, down for a short), circles are exits and crosses are stops, at "
                        "the price they filled. Hover a day for the price, the trailing stop, the break-even ",
                        formula("avg_cost", ctx), " and every trade in it, with each exit's P&L, and click a marker to list "
                        "its trades in the trade list below. Daily points; zoom in to "
                        f"{charts.HOURLY_DAYS} days or less for every hour, and double-click to see it all again."],
                       className="note"),
                charts.time_chart(f"strategy|{key}|{period}|{pair}", run),
                tiles([(metric("Total return", "total_return", ctx), ret(m["total_return"] * 100)),
                       (metric("Annualized return", "annual_return", ctx), ret(m["annual_return"] * 100)),
                       (metric("Std deviation", "std", ctx), T.pct(m["std"] * 100)),
                       (metric("Max drawdown", "max_drawdown", ctx), T.pct(m["max_drawdown"] * 100)),
                       (metric("Sharpe", "sharpe", ctx), T.num(m["sharpe"], signed=True)),
                       (metric("Sortino", "sortino", ctx), T.num(m["sortino"], signed=True)),
                       (metric("Calmar", "calmar", ctx), T.num(m["calmar"], signed=True))], min_width=140),
                tiles([("Trades", f"{st['trades']:,}"), (metric("Win rate", "win_rate", ctx), f"{st['win_rate'] * 100:.0f}%"),
                       (metric("Profit factor", "profit_factor", ctx), T.num(st["profit_factor"])),
                       (metric("Average win", "avg_win", ctx), pnl(st["avg_win"])),
                       (metric("Average loss", "avg_loss", ctx), pnl(st["avg_loss"])),
                       (metric("Net P&L per trade", "expectancy", ctx), pnl(st["expectancy"])),
                       (metric("Average hours held", "avg_hours", ctx), T.num(st["avg_hours"], 0))], min_width=140),
                grid(html.Div([html.H3(f"Equity curve, {s.name} on {T.pair_name(pair)}"),
                               graph(T.lines(eq.index, [{"name": "Equity", "y": eq.values, "color": color}], height=240, yprefix="$",
                                             refs=[(r["ex"].notional, None)]))]),
                     html.Div([html.H3(metric("Drawdown", "drawdown", ctx)),
                               graph(T.lines(ddd.index, [{"name": "Drawdown", "y": ddd.values, "color": T.LOSS, "area": True}],
                                             height=240, ysuffix="%", dec=1)),
                               html.P(f"Deepest drawdown {abs(dd[w]) * 100:.2f}% on {hr.index[w]:%Y-%m-%d}. Longest stretch below a "
                                      f"previous peak: {longest_underwater(dd) / 24:,.0f} trading days. Now {abs(dd[-1]) * 100:.2f}% below peak.",
                                      className="note")]), min_width=480),
                tiles([("Price P&L", pnl(tr["price_pnl"].sum())), ("Carry", pnl(tr["carry"].sum())),
                       ("Slippage paid", T.money(tr["slippage"].sum())), ("Transaction costs paid", T.money(tr["commission"].sum()))],
                      min_width=160),
                html.H3("Trade list", id="st-trade-list"),
                html.Div(id="st-picked-note"),
                dcc.Store(id="st-picked", data=[]), dcc.Store(id="st-scrolled"),
                data_table(view, trade_columns(view), page_size=10, id="st-trades"))


# Brings the trade list into view when a chart click has picked trades.
SCROLL_TO_TRADES = """
function (picked) {
    if (picked && picked.length) {
        var el = document.getElementById("st-trade-list");
        if (el) { setTimeout(function () { el.scrollIntoView({behavior: "smooth", block: "start"}); }, 60); }
    }
    return picked ? picked.length : 0;
}
"""


def register(app):
    @app.callback(Output("st-picked", "data"), Input("chart-pick", "data"), prevent_initial_call=True)
    def chart_pick(pick):
        """A click on a trade marker lists its trades in the trade list below the chart."""
        rows = charts.picked(pick, "strategy|").get("Trades", [])
        return rows or no_update

    @app.callback(Output("st-picked", "data", allow_duplicate=True), Input("st-show-all", "n_clicks"),
                  prevent_initial_call=True)
    def show_every_trade(n):
        return [] if n else no_update

    @app.callback(Output("st-trades", "data"), Output("st-trades", "page_current"), Output("st-picked-note", "children"),
                  Input("st-picked", "data"), State("st-key", "value"), State("st-period", "value"), State("st-pair", "value"),
                  State("active", "data"), prevent_initial_call=True)
    def picked_rows(picked, key, period, pair, active):
        run = compute.ensure(active)
        if not run.done:
            return no_update, no_update, no_update
        view = trade_view(compute.strategy_runs(run, key, period)[pair].trades)
        rows = [int(x) for x in (picked or []) if str(x).isdigit()]
        shown = view[view["id"].isin(rows)] if rows else view
        return shown.to_dict("records"), 0, picked_note(rows, len(shown))

    app.clientside_callback(SCROLL_TO_TRADES, Output("st-scrolled", "data"), Input("st-picked", "data"),
                            prevent_initial_call=True)

    @app.callback(Output("st-pair", "options"), Output("st-pair", "value"), Input("st-key", "value"),
                  State("st-pair", "value"), State("active", "data"), prevent_initial_call=True)
    def pairs_for(key, pair, active):
        """The pair list holds the pairs the chosen strategy trades."""
        run = compute.ensure(active)
        if not run.done or key not in run.result["pairs_of"]:
            return no_update, no_update
        pairs = run.result["pairs_of"][key]
        return _pair_options(pairs), (pair if pair in pairs else pairs[0])

    @app.callback(Output("st-body", "children"), Input("st-key", "value"), Input("st-period", "value"),
                  Input("st-pair", "value"), State("active", "data"), State("theme", "data"), prevent_initial_call=True)
    def update(key, period, pair, active, mode):
        T.use(mode)
        run = compute.ensure(active)
        if not run.done:
            return html.P("The run is still in progress.", className="note")
        return body(run, key, period, pair)
