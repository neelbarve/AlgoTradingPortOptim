"""Strategy trades: each strategy on its own, outside the portfolio."""
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html, no_update

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, data_table, graph, grid, metric, page, simple_table, tiles
from fxsim.measures import compute_measures, drawdown_series, longest_underwater, trade_stats

PERIODS = [("tune", "Tuning"), ("est", "Estimation"), ("sim", "Simulation")]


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
        f"{'a ' + format(r['ex'].trail_pct, 'g') + '% trailing stop' if r['ex'].trail_pct > 0 else 'no trailing stop'}, "
        f"{r['ex'].commission_pct:g}% transaction cost per fill and slippage that follows the hour.",
        controls,
        dcc.Loading(html.Div(id="st-body", children=body(run, first, "sim", pair)), type="dot", color="var(--accent)"),
    )


def _pair_options(pairs):
    return [{"label": T.pair_name(p), "value": p} for p in pairs]


def body(run, key, period, pair):
    r = run.result
    s = compute.STRATEGIES[key]
    runs = compute.strategy_runs(run, key, period)
    cash = r["ps"].cash_rate
    notional = r["ex"].notional
    ctx = F.context(run.settings, "strategy")
    series, rows = [], []
    for p, res in runs.items():
        tr, hr = res.trades, res.hourly
        eq = hr["equity"].resample("1D").last().dropna()
        series.append({"name": T.pair_name(p), "x": eq.index, "y": eq.values, "color": T.pair_color(p)})
        m = compute_measures(hr["ret"].to_numpy(), cash_rate=cash)
        st = trade_stats(tr["net_pnl"].to_numpy(), tr["hours_held"].to_numpy())
        rows.append([html.Span([html.Span(className="swatch", style={"background": T.css_color(T.pair_color(p))}), T.pair_name(p)]),
                     f"{st['trades']:,}", "—" if not st["trades"] else f"{st['win_rate'] * 100:.0f}%", T.num(st["profit_factor"]),
                     T.money(tr["net_pnl"].sum(), signed=True), T.pct(m["total_return"] * 100, signed=True),
                     T.pct(m["max_drawdown"] * 100), T.num(m["sharpe"], signed=True),
                     T.money(tr["slippage"].sum() + tr["commission"].sum()), f"{int((tr['exit_reason'] == 'trailing stop').sum())}"])
    over = card(f"Equity curve by pair, {s.name}",
                graph(T.lines(None, series, height=300, yprefix="$", refs=[(notional, f"Start {T.money(notional)}")])),
                simple_table(["Pair", "Trades", metric("Win rate", "win_rate", ctx), metric("Profit factor", "profit_factor", ctx),
                              "Net P&L", metric("Return", "total_return", ctx), metric("Max drawdown", "max_drawdown", ctx),
                              metric("Sharpe", "sharpe", ctx), "Costs", "Stopped out"], rows),
                extra=f"{s.description} Frozen parameters: {r['frozen'][key][0]}.")
    return html.Div([over, one_pair(run, key, period, pair, runs[pair])], className="stack")


