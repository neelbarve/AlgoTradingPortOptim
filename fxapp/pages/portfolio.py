"""Portfolio: the account, its P&L split, positions and currency exposure."""
import numpy as np
import plotly.graph_objects as go
from dash import dcc, html
from plotly.subplots import make_subplots

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, formula, graph, grid, metric, page, pnl, ret, simple_table, tiles
from fxsim.optimizer import OBJECTIVES


def _conversion(pairs) -> str:
    """How profit earned in another currency reaches USD, for the pairs this run trades."""
    usd_base = [p for p in pairs if p.startswith("USD")]
    other = [p for p in pairs if not p.endswith("USD") and not p.startswith("USD")]
    if not usd_base and not other:
        return "Every pair traded is quoted in USD, so its profit needs no conversion."
    quoted = usd_base + other
    shown = [T.pair_name(p) for p in quoted]
    names = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]
    ccys = " or ".join(dict.fromkeys(p[3:] for p in quoted))
    text = (f"{names} earns its profit in {ccys}, converted at the current rate" if len(quoted) == 1 else
            f"{names} earn their profit in {ccys}, converted at the current rate")
    if usd_base:
        p = T.pair_name(usd_base[-1])
        text += f": a $100,000.00 long {p} that gains 1% books $990.10, not $1,000.00"
    return text + "."


def monthly_pnl(run):
    """Net P&L by month: each month's change in equity, the first from the starting capital."""
    month_end = run.result["sim"]["hourly"]["equity"].resample("ME").last().dropna()
    return month_end - month_end.shift(1).fillna(run.settings["capital"])


def month_chart(by_month, height: int = 260) -> go.Figure:
    return T.bars([f"{t:%b %Y}" for t in by_month.index],
                  [{"name": "Net P&L", "y": list(by_month.round(2)), "color": T.BLUE, "signed": True}],
                  height=height, yprefix="$", dec=2)


def pair_mix(run, height: int = 260) -> go.Figure:
    """Each pair's position as % of equity (weekly average), stacked: the still version of allocation()."""
    size = (run.result["sim"]["positions"].abs() * 100).resample("W").mean().fillna(0.0)
    fig = go.Figure([go.Scatter(x=size.index, y=size[p], mode="lines", name=T.pair_name(p), stackgroup="pairs",
                                line=dict(color=T.pair_color(p), width=0.8), fillcolor=T._rgba(T.pair_color(p), 0.6),
                                hovertemplate="%{y:.0f}% of equity<extra>" + T.pair_name(p) + "</extra>")
                     for p in size.columns if size[p].max() > 0.05])
    T.style(fig, height=height)
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    return fig


def returns_vs_costs(sim: dict, height: int = 300) -> go.Figure:
    """Each pair: what it made before costs (green) against the slippage and transaction costs it paid (red, drawn
    below zero), with the net that is left as a diamond."""
    net = sim["pair_pnl"].iloc[-1]
    f = sim["fills"]
    paid = (f.groupby("pair")[["slippage", "commission"]].sum().sum(axis=1) if len(f) else net * 0).reindex(net.index).fillna(0.0)
    pairs = sorted(net.index, key=T.pair_sort_key)
    names = [T.pair_name(p) for p in pairs]
    gross = [float(net[p] + paid[p]) for p in pairs]
    cost = [-float(paid[p]) for p in pairs]
    fig = go.Figure([
        go.Bar(x=names, y=gross, name="Returns before costs", text=[T.money(v, 0, signed=True) if v else "" for v in gross],
               marker=dict(color=[T.GAIN if v >= 0 else T._rgba(T.LOSS, 0.4) for v in gross]),   # a loss before costs: pale red
               textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y:$,.2f} before costs<extra></extra>"),
        go.Bar(x=names, y=cost, name="Transaction costs (slippage + commission)",
               marker=dict(color=T.LOSS, pattern=dict(shape="/", fgcolor=T.SURFACE, size=6)),
               text=[T.money(v, 0, signed=True) if v else "" for v in cost], textposition="outside", cliponaxis=False,
               hovertemplate="%{x}: %{y:$,.2f} in costs<extra></extra>"),
        go.Scatter(x=names, y=[float(net[p]) for p in pairs], mode="markers", name="Net",
                   marker=dict(symbol="diamond", size=13, color=T.INK2, line=dict(color=T.SURFACE, width=1.5)),
                   hovertemplate="%{x}: %{y:$,.2f} net<extra></extra>"),
    ])
    T.style(fig, height=height, yprefix="$", hover="closest")
    fig.update_layout(barmode="relative", bargap=0.45)
    fig.update_yaxes(zeroline=True, zerolinecolor=T.AXIS, tickprefix="$", tickformat=",.0f")
    return fig


