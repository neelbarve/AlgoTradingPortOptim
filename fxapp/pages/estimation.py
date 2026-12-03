"""Estimation: each strategy–pair's expected return and risk, and how certain each estimate is."""
import numpy as np
import plotly.graph_objects as go

from .. import compute
from .. import formulas as F
from .. import theme as T
from dash import html

from ..components import card, graph, metric, page, signed, simple_table


def _no_trades(r) -> str:
    """Which strategy–pairs made no trades in the estimation period, and why, in each strategy's own words."""
    none = [a for a, n in zip(r["assets"], r["est"]["n_trades"]) if n == 0]
    if not none:
        return ""
    parts = []
    for k in dict.fromkeys(a.strategy for a in none):
        st = compute.STRATEGIES[k]
        pairs = ", ".join(T.pair_name(a.pair) for a in none if a.strategy == k)
        parts.append(f"{st.short} on {pairs}" + (f": {st.no_trade_hint}" if st.no_trade_hint else ""))
    return " No trades in the estimation period: " + "; ".join(parts) + "."


def ranked(r, est) -> go.Figure:
    """One row per strategy–pair, best first: a dot at its expected return after costs and cash, a whisker of ±2
    standard errors. Every row has its own label, so none can overlap. The scale fits the dots and most whiskers; a
    whisker that runs past it is cut at the edge with an arrow, so one noisy estimate can't squash the rest."""
    d = est[est["n_trades"] > 1].copy()   # one trade has no standard error
    if d.empty:
        return None
    d["bp"], d["half"] = d["excess_ret"] * 1e4, 2 * d["se"] * 1e4
    d = d.sort_values("bp", ascending=False)
    d["label"] = [T.asset_name(a) for a in d["Asset"]]
    lo, hi = d["bp"] - d["half"], d["bp"] + d["half"]
    left = min(0.0, d["bp"].min(), lo.quantile(0.15))
    right = max(0.0, d["bp"].max(), hi.quantile(0.85))
    pad = 0.06 * ((right - left) or 1.0)
    left, right = left - pad, right + pad
    fig = go.Figure()
    for k in r["keys"]:
        st = compute.STRATEGIES[k]
        color = T.strategy_color(k)
        mine = d[d["Asset"].str.startswith(f"{st.short} · ")]   # assets are named "short · PAIR"
        first = True
        for flag, symbol in ((True, "circle"), (False, "circle-open")):
            g = mine[(mine["bp"] > 0) == flag]
            if g.empty:
                continue
            fig.add_scatter(
                x=g["bp"], y=g["label"], mode="markers", name=st.name, legendgroup=k, showlegend=first,
                marker=dict(symbol=symbol, size=10, color=color, line=dict(color=color, width=2)),
                error_x=dict(type="data", array=g["half"].tolist(), color=color, thickness=1.5, width=0),
                customdata=np.stack([g["n_trades"], g["se"] * 1e4, g["std_ret"] * 1e4,
                                     [T.signed_text(v, ysuffix=" bp", dec=1) for v in g["bp"]]], axis=-1),
                hovertemplate="%{y}<br>after costs and cash: %{customdata[3]} per trade<br>standard error %{customdata[1]:.1f} bp"
                              " · std %{customdata[2]:.0f} bp · %{customdata[0]} trades<extra></extra>")
            first = False
    for cut, x, symbol in ((d[lo < left], left, "triangle-left"), (d[hi > right], right, "triangle-right")):
        if len(cut):
            fig.add_scatter(x=[x] * len(cut), y=cut["label"], mode="markers", showlegend=False, hoverinfo="skip",
                            marker=dict(symbol=symbol, size=9, color=T.INK2), cliponaxis=False)
    fig.add_vline(x=0, line=dict(color=T.INK2, width=1.5, dash="dash"))
    T.style(fig, height=90 + 22 * len(d), hover="closest")
    fig.update_xaxes(range=[left, right], ticksuffix=" bp", side="top", showgrid=True, gridcolor=T.GRID,
                     title=dict(text="Expected return per trade, after costs and cash · gets money right of the dashed line"))
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=list(d["label"]), autorange="reversed",
                     showgrid=False, automargin=True)
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.01, x=0), margin=dict(t=56))
    return fig


def layout(run):
    r = run.result
    est = r["est"].copy()
    est["se"] = est["std_ret"] / np.sqrt(est["n_trades"].clip(lower=1))
    fig = ranked(r, est)
    bp = lambda v: signed(T.num(v * 1e4, 1, signed=True), v) if v == v else "—"  # noqa: E731  (a return: gain and loss colors)
    rows = [[T.asset_name(x["Asset"]), f"{int(x['n_trades']):,}", bp(x["mean_ret"]), bp(x["mean_ret_net"]), bp(x["excess_ret"]),
             T.num(x["std_ret"] * 1e4, 0) if x["std_ret"] == x["std_ret"] else "—",
             T.num(x["downside_ret"] * 1e4, 0) if x["downside_ret"] == x["downside_ret"] else "—",
             T.num(x["se"] * 1e4, 1) if x["n_trades"] > 1 else "—",
             f"{x['win_rate'] * 100:.0f}%" if x["win_rate"] == x["win_rate"] else "—",
             T.num(x["avg_hours"], 0) if x["avg_hours"] == x["avg_hours"] else "—", f"{int(x['sim_trades']):,}",
             "Yes" if x["excess_ret"] == x["excess_ret"] and x["excess_ret"] > 0 else "—"] for x in est.to_dict("records")]
    ok = int((est["excess_ret"] > 0).sum())
    ctx = F.context(run.settings)
    return page(
        "Per-trade estimates",
        f"Each asset is one strategy on one pair. Its expected return is the mean of its per-trade returns after costs over the "
        f"estimation period ({r['ranges']['est'][0]} to {r['ranges']['est'][1]}), less the cash interest its margin gives up (the USD policy rate, hour by hour, while each trade was open); its "
        "risk is the standard deviation of its per-trade returns, and its downside deviation (what the best-Sortino objective "
        "uses) counts only the trades that fell short after costs and cash. The estimates stay fixed during the simulation, "
        "and only assets above zero can get money.",
        card(metric("Expected return per trade, ranked", "est_chart", ctx),
             graph(fig) if fig is not None else html.P("No strategy–pair made more than one trade.", className="note"),
             extra="Whiskers: ±2 standard errors · filled: gets money · ◀ ▶ the whisker runs past the scale",
             note="Strategy–pairs with fewer than two trades have no standard error; they are in the table below."),
        card("Every strategy–pair",
             simple_table(["Strategy · pair", "Trades", metric("Before costs", "est_before", ctx),
                           metric("After costs", "est_after", ctx), metric("After costs and cash", "est_excess", ctx),
                           metric("Std", "est_std", ctx), metric("Downside", "est_downside", ctx),
                           metric("Standard error", "est_se", ctx),
                           metric("Win rate", "est_win_rate", ctx), metric("Hours held", "est_hours", ctx),
                           "Signals in simulation", "Gets money"], rows),
             note=f"Basis points per trade. {ok} of {len(est)} strategy–pairs get money." + _no_trades(r)),
    )
