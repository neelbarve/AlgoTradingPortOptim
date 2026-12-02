"""Rebalancing: the same portfolio at every check interval, and a replay of how it changed over time."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html, no_update
from plotly.subplots import make_subplots

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, graph, grid, metric, page, ret, simple_table, tiles

FRAMES = 40   # replay steps over the simulation period


def _held(run, hours: int, key: str) -> dict:
    """Each part's position size as % of equity, week by week: per strategy for "all", else per pair of `key`."""
    r = run.result
    sim = r["sweep"].get(hours, r["sim"])
    eq = sim["hourly"]["equity"]
    short_of = {compute.STRATEGIES[k].short: k for k in r["keys"]}
    parts: dict = {}
    for asset, path in sim["position_paths"].items():
        short, pair = asset.rsplit(" · ", 1)
        k = short_of.get(short)
        if k is None or (key != "all" and k != key):
            continue
        name, color = ((compute.STRATEGIES[k].name, T.strategy_color(k)) if key == "all"
                       else (T.pair_name(pair), T.pair_color(pair)))
        old = parts.get(name, (0.0, color))[0]
        parts[name] = (old + path["notional"], color)
    return {n: ((v / eq * 100).resample("W").mean().fillna(0.0), c) for n, (v, c) in parts.items()}


def replay(run, hours: int, key: str) -> go.Figure:
    """The portfolio replayed week by week: equity (green above the starting capital, red below), what it held, and
    a pie of the mix at that moment. Play runs it; the slider jumps to any month."""
    r, s = run.result, run.settings
    sim = r["sweep"].get(hours, r["sim"])
    cap = float(s["capital"])
    eq = sim["hourly"]["equity"].resample("W").last().dropna()
    x = eq.index
    held = {n: (v.reindex(x).fillna(0.0), c) for n, (v, c) in _held(run, hours, key).items()}
    total = sum((v for v, _ in held.values()), pd.Series(0.0, index=x))
    ends = np.unique(np.linspace(8, len(x), FRAMES).astype(int))

    def frame(n):
        e, t = eq.iloc[:n], x[:n]
        last = float(e.iloc[-1])
        flat = dict(mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False)
        out = [go.Scatter(x=t, y=[cap] * n, **flat),
               go.Scatter(x=t, y=np.maximum(e.to_numpy(), cap), fill="tonexty", fillcolor=T._rgba(T.GAIN, 0.25), **flat),
               go.Scatter(x=t, y=[cap] * n, **flat),
               go.Scatter(x=t, y=np.minimum(e.to_numpy(), cap), fill="tonexty", fillcolor=T._rgba(T.LOSS, 0.25), **flat),
               go.Scatter(x=t, y=e, mode="lines", name="Equity", line=dict(color=T.INK2, width=2), showlegend=False,
                          hovertemplate="%{y:$,.2f}<extra>Equity</extra>"),
               go.Scatter(x=[t[-1]], y=[last], mode="markers+text", showlegend=False, hoverinfo="skip",
                          marker=dict(size=10, color=T.GAIN if last >= cap else T.LOSS, line=dict(color=T.SURFACE, width=2)),
                          text=[f"{T.money(last, 0)} ({(last / cap - 1) * 100:+.1f}%)"],
                          textposition="top right" if n < len(x) / 2 else "top left",   # kept inside the chart
                          textfont=dict(color=T.INK2, size=12))]
        for name, (v, c) in held.items():
            out.append(go.Scatter(x=t, y=v.iloc[:n], mode="lines", name=name, stackgroup="held", legendgroup=name,
                                  line=dict(color=c, width=0.8), fillcolor=T._rgba(c, 0.55),
                                  hovertemplate="%{y:.0f}% of equity<extra>" + name + "</extra>"))
        now = {name: (float(v.iloc[n - 1]), c) for name, (v, c) in held.items() if v.iloc[n - 1] > 0.5}
        busy = bool(now)
        out.append(go.Pie(labels=list(now) if busy else ["Nothing held"], values=[v for v, _ in now.values()] if busy else [1],
                          marker=dict(colors=[c for _, c in now.values()] if busy else [T.GRID],
                                      line=dict(color=T.SURFACE, width=2)),
                          hole=0.55, sort=False, textinfo="percent" if busy else "none", showlegend=False,
                          textfont=dict(size=11), title=dict(text=f"{t[-1]:%b %Y}<br>mix held", font=dict(color=T.INK2, size=12)),
                          hovertemplate="%{label}: %{value:.0f}% of equity<extra></extra>"))
        return out

    fig = make_subplots(rows=2, cols=2, shared_xaxes=True, column_widths=[0.74, 0.26], row_heights=[0.55, 0.45],
                        vertical_spacing=0.06, horizontal_spacing=0.04,
                        specs=[[{"type": "xy"}, {"type": "domain", "rowspan": 2}], [{"type": "xy"}, None]])
    first = frame(ends[0])
    for tr, row in zip(first[:-1], [1] * 6 + [2] * len(held)):
        fig.add_trace(tr, row=row, col=1)
    fig.add_trace(first[-1], row=1, col=2)
    fig.frames = [go.Frame(data=frame(n), name=f"{x[n - 1]:%b %Y}") for n in ends]
    T.style(fig, height=540, hover="x unified")
    lo, hi = float(eq.min()), float(eq.max())
    pad = (hi - lo) * 0.08 + 1
    fig.update_xaxes(range=[x[0], x[-1]])
    fig.update_yaxes(range=[min(lo, cap) - pad, max(hi, cap) + pad], tickprefix="$", tickformat=",.0f", row=1, col=1,
                     title=dict(text="Equity"))
    fig.update_yaxes(range=[0, max(float(total.max()) * 1.1, 1)], ticksuffix="%", row=2, col=1,
                     title=dict(text="Held, % of equity"))
    return T.anim_controls(fig, [f.name for f in fig.frames], "", 250, smooth=False)