def allocation(run, frames: int = 40) -> go.Figure:
    """Where the equity sat, replayed week by week: each pair's position as % of equity stacked over time (with what
    was not invested), the split at that moment as a ring, and each pair's long or short position as a bar."""
    pos = run.result["sim"]["positions"] * 100                      # signed, % of equity
    size = pos.abs().resample("W").mean().fillna(0.0)
    side = pos.resample("W").mean().fillna(0.0)                     # the week's average: + long, − short
    pairs = [p for p in size.columns if size[p].max() > 0.05]
    x = size.index
    free = (100 - size[pairs].sum(axis=1)).clip(lower=0)
    top = max(float(size[pairs].sum(axis=1).max()), 100) * 1.08
    reach = max(float(side[pairs].abs().max().max()), 1) * 1.15
    ends = np.unique(np.linspace(4, len(x), frames).astype(int))

    def frame(n):
        t = x[:n]
        out = [go.Scatter(x=t, y=size[p].iloc[:n], mode="lines", name=T.pair_name(p), stackgroup="pairs",
                          legendgroup=p, line=dict(color=T.pair_color(p), width=0.8), fillcolor=T._rgba(T.pair_color(p), 0.6),
                          hovertemplate="%{y:.0f}% of equity<extra>" + T.pair_name(p) + "</extra>") for p in pairs]
        out.append(go.Scatter(x=t, y=free.iloc[:n], mode="lines", name="Not invested", stackgroup="pairs",
                              line=dict(color=T.MUTED, width=0.5), fillcolor=T._rgba(T.MUTED, 0.18),
                              hovertemplate="%{y:.0f}% of equity<extra>Not invested</extra>"))
        now = {p: float(size[p].iloc[n - 1]) for p in pairs if size[p].iloc[n - 1] > 0.5}
        gross = sum(now.values())
        labels = [T.pair_name(p) for p in now] + (["Not invested"] if free.iloc[n - 1] > 0.5 else [])
        values = list(now.values()) + ([float(free.iloc[n - 1])] if free.iloc[n - 1] > 0.5 else [])
        colors = [T.pair_color(p) for p in now] + ([T.GRID] if free.iloc[n - 1] > 0.5 else [])
        out.append(go.Pie(labels=labels, values=values, hole=0.58, sort=False, textinfo="percent", showlegend=False,
                          marker=dict(colors=colors, line=dict(color=T.SURFACE, width=2)), textfont=dict(size=11),
                          title=dict(text=f"{t[-1]:%d %b %Y}<br>{gross:.0f}% of equity<br>in positions",
                                     font=dict(color=T.INK2, size=12)),
                          hovertemplate="%{label}: %{value:.0f}% of equity<extra></extra>"))
        v = [float(side[p].iloc[n - 1]) for p in pairs]
        out.append(go.Bar(x=v, y=[T.pair_name(p) for p in pairs], orientation="h", showlegend=False,
                          marker=dict(color=[T.pair_color(p) for p in pairs], line=dict(color=T.SURFACE, width=1)),
                          text=[f"{'long' if a > 0.5 else 'short' if a < -0.5 else 'flat'} {abs(a):.0f}%" for a in v],
                          textposition="outside", textfont=dict(color=T.INK2, size=11), cliponaxis=False,
                          hovertemplate="%{y}: %{x:+.0f}% of equity<extra></extra>"))
        return out

    fig = make_subplots(rows=2, cols=2, column_widths=[0.7, 0.3], row_heights=[0.62, 0.38], vertical_spacing=0.12,
                        horizontal_spacing=0.05, specs=[[{"type": "xy"}, {"type": "domain", "rowspan": 2}], [{"type": "xy"}, None]])
    first = frame(ends[0])
    for tr in first[:len(pairs) + 1]:
        fig.add_trace(tr, row=1, col=1)
    fig.add_trace(first[-2], row=1, col=2)
    fig.add_trace(first[-1], row=2, col=1)
    fig.frames = [go.Frame(data=frame(n), name=f"{x[n - 1]:%b %Y}") for n in ends]
    T.style(fig, height=560, hover="x unified")
    fig.update_xaxes(range=[x[0], x[-1]], row=1, col=1)
    fig.update_yaxes(range=[0, top], ticksuffix="%", title=dict(text="% of equity"), row=1, col=1)
    # add_hline fails on a figure that also holds a pie, so the 100% line is a plain shape on the first axes
    fig.add_shape(type="line", xref="x domain", yref="y", x0=0, x1=1, y0=100, y1=100,
                  line=dict(color=T.MUTED, width=1, dash="dot"))
    fig.add_annotation(xref="x domain", yref="y", x=0, y=100, text="all of equity", showarrow=False, xanchor="left",
                       yanchor="bottom", font=dict(size=11, color=T.INK2))
    fig.update_xaxes(range=[-reach, reach], ticksuffix="%", zeroline=True, zerolinecolor=T.AXIS, showgrid=True,
                     gridcolor=T.GRID, title=dict(text="← short · long →"), row=2, col=1)
    fig.update_yaxes(autorange="reversed", row=2, col=1)
    return T.anim_controls(fig, [f.name for f in fig.frames], "", 300, smooth=False)


