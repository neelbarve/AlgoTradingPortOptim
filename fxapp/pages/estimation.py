"""Estimation: each strategy–pair's expected return and risk, and how certain each estimate is."""
import numpy as np
import plotly.graph_objects as go

from .. import compute
from .. import formulas as F
from .. import theme as T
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


def layout(run):
    r = run.result
    est = r["est"].copy()
    est["se"] = est["std_ret"] / np.sqrt(est["n_trades"].clip(lower=1))
    fig = go.Figure()
    for k in r["keys"]:
        st = compute.STRATEGIES[k]
        name = st.name
        sub = est[est["Asset"].str.startswith(f"{st.short} · ") & (est["n_trades"] > 1)]  # assets are named "short · PAIR"
        if sub.empty:
            continue
        q = sub["excess_ret"] > 0
        color = T.strategy_color(k)
        for flag, symbol in ((True, "circle"), (False, "circle-open")):
            d = sub[q == flag]
            if d.empty:
                continue
            fig.add_scatter(
                x=d["std_ret"] * 1e4, y=d["excess_ret"] * 1e4, mode="markers",
                name=f"{name}{'' if flag else ' (doesn’t qualify)'}",
                marker=dict(symbol=symbol, size=13, color=color, line=dict(color=color if not flag else T.SURFACE, width=2.5 if not flag else 2)),
                error_y=dict(type="data", array=(2 * d["se"] * 1e4).tolist(), color=color, thickness=1.5, width=0),
                customdata=np.stack([[T.asset_name(a) for a in d["Asset"]], d["n_trades"], d["se"] * 1e4,
                                     [T.signed_text(v * 1e4, ysuffix=" bp", dec=1) for v in d["excess_ret"]]], axis=-1),
                hovertemplate="%{customdata[0]}<br>after costs and cash: %{customdata[3]}<br>standard error %{customdata[2]:.1f} bp"
                              "<br>std %{x:.0f} bp · %{customdata[1]} trades<extra></extra>",
            )
            if flag:  # the ones that get money are named, written upwards from the point so close points don't collide
                for a, x, y in zip(d["Asset"], d["std_ret"] * 1e4, d["excess_ret"] * 1e4):
                    fig.add_annotation(x=x, y=y, text=T.asset_name(a), textangle=-90, showarrow=False, xanchor="center",
                                       yanchor="bottom", yshift=12, font=dict(color=T.INK, size=12))
    fig.add_hline(y=0, line=dict(color=T.INK2, width=1.5, dash="dash"),
                  annotation=dict(text="Gets money above this line", font=dict(size=11, color=T.INK2), xanchor="right", x=1,
                                   yanchor="top"))
    T.style(fig, height=520, ysuffix=" bp", hover="closest")
    fig.update_xaxes(ticksuffix=" bp", title=dict(text="Standard deviation per trade"))
    fig.update_yaxes(title=dict(text="Expected return per trade, after costs and cash"))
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
        card(metric("Expected return against risk, per trade", "est_chart", ctx), graph(fig),
             extra="Bars: ±2 standard errors · filled: gets money"),
        card("Every strategy–pair",
             simple_table(["Strategy · pair", "Trades", metric("Before costs", "est_before", ctx),
                           metric("After costs", "est_after", ctx), metric("After costs and cash", "est_excess", ctx),
                           metric("Std", "est_std", ctx), metric("Downside", "est_downside", ctx),
                           metric("Standard error", "est_se", ctx),
                           metric("Win rate", "est_win_rate", ctx), metric("Hours held", "est_hours", ctx),
                           "Signals in simulation", "Gets money"], rows),
             note=f"Basis points per trade. {ok} of {len(est)} strategy–pairs get money." + _no_trades(r)),
    )