def replay_card(run):
    r, s = run.result, run.settings
    hours = sorted(r["sweep"])
    mine = s["rebalance_hours"] if s["rebalance_hours"] in hours else hours[0]
    controls = html.Div(className="controls", children=[
        html.Label(["Show", dcc.Dropdown(
            id="rb-key", clearable=False, value="all",
            options=[{"label": "All strategies", "value": "all"}]
                    + [{"label": f"{compute.STRATEGIES[k].name}, by pair", "value": k} for k in r["keys"]])],
            className="control"),
        html.Label(["Check for rebalancing every", dcc.Dropdown(
            id="rb-hours", clearable=False, value=mine,
            options=[{"label": T.hours(h) + (" (your setting)" if h == s["rebalance_hours"] else ""), "value": h}
                     for h in hours])], className="control"),
    ])
    return card("The portfolio over time", controls,
                dcc.Loading(html.Div(id="rb-replay", children=graph(replay(run, mine, "all"))), type="dot",
                            color="var(--accent)"),
                extra="Press play, or drag the slider to a month",
                note="Top: equity, shaded green above the starting capital and red below. Bottom: what was held, as % of "
                     "equity (weekly average), by strategy, or by pair for one strategy. Right: the mix held at that "
                     "moment. Pick a strategy or another check interval to replay that.")


def register(app):
    @app.callback(Output("rb-replay", "children"), Input("rb-key", "value"), Input("rb-hours", "value"),
                  State("active", "data"), State("theme", "data"), prevent_initial_call=True)
    def change_replay(key, hours, active, mode):
        run = compute.ensure(active)
        if not run.done or key is None or hours is None:
            return no_update
        T.use(mode)
        return graph(replay(run, int(hours), key))