def layout(run):
    r, s = run.result, run.settings
    sim = r["sim"]
    sm = compute.summary(run)
    m, tot, h = sm["m"], sim["totals"], sim["hourly"]
    daily = lambda df: df.resample("1D").last().dropna(how="all")  # noqa: E731
    eq = daily(h["equity"])
    by_month = monthly_pnl(run)
    month_fig = month_chart(by_month)
    up = int((by_month > 0).sum())
    dd = h["drawdown"].resample("1D").min().dropna() * 100
    by_pair, pos = daily(sim["pair_pnl"]), daily(sim["positions"])
    expo = compute.exposure(run)
    expo_d = daily(expo)
    lev = h["leverage"]
    over = sim["hours_over_cap"]

    pnl_fig = T.lines(by_pair.index, [{"name": T.pair_name(p), "y": by_pair[p].values, "color": T.pair_color(p), "signed": True}
                                      for p in by_pair.columns], height=280, yprefix="$")
    pos_fig = T.lines(pos.index, [{"name": T.pair_name(p), "y": pos[p].values, "color": T.pair_color(p), "step": True}
                                  for p in pos.columns], height=280, ysuffix="×", dec=2)
    expo_fig = T.lines(expo_d.index, [{"name": c, "y": expo_d[c].values, "color": T.ccy_color(c), "step": True}
                                      for c in expo_d.columns], height=300, ysuffix="×", dec=2,
                       refs=[(s["expo_cap"], f"Cap +{s['expo_cap']:g}× (non-USD)"), (-s["expo_cap"], f"Cap −{s['expo_cap']:g}× (non-USD)")])

    avg = expo.mean()
    held_any = (expo.abs() > 1e-9).any()
    parts = [f"{'long' if avg[c] > 0 else 'short'} {c} {abs(avg[c]):.2f}×" for c in avg.abs().sort_values(ascending=False).index
             if abs(avg[c]) >= 0.005]
    never = [c for c in expo.columns if not held_any[c]]
    summary = ("On average the book is " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else (parts[0] if parts else "flat"))
               + " equity." + (f" It never holds {', '.join(never[:-1]) + ' or ' + never[-1] if len(never) > 1 else never[0]}." if never else ""))
    rows = []
    for c in expo.columns:
        e = expo[c]
        above = "—" if c == "USD" else f"{int((e.abs() > s['expo_cap'] * 1.0001).sum()):,}"
        rows.append([html.Span([html.Span(className="swatch", style={"background": T.css_color(T.ccy_color(c))}), c]),
                     T.num(e.mean(), signed=True, suffix="×"), T.num(e.max(), signed=True, suffix="×"),
                     T.num(e.min(), signed=True, suffix="×"), f"{(e.abs() > 1e-9).mean() * 100:.0f}%", above])
    entering = " Between checks, a new signal can take the capital an exit freed." if s["enter_between"] else ""
    ctx = F.context(s, "portfolio")
    return page(
        "Portfolio",
        [f"Objective: {OBJECTIVES[s['objective']][0].lower() + OBJECTIVES[s['objective']][1:]} ", formula("objective", ctx),
         f". The account checks for rebalancing every {T.hours(s['rebalance_hours'])} and re-optimizes over the open signals "
         f"when they have changed or leverage drifted above the cap. Exits and stop-losses close at once.{entering} It holds "
         "one net position per pair."],
        html.P(["Trade list and orders sent to market: ", dcc.Link("Trades", href="/trades"), " · Rebalance log and frontier: ",
                dcc.Link("Optimizer", href="/optimizer")], className="note"),
        tiles([(metric("Total return", "total_return", ctx), ret(m["total_return"] * 100)),
               (metric("Annualized return", "annual_return", ctx), ret(m["annual_return"] * 100)),
               (metric("Std deviation", "std", ctx), T.pct(m["std"] * 100)),
               (metric("Max drawdown", "max_drawdown", ctx), T.pct(m["max_drawdown"] * 100)),
               (metric("Sharpe", "sharpe", ctx), T.num(m["sharpe"], signed=True)),
               (metric("Sortino", "sortino", ctx), T.num(m["sortino"], signed=True)),
               (metric("Calmar", "calmar", ctx), T.num(m["calmar"], signed=True))], min_width=150),
        tiles([("Final equity", T.money(sm["final"])), ("Price P&L", pnl(tot["price_pnl"])),
               ("Carry", pnl(tot["carry"])), ("Interest on idle equity", pnl(tot["interest"])),
               ("Slippage paid", T.money(tot["slippage"])), ("Transaction costs paid", T.money(tot["commission"]))],
              min_width=170),
        card("Equity curve", graph(T.lines(eq.index, [{"name": "Equity", "y": eq.values, "color": T.BLUE}], height=280,
                                           yprefix="$", refs=[(s["capital"], f"Start {T.money(s['capital'])}")])),
             extra="Daily closes"),
        card("Net P&L by month", graph(month_fig),
             note=([f"{up} of {len(by_month)} months made money. Best: {by_month.idxmax():%b %Y}, ", pnl(by_month.max()),
                    f"; worst: {by_month.idxmin():%b %Y}, ", pnl(by_month.min()),
                    ". Each month's change in equity, after every cost, with carry and interest."]
                   if len(by_month) else "No months to show.")),
        card(metric("Drawdown", "drawdown", ctx), graph(T.lines(dd.index, [{"name": "Drawdown", "y": dd.values, "color": T.LOSS, "area": True}],
                                                                height=220, ysuffix="%", dec=1)),
             note=f"Deepest drawdown {abs(sm['dd']['deepest']):.2f}% on {sm['dd']['date']:%Y-%m-%d}. Longest stretch below a "
                  f"previous peak: {sm['dd']['days']:,.0f} trading days. Now {abs(sm['dd']['now']):.2f}% below peak."),
        card("Where the equity sits, by pair", graph(allocation(run)), extra="Press play, or drag the slider to a month",
             note="Top: each pair's position as % of equity (weekly average), stacked, with what was not invested; above "
                  "the dotted line the book is using leverage. Right: the split at that moment. Bottom: each pair long "
                  "(right) or short (left)."),
        card("Each pair: returns against transaction costs", graph(returns_vs_costs(sim)),
             extra=f"Costs paid in all {T.money(tot['slippage'] + tot['commission'])}",
             note="Green: what each pair made before costs (price moves and carry); pale red if it lost before costs. "
                  "Hatched red: the slippage and transaction costs its fills paid. The diamond is what is left, the pair's net P&L."),
        grid(
            card("Cumulative net P&L by pair", graph(pnl_fig), note="After costs."),
            card("Position in each pair", graph(pos_fig),
                 note=["× equity; positive = long, negative = short. Leverage averaged ", formula("leverage", ctx),
                       f" {lev.mean():.2f}× and peaked at {lev.max():.2f}× against a cap of {s['leverage_cap']:g}×"
                       + (f"; it sat above the cap for {over:,} of {len(h):,} hours, because the cap is enforced only at "
                          "rebalances." if over else ".")]),
        ),
        card("Currency exposure", html.P(summary, className="lead"), graph(expo_fig),
             simple_table(["Currency", "Average net", "Largest long", "Largest short", "Hours held", "Hours above the cap"], rows),
             note=f"The currency cap (±{s['expo_cap']:g}×) applies to non-USD currencies only. " + _conversion(r["pairs"])),
    )