def one_pair(run, key, period, pair, res):
    r = run.result
    s = compute.STRATEGIES[key]
    tr, hr = res.trades, res.hourly
    ctx = F.context(run.settings, "strategy")
    title = f"One pair, trade by trade: {s.name} on {T.pair_name(pair)}"
    if tr.empty:
        return card(title, html.P("No trades in this period" + (f": {s.no_trade_hint}." if s.no_trade_hint else "."), className="note"))
    md = compute.market()
    mk = md["market"]
    i0, i1 = mk.window(*r["ranges"][period])
    close = md["frames"][pair]["close"].iloc[i0:i1]
    fig = go.Figure()
    fig.add_scatter(x=close.index, y=close.values, name="Close", mode="lines", line=dict(color=T.MUTED, width=1.2),
                    hovertemplate="%{y:.5f}<extra>Close</extra>")
    if "stop" in hr.columns:
        fig.add_scatter(x=hr.index, y=hr["stop"], name="Trailing stop", mode="lines", line=dict(color=T.SERIES[4], width=1.2, dash="dot"),
                        hovertemplate="%{y:.5f}<extra>Trailing stop</extra>")
    longs, shorts = tr[tr["direction"] > 0], tr[tr["direction"] < 0]
    stops = tr[tr["exit_reason"] == "trailing stop"]
    others = tr[tr["exit_reason"] != "trailing stop"]
    for d, name, sym, col in ((longs, "Long entry", "triangle-up", T.BLUE), (shorts, "Short entry", "triangle-down", T.ORANGE)):
        fig.add_scatter(x=d["entry_time"], y=d["entry_price"], name=name, mode="markers",
                        marker=dict(symbol=sym, size=11, color=col, line=dict(color=T.SURFACE, width=1.5)),
                        hovertemplate="%{y:.5f}<extra>" + name + "</extra>")
    fig.add_scatter(x=others["exit_time"], y=others["exit_price"], name="Exit (signal)", mode="markers",
                    marker=dict(symbol="circle-open", size=9, color=T.INK, line=dict(width=2)),
                    hovertemplate="%{y:.5f}<extra>Exit (signal)</extra>")
    fig.add_scatter(x=stops["exit_time"], y=stops["exit_price"], name="Exit (trailing stop)", mode="markers",
                    marker=dict(symbol="x", size=9, color=T.INK), hovertemplate="%{y:.5f}<extra>Exit (trailing stop)</extra>")
    T.style(fig, height=380, hover="closest")
    m = compute_measures(hr["ret"].to_numpy(), cash_rate=r["ps"].cash_rate)
    st = trade_stats(tr["net_pnl"].to_numpy(), tr["hours_held"].to_numpy())
    dd = drawdown_series(hr["equity"].to_numpy(), r["ex"].notional)
    w = int(dd.argmin())
    eq = hr["equity"].resample("1D").last().dropna()
    ddd = (hr.assign(dd=dd)["dd"].resample("1D").min().dropna()) * 100
    color = T.pair_color(pair)
    view = tr.drop(columns=[c for c in ("entry_i", "exit_i", "pair") if c in tr.columns]).copy()
    view["direction"] = view["direction"].map({1: "long", -1: "short"})
    for c in ("entry_time", "exit_time"):
        view[c] = view[c].dt.strftime("%Y-%m-%d %H:%M")
    for c in ("ret_gross", "ret_net"):
        view[c] = (view[c] * 100).round(3)
    view["hours_held"] = view["hours_held"].round(0)
    for c in ("price_pnl", "carry", "slippage", "commission", "net_pnl"):
        view[c] = view[c].round(2)
    return card(title,
                html.P("Drag across the chart to zoom; double-click to reset.", className="note"),
                graph(fig),
                tiles([(metric("Total return", "total_return", ctx), T.pct(m["total_return"] * 100, signed=True)),
                       (metric("Annualized return", "annual_return", ctx), T.pct(m["annual_return"] * 100, signed=True)),
                       (metric("Std deviation", "std", ctx), T.pct(m["std"] * 100)),
                       (metric("Max drawdown", "max_drawdown", ctx), T.pct(m["max_drawdown"] * 100)),
                       (metric("Sharpe", "sharpe", ctx), T.num(m["sharpe"], signed=True)),
                       (metric("Sortino", "sortino", ctx), T.num(m["sortino"], signed=True)),
                       (metric("Calmar", "calmar", ctx), T.num(m["calmar"], signed=True))], min_width=140),
                tiles([("Trades", f"{st['trades']:,}"), (metric("Win rate", "win_rate", ctx), f"{st['win_rate'] * 100:.0f}%"),
                       (metric("Profit factor", "profit_factor", ctx), T.num(st["profit_factor"])),
                       (metric("Average win", "avg_win", ctx), T.money(st["avg_win"])),
                       (metric("Average loss", "avg_loss", ctx), T.money(st["avg_loss"])),
                       (metric("Net P&L per trade", "expectancy", ctx), T.money(st["expectancy"], signed=True)),
                       (metric("Average hours held", "avg_hours", ctx), T.num(st["avg_hours"], 0))], min_width=140),
                grid(html.Div([html.H3(f"Equity curve, {s.name} on {T.pair_name(pair)}"),
                               graph(T.lines(eq.index, [{"name": "Equity", "y": eq.values, "color": color}], height=240, yprefix="$",
                                             refs=[(r["ex"].notional, None)]))]),
                     html.Div([html.H3(metric("Drawdown", "drawdown", ctx)),
                               graph(T.lines(ddd.index, [{"name": "Drawdown", "y": ddd.values, "color": color, "area": True}],
                                             height=240, ysuffix="%", dec=1)),
                               html.P(f"Deepest drawdown {abs(dd[w]) * 100:.2f}% on {hr.index[w]:%Y-%m-%d}. Longest stretch below a "
                                      f"previous peak: {longest_underwater(dd) / 24:,.0f} trading days. Now {abs(dd[-1]) * 100:.2f}% below peak.",
                                      className="note")]), min_width=480),
                tiles([("Price P&L", T.money(tr["price_pnl"].sum(), signed=True)), ("Carry", T.money(tr["carry"].sum(), signed=True)),
                       ("Slippage paid", T.money(tr["slippage"].sum())), ("Transaction costs paid", T.money(tr["commission"].sum()))],
                      min_width=160),
                html.H3("Trade list"),
                data_table(view, [("entry_time", "Entry", "text"), ("exit_time", "Exit", "text"), ("direction", "Side", "text"),
                                  ("hours_held", "Hours", "num"), ("entry_price", "Entry price", "num"), ("exit_price", "Exit price", "num"),
                                  ("exit_reason", "Exit reason", "text"), ("price_pnl", "Price P&L", "money"), ("carry", "Carry", "money"),
                                  ("slippage", "Slippage", "money"), ("commission", "Transaction cost", "money"),
                                  ("net_pnl", "Net P&L", "money"), ("ret_gross", "Return before costs (%)", "num"),
                                  ("ret_net", "Net return (%)", "num")], page_size=10))


def register(app):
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