def layout(run):
    r, s = run.result, run.settings
    rows = compute.sweep_rows(run)
    labels = [f"{x['hours']}h" for x in rows]
    cur = next((i for i, x in enumerate(rows) if x["hours"] == s["rebalance_hours"]), None)
    best_r = max(rows, key=lambda x: x["ret"])
    best_s = max(rows, key=lambda x: x["sharpe"])
    cheapest = min(rows, key=lambda x: x["costs"])
    shallowest = min(rows, key=lambda x: x["mdd"])
    ctx = F.context(s, "portfolio")
    panels = []
    for title, field, prefix, suffix, dec, key in (("Total return", "ret", "", "%", 2, "total_return"),
                                                   ("Sharpe ratio", "sharpe", "", "", 2, "sharpe"),
                                                   ("Max drawdown", "mdd", "", "%", 2, "max_drawdown"),
                                                   ("Costs paid", "costs", "$", "", 2, None)):
        fig = T.bars(labels, [{"name": title, "y": [x[field] for x in rows], "color": T.BLUE, "signed": field == "ret"}], height=220,
                     yprefix=prefix, ysuffix=suffix, dec=dec, highlight=cur)
        name = f"{title} by check interval"
        panels.append(card(metric(name, key, ctx) if key else name, graph(fig)))
    # Each other interval's equity minus your setting's, day by day: your setting is the zero line (Home has its curve).
    # The intervals are one faint blue group, as in the bar charts; nine shades of one blue are too close to tell apart
    # (was P9), so hover names each line and one legend entry stands for the group.
    base = r["sim"]["hourly"]["equity"]
    others = []
    for hrs, rr in r["sweep"].items():
        if hrs == s["rebalance_hours"]:
            continue
        gap = (rr["hourly"]["equity"] - base).resample("1D").last().dropna()
        others.append({"name": f"Every {T.hours(hrs)}", "x": gap.index, "y": gap.values, "color": T.BLUE, "width": 1.2,
                       "opacity": 0.55, "legend": False, "group": "others", "signed": True})
    eq_fig = T.lines(None, others, height=360, yprefix="$", legend=True)
    eq_fig.add_hline(y=0.0, line=dict(color=T.ORANGE, width=2.5))
    eq_fig.add_scatter(x=[None], y=[None], mode="lines", name="Other intervals", legendgroup="others", hoverinfo="skip",
                       line=dict(color=T.BLUE, width=1.2), opacity=0.55)  # the group's legend entry; clicking it hides or shows all
    eq_fig.add_scatter(x=[None], y=[None], mode="lines", name=f"Your setting, every {T.hours(s['rebalance_hours'])}",
                       hoverinfo="skip", line=dict(color=T.ORANGE, width=2.5))  # the zero line's legend entry
    table = simple_table(
        ["Every", "Final equity", metric("Total return", "total_return", ctx), metric("Sharpe", "sharpe", ctx),
         metric("Max drawdown", "max_drawdown", ctx), "Rebalances", "Entries between checks", "Fills", "Trades", "Costs",
         metric("Average leverage", "leverage", ctx), "Hours over the cap"],
        [[T.hours(x["hours"]), T.money(x["final"]), ret(x["ret"]), T.num(x["sharpe"], signed=True),
          T.pct(x["mdd"]), f"{x['rebalances']:,}", f"{x['between']:,}", f"{x['fills']:,}", f"{x['trades']:,}", T.money(x["costs"]),
          T.num(x["leverage"], suffix="×"), f"{x['over']:,}"] for x in rows])
    entering = " New signals can also enter between checks when an exit has freed capital." if s["enter_between"] else ""
    return page(
        "How often to check for rebalancing",
        f"The same portfolio, run with the rebalance check every {T.hours(min(r['sweep']))} up to every "
        f"{T.hours(max(r['sweep']))}, {r['ranges']['sim'][0]} to "
        f"{r['ranges']['sim'][1]}. Strategies, parameters, costs and the objective are unchanged. Exits and stop-losses never "
        f"wait for a check, so the interval only changes when new signals are entered and when positions are resized.{entering}",
        tiles([(metric("Best total return", "total_return", ctx), T.hours(best_r["hours"]), ret(best_r["ret"])),
               (metric("Best Sharpe", "sharpe", ctx), T.hours(best_s["hours"]), T.num(best_s["sharpe"], signed=True)),
               ("Lowest costs paid", T.hours(cheapest["hours"]), T.money(cheapest["costs"])),
               (metric("Smallest max drawdown", "max_drawdown", ctx), T.hours(shallowest["hours"]), T.pct(shallowest["mdd"])),
               ("Your setting", T.hours(s["rebalance_hours"]),
                ret(rows[cur]["ret"]) if cur is not None else "not in the comparison")], min_width=200),
        grid(*panels, min_width=480),
        replay_card(run),
        card("Each interval against your setting", graph(eq_fig),
             extra="Equity minus your setting's, day by day · hover to see each",
             note=["Above the orange line, that interval was ahead of yours by then; below, behind. Your setting's own "
                   "equity curve is on ", dcc.Link("Home", href="/"), "."]),
        card("Every interval", table, note="Orange bars and line: the interval selected in Settings."),
    )
