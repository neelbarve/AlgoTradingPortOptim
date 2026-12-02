"""Charts inside a study write-up: a line `<!-- chart: name -->` in studies/<study>.md is replaced by that chart.

Only the Sharp moves study has charts so far. They use the app's own hourly data (compute.market) and the study's
results in studies/sharp-moves-data/ (written by research/sharp_moves/export_app_data.py).
"""
import re
import threading
from functools import lru_cache

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import dcc, html

from fxsim.runner import backtest
from fxsim.strategies import STRATEGIES
from fxsim.strategies.sharp_moves import bars, reversal_positions

from . import compute
from . import theme as T
from .components import graph
from .paths import studies_dir

MARKER = re.compile(r"^<!--\s*chart:\s*([\w-]+)\s*-->\s*$", re.M)
HOURS = (1, 2, 4, 6, 8, 12, 16, 24, 36, 48, 72, 96)
WINDOW = ("2020-07-01", "2025-06-30")
SIDES = {"sharp_follow": "Follow", "sharp_rev": "Reversal"}
SIDE_COLOR = {"sharp_follow": T.SERIES[0], "sharp_rev": T.SERIES[1]}
BUTTONS = dict(bgcolor=T.SURFACE, bordercolor=T.AXIS, font=dict(color=T.INK2, size=12))


def body(name: str, text: str) -> list:
    """The study's markdown with each chart marker replaced by its chart. An unknown or failing chart shows a note."""
    out, pos = [], 0
    for m in MARKER.finditer(text):
        out.append(dcc.Markdown(text[pos:m.start()], className="markdown", link_target="_blank"))
        try:
            out.append(html.Div(graph(go.Figure(_built(m.group(1)))), className="study-chart"))
        except Exception as e:  # a chart that cannot be drawn (no data file) must not take the page down
            out.append(html.P(f"(Chart {m.group(1)} could not be drawn: {e})", className="note"))
        pos = m.end()
    out.append(dcc.Markdown(text[pos:], className="markdown", link_target="_blank"))
    return out


@lru_cache(maxsize=None)
def _built(name: str) -> go.Figure:
    """Each chart is built once (in the light colors; graph() recolors a copy for the theme on screen)."""
    return CHARTS[name]()


_WARM = threading.Event()


def warm():
    """Build every chart once, in a background thread (the first time only)."""
    if not _WARM.is_set():
        _WARM.set()
        threading.Thread(target=lambda: [_built(n) for n in CHARTS], daemon=True).start()


def has_charts(text: str) -> bool:
    return bool(MARKER.search(text))


# ---- data -----------------------------------------------------------------------------------------------------
def _frames():
    return compute.market()["frames"]


def _pairs():
    return [p for p in _frames() if p in dict(STRATEGIES["sharp_follow"].settings)]


def _settings(key):
    return dict(STRATEGIES[key].settings)


def _csv(name):
    return pd.read_csv(studies_dir() / "sharp-moves-data" / name)


def swings(close: np.ndarray, rev_pct: float):
    """Every swing on a series of closes: (start bar, end bar, size %, confirmed at bar). Up swings positive."""
    rev = rev_pct / 100
    out, state, hi, lo, hi_j, lo_j, start_j = [], 0, close[0], close[0], 0, 0, 0
    for j, x in enumerate(close):
        if state >= 0 and x > hi:
            hi, hi_j = x, j
        if state <= 0 and x < lo:
            lo, lo_j = x, j
        if state == 0:
            if x >= lo * (1 + rev):
                state, start_j, hi, hi_j = 1, lo_j, x, j
            elif x <= hi * (1 - rev):
                state, start_j, lo, lo_j = -1, hi_j, x, j
        elif state == 1 and x <= hi * (1 - rev):
            out.append((start_j, hi_j, (hi / close[start_j] - 1) * 100, j))
            state, start_j, lo, lo_j = -1, hi_j, x, j
        elif state == -1 and x >= lo * (1 + rev):
            out.append((start_j, lo_j, (lo / close[start_j] - 1) * 100, j))
            state, start_j, hi, hi_j = 1, lo_j, x, j
    return out


def _bar_series(pair, hours, start=None, end=None):
    f = _frames()[pair]
    if start:
        f = f.loc[start:end]
    c, ends = bars(f, hours)
    return c, pd.to_datetime(ends, utc=True)


@lru_cache(maxsize=1)
def _trades():
    """Every trade of both strategies on every pair over the app's data, with the size of the swing before entry."""
    d = compute.market()
    mk, frames, rates = d["market"], d["frames"], d["rates"]
    i0, i1 = mk.window(*WINDOW)
    rows, curves = [], {}
    for key in SIDES:
        for pair in _pairs():
            res = backtest(mk, frames, key, pair, (1.0,), rates, i0, i1)
            t = res.trades.copy()
            hours, rev, sharp, _ = _settings(key)[pair]
            c, ends = _bar_series(pair, hours)
            sw = pd.DataFrame([(ends[cj], size) for _, _, size, cj in swings(c, rev)], columns=["confirmed", "leg_%"])
            if len(t):
                t["entry_time"] = t["entry_time"].dt.as_unit("ns")   # the app's clock is in µs, the bar ends in ns
                t = pd.merge_asof(t.sort_values("entry_time"), sw.sort_values("confirmed"), left_on="entry_time",
                                  right_on="confirmed", direction="backward")
                t["key"], t["ret_%"] = key, t["ret_net"] * 100
                rows.append(t)
            curves[(key, pair)] = res.hourly["ret"].cumsum() * 100
    return pd.concat(rows, ignore_index=True), curves


def _anim_controls(fig, steps, prefix, duration=500, smooth=True):
    """A play / pause button and a slider over the figure's frames. smooth=False jumps between frames: a line whose
    number of points changes from frame to frame would otherwise be drawn half-way."""
    tween = duration // 2 if smooth else 0
    fig.update_layout(
        updatemenus=[dict(type="buttons", direction="left", x=0, y=-0.2, xanchor="left", yanchor="top", showactive=False,
                          pad=dict(r=8, t=0), **BUTTONS, buttons=[
                              dict(label="▶ Play", method="animate",
                                   args=[None, dict(frame=dict(duration=duration, redraw=True), fromcurrent=True,
                                                    transition=dict(duration=tween))]),
                              dict(label="❚❚ Pause", method="animate",
                                   args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])])],
        sliders=[dict(active=0, x=0.2, len=0.8, y=-0.2, yanchor="top", pad=dict(t=0),
                      currentvalue=dict(prefix=prefix, xanchor="right", font=dict(color=T.INK2)), font=dict(color=T.INK2),
                      bgcolor=T.GRID, bordercolor=T.AXIS, activebgcolor=T.BLUE, tickcolor=T.AXIS,
                      steps=[dict(label=s, method="animate", args=[[s], dict(mode="immediate", frame=dict(duration=0,
                                  redraw=True), transition=dict(duration=0))]) for s in steps])])
    fig.update_layout(margin=dict(b=130))   # room under the x-axis title for the controls
    return fig


# ---- the charts -----------------------------------------------------------------------------------------------
def anim_candles():
    """Animation: one year of EUR/USD as candles grow from 1 to 96 hours; the small wiggles disappear."""
    pair, steps = "EURUSD", (1, 2, 4, 8, 12, 24, 48, 96)
    data = {h: _bar_series(pair, h, "2024-01-01", "2024-12-31") for h in steps}

    def frame(h):
        c, x = data[h]
        n = sum(1 for s in swings(c, 0.5) if abs(s[2]) >= 1.0)
        return ([go.Scatter(x=x, y=c, mode="lines+markers" if h >= 24 else "lines", name=f"{h}-hour closes",
                            line=dict(color=T.BLUE, width=1.6), marker=dict(size=4, color=T.BLUE),
                            hovertemplate="%{x|%d %b %Y %H:%M}<br>%{y:.5f}<extra></extra>")],
                f"{h}-hour candles: {len(c):,} closes, {n} swings of 1% or more")

    first, title = frame(steps[0])
    fig = go.Figure(first, frames=[go.Frame(data=frame(h)[0], name=f"{h}h",
                                            layout=dict(title=dict(text=frame(h)[1]))) for h in steps])
    allc = np.concatenate([data[h][0] for h in steps])
    T.style(fig, height=420, legend=False, hover="closest")
    fig.update_layout(title=dict(text=title, x=0, font=dict(size=13, color=T.INK2)), margin=dict(t=40))
    fig.update_yaxes(range=[allc.min() * 0.995, allc.max() * 1.005])
    return _anim_controls(fig, [f"{h}h" for h in steps], "Candle length: ", 900, smooth=False)


def anim_swings():
    """Animation: the follow rule on EUR/USD daily bars, bar by bar: the swing, its peak, the trailing line, the trade."""
    key, pair = "sharp_follow", "EURUSD"
    hours, rev, sharp, _ = _settings(key)[pair]
    c, x = _bar_series(pair, hours, "2022-01-01", "2023-12-31")
    pos = reversal_positions(c, rev, sharp) * -1
    sw = swings(c, rev)
    ks = list(range(20, len(c), max(1, len(c) // 70))) + [len(c) - 1]
    lo_y, hi_y = c.min() * 0.99, c.max() * 1.01

    def frame(k):
        done = [s for s in sw if s[3] <= k]
        zx = [x[done[0][0]]] + [x[s[1]] for s in done] if done else []
        zy = [c[done[0][0]]] + [c[s[1]] for s in done] if done else []
        sharp_ends = [s for s in done if abs(s[2]) >= sharp]
        # the trailing line: the running extreme of the swing still open, moved back by rev%
        start = done[-1][1] if done else 0
        seg = c[start:k + 1]
        up = not done or done[-1][2] < 0
        ext = seg.max() if up else seg.min()
        trail = ext * (1 - rev / 100) if up else ext * (1 + rev / 100)
        entries = [j for j in range(1, k + 1) if pos[j] != pos[j - 1] and pos[j] != 0]
        return [
            go.Scatter(x=x[:k + 1], y=c[:k + 1], mode="lines", name="Daily close", line=dict(color=T.INK2, width=1.3)),
            go.Scatter(x=zx, y=zy, mode="lines+markers", name="Swings found", line=dict(color=T.BLUE, width=2),
                       marker=dict(size=6, color=T.BLUE)),
            go.Scatter(x=[x[s[1]] for s in sharp_ends], y=[c[s[1]] for s in sharp_ends], mode="markers",
                       name=f"Sharp (≥ {sharp:g}%) swing ends", marker=dict(size=13, color=T.SERIES[3], symbol="star")),
            go.Scatter(x=[x[start], x[k]], y=[trail, trail], mode="lines", name=f"Trailing {rev:g}% line",
                       line=dict(color=T.SERIES[7], width=2, dash="dash")),
            go.Scatter(x=[x[j] for j in entries], y=[c[j] for j in entries], mode="markers", name="Trade opened",
                       marker=dict(size=12, color=[T.SERIES[5] if pos[j] > 0 else T.SERIES[7] for j in entries],
                                   symbol=["triangle-up" if pos[j] > 0 else "triangle-down" for j in entries])),
        ]

    names = [f"{x[k]:%d %b %Y}" for k in ks]
    fig = go.Figure(frame(ks[0]), frames=[go.Frame(data=frame(k), name=n) for k, n in zip(ks, names)])
    T.style(fig, height=440, hover="closest")
    fig.update_xaxes(range=[x[0], x[-1]])
    fig.update_yaxes(range=[lo_y, hi_y])
    return _anim_controls(fig, names, "", 250, smooth=False)


def tradeoff_bubbles():
    """Animated over the reversal size: swings a year against the average swing, each pair at each candle length."""
    revs = (0.5, 1.0, 1.5, 2.0, 3.0)
    years = (pd.Timestamp(WINDOW[1]) - pd.Timestamp(WINDOW[0])).days / 365.25
    series = {(p, h): _bar_series(p, h, *WINDOW)[0] for p in _pairs() for h in HOURS}

    def frame(r):
        out = []
        for p in _pairs():
            pts = [(len(sw) / years, np.mean(np.abs([s[2] for s in sw]))) for h in HOURS
                   if (sw := swings(series[(p, h)], r))]
            out.append(go.Scatter(
                x=[a for a, _ in pts], y=[b for _, b in pts], mode="lines+markers+text", name=T.pair_name(p),
                text=[f"{h}h" if h in (1, 24, 96) else "" for h in HOURS], textposition="top center",
                textfont=dict(size=10, color=T.INK2),
                marker=dict(size=[8 + 2 * np.log2(h) for h in HOURS], color=T.pair_color(p), line=dict(color=T.SURFACE, width=1)),
                line=dict(color=T.pair_color(p), width=1),
                customdata=[[h, 0.03 / b * 100] for h, (_, b) in zip(HOURS, pts)],
                hovertemplate="%{customdata[0]}-hour candles<br>%{x:.0f} swings a year, average %{y:.2f}%"
                              "<br>a round trip (~0.03%) costs %{customdata[1]:.1f}% of an average swing<extra>"
                              + T.pair_name(p) + "</extra>"))
        return out

    fig = go.Figure(frame(revs[1]), frames=[go.Frame(data=frame(r), name=f"{r:g}%") for r in revs])
    T.style(fig, height=460, hover="closest", xtitle="Swings a year (log scale)", ytitle="Average swing, %")
    fig.update_xaxes(type="log")
    fig.update_yaxes(rangemode="tozero")
    fig = _anim_controls(fig, [f"{r:g}%" for r in revs], "A swing ends after a reversal of ", 900)
    fig.layout.sliders[0].active = 1
    return fig


def heatmap_bar_length():
    """Median Sharpe of every setting, by pair and candle length, in the check years; buttons switch the side."""
    b = _csv("by_bar_length.csv")
    pairs = [p for p in T.PAIR_ORDER + ["EURJPY"] if p in set(b.pair)]
    fig = go.Figure()
    for k, side in enumerate(("follow", "reversal")):
        g = b[b.side == side].pivot(index="pair", columns="hours", values="median_check_sharpe").reindex(pairs)
        fig.add_heatmap(z=g.to_numpy(), x=[f"{h}h" for h in g.columns], y=[T.pair_name(p) for p in pairs],
                        zmid=0, zmin=-0.6, zmax=0.6, visible=k == 0, name=side.title(),
                        colorscale=[[0, T.NEG], [0.5, T.GRID], [1, T.BLUE]],
                        text=np.round(g.to_numpy(), 2), texttemplate="%{text}", textfont=dict(size=10),
                        colorbar=dict(title=dict(text="Sharpe", font=dict(color=T.INK2)), tickfont=dict(color=T.INK2)),
                        hovertemplate="%{y}, %{x} candles<br>median Sharpe %{z:.2f}<extra>" + side + "</extra>")
    fig.update_layout(updatemenus=[dict(type="buttons", direction="left", x=0, y=1.12, xanchor="left", **BUTTONS,
                                        buttons=[dict(label=s, method="update", args=[{"visible": [i == j for j in (0, 1)]}])
                                                 for i, s in enumerate(("Follow", "Reversal"))])])
    T.style(fig, height=330, legend=False, hover="closest")
    fig.update_layout(margin=dict(t=48))
    fig.update_xaxes(type="category")
    return fig


def stop_lines():
    """Sharpe in the picking years by stop %, each pair at its picked bar length and thresholds; buttons switch side."""
    s = _csv("stop_sensitivity.csv")
    fig, vis = go.Figure(), []
    for side in ("follow", "reversal"):
        for p in [q for q in T.PAIR_ORDER + ["EURJPY"] if q in set(s.pair)]:
            g = s[(s.side == side) & (s.pair == p)].sort_values("stop_%")
            chosen = g["chosen"].astype(bool)
            fig.add_scatter(x=g["stop_%"], y=g["pick_sharpe"], mode="lines+markers", name=T.pair_name(p),
                            visible=side == "follow", line=dict(color=T.pair_color(p), width=2),
                            marker=dict(size=np.where(chosen, 15, 7), color=T.pair_color(p),
                                        symbol=np.where(chosen, "star", "circle"), line=dict(color=T.SURFACE, width=1)),
                            hovertemplate="stop %{x:g}%<br>Sharpe %{y:.2f}<extra>" + T.pair_name(p) + "</extra>")
            vis.append(side)
    fig.update_layout(updatemenus=[dict(type="buttons", direction="left", x=1, y=1.18, xanchor="right", **BUTTONS,
                                        buttons=[dict(label=s.title(), method="update",
                                                      args=[{"visible": [v == s for v in vis]}]) for s in ("follow", "reversal")])])
    T.style(fig, height=360, hover="closest", xtitle="Trailing stop, %", ytitle="Sharpe 2003-2012")
    fig.update_layout(margin=dict(t=70))
    return fig


def surface_thresholds():
    """3-D: Sharpe over the reversal size and the sharp-move size (follow), one pair at a time."""
    s = _csv("surface.csv")
    pairs = [p for p in T.PAIR_ORDER + ["EURJPY"] if p in set(s.pair)]
    fig = go.Figure()
    for k, p in enumerate(pairs):
        g = s[s.pair == p].pivot(index="sharp_%", columns="rev_%", values="pick_sharpe")
        fig.add_surface(z=g.to_numpy(), x=g.columns, y=g.index, visible=k == 0, name=T.pair_name(p),
                        colorscale=[[0, T.NEG], [0.5, T.GRID], [1, T.BLUE]], cmid=0, showscale=False,
                        hovertemplate="reversal %{x:g}%, sharp %{y:g}%<br>Sharpe %{z:.2f}<extra></extra>")
    fig.update_layout(updatemenus=[dict(type="dropdown", x=0, y=1.08, xanchor="left", **BUTTONS,
                                        buttons=[dict(label=T.pair_name(p), method="update",
                                                      args=[{"visible": [i == j for j in range(len(pairs))]}])
                                                 for i, p in enumerate(pairs)])])
    T.style(fig, height=480, legend=False, hover="closest")
    axis = dict(gridcolor=T.GRID, color=T.INK2, backgroundcolor="rgba(0,0,0,0)")
    fig.update_layout(scene=dict(xaxis=dict(title="Reversal %", **axis), yaxis=dict(title="Sharp move %", **axis),
                                 zaxis=dict(title="Sharpe", **axis), camera=dict(eye=dict(x=1.6, y=-1.5, z=0.9))),
                      margin=dict(t=40))
    return fig


def equity_race():
    """Animation: each strategy-pair's running return, month by month, over the app's data."""
    _, curves = _trades()
    keys = [(k, p) for k in SIDES for p in _pairs()]
    monthly = {kp: curves[kp].resample("ME").last().ffill() for kp in keys}
    months = monthly[keys[0]].index
    labels = [f"{SIDES[k]} · {T.pair_name(p)}" for k, p in keys]
    lim = max(abs(m).max() for m in monthly.values()) * 1.1

    def frame(t):
        v = [float(monthly[kp].get(t, 0.0)) for kp in keys]
        return [go.Bar(x=v, y=labels, orientation="h", marker=dict(color=[SIDE_COLOR[k] for k, _ in keys]),
                       text=[f"{x:+.1f}%" for x in v], textposition="outside", textfont=dict(color=T.INK2),
                       hovertemplate="%{y}: %{x:+.2f}%<extra></extra>")]

    names = [f"{t:%b %Y}" for t in months]
    fig = go.Figure(frame(months[0]), frames=[go.Frame(data=frame(t), name=n) for t, n in zip(months, names)])
    T.style(fig, height=440, legend=False, hover="closest", xtitle="Return on notional since Jul 2020, %")
    fig.update_xaxes(range=[-lim, lim], zeroline=True, zerolinecolor=T.AXIS)
    fig.update_yaxes(autorange="reversed")
    return _anim_controls(fig, names, "", 180)


def equity_lines():
    """Running return of both strategies on each pair (follow solid, reversal dotted)."""
    _, curves = _trades()
    fig = go.Figure()
    for (k, p), cur in curves.items():
        d = cur.resample("D").last().dropna()
        fig.add_scatter(x=d.index, y=d.to_numpy(), mode="lines", name=f"{SIDES[k]} · {T.pair_name(p)}",
                        legendgroup=SIDES[k], line=dict(color=T.pair_color(p), width=1.8,
                                                        dash="solid" if k == "sharp_follow" else "dot"),
                        hovertemplate="%{y:+.2f}%<extra>" + f"{SIDES[k]} · {T.pair_name(p)}" + "</extra>")
    fig.add_hline(y=0, line=dict(color=T.MUTED, width=1, dash="dot"))
    return T.style(fig, height=400, ysuffix="%", ytitle="Return on notional, %")


def leg_vs_return():
    """Each trade: how big the swing before it was, against what the trade made."""
    t, _ = _trades()
    fig = go.Figure()
    for k in SIDES:
        g = t[t.key == k]
        fig.add_scatter(x=g["leg_%"].abs(), y=g["ret_%"], mode="markers", name=SIDES[k],
                        marker=dict(size=9, color=SIDE_COLOR[k], opacity=0.7, line=dict(color=T.SURFACE, width=1)),
                        customdata=np.stack([g["pair"].map(T.pair_name), g["entry_time"].dt.strftime("%d %b %Y"),
                                             g["exit_reason"]], axis=1),
                        hovertemplate="%{customdata[0]}, %{customdata[1]}<br>swing before: %{x:.2f}%<br>"
                                      "trade: %{y:+.2f}% (%{customdata[2]})<extra>" + SIDES[k] + "</extra>")
    fig.add_hline(y=0, line=dict(color=T.MUTED, width=1, dash="dot"))
    return T.style(fig, height=380, hover="closest", xtitle="Size of the sharp swing before the trade, %",
                   ytitle="Trade return after costs, %")


def calendar_heat():
    """When the sharp swings came: count of sharp swing ends (follow settings) by month, all pairs."""
    rows = []
    for p in _pairs():
        hours, rev, sharp, _ = _settings("sharp_follow")[p]
        c, x = _bar_series(p, hours, *WINDOW)
        rows += [x[cj] for _, _, size, cj in swings(c, rev) if abs(size) >= sharp]
    s = pd.Series(1, index=pd.DatetimeIndex(rows))
    g = s.groupby([s.index.year, s.index.month]).sum().unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0)
    fig = go.Figure(go.Heatmap(z=g.to_numpy(), x=["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct",
                                                     "Nov", "Dec"], y=[str(y) for y in g.index],
                               colorscale=[[0, T.SURFACE], [1, T.SERIES[1]]], xgap=3, ygap=3,
                               text=g.to_numpy(), texttemplate="%{text}", textfont=dict(size=11),
                               colorbar=dict(title=dict(text="Swings", font=dict(color=T.INK2)), tickfont=dict(color=T.INK2)),
                               hovertemplate="%{x} %{y}: %{z} sharp swings<extra></extra>"))
    T.style(fig, height=300, legend=False, hover="closest")
    fig.update_xaxes(type="category")
    fig.update_yaxes(type="category", autorange="reversed")
    return fig


def peak_clock():
    """When in the day do peaks and bottoms happen? Swing extremes on hourly closes (0.5% reversal), by UTC hour."""
    counts = np.zeros(24)
    for p in _pairs():
        c, x = _bar_series(p, 1, *WINDOW)
        for _, ej, _, _ in swings(c, 0.5):
            counts[(x[ej] - pd.Timedelta(hours=1)).hour] += 1   # x is the bar's end; the extreme is that hour's close
    fig = go.Figure(go.Barpolar(r=counts, theta=[h * 15 for h in range(24)], width=[13] * 24,
                                marker=dict(color=counts, colorscale=[[0, T.GRID], [1, T.BLUE]], line=dict(color=T.SURFACE)),
                                customdata=[f"{h:02d}:00-{(h + 1) % 24:02d}:00" for h in range(24)],
                                hovertemplate="%{customdata} UTC: %{r:.0f} peaks and bottoms<extra></extra>"))
    T.style(fig, height=420, legend=False, hover="closest")
    fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)",
                                 angularaxis=dict(direction="clockwise", rotation=90, color=T.INK2, gridcolor=T.GRID,
                                                  tickvals=[h * 15 for h in range(0, 24, 3)],
                                                  ticktext=[f"{h:02d}:00" for h in range(0, 24, 3)]),
                                 radialaxis=dict(color=T.MUTED, gridcolor=T.GRID, showticklabels=False)),
                      margin=dict(t=40, b=40))
    return fig


def trades_sunburst():
    """All trades: strategy, then pair, then how each ended; size is the number of trades."""
    t, _ = _trades()
    t = t.assign(side=t.key.map(SIDES), pair_n=t.pair.map(T.pair_name),
                 how=t.exit_reason.map({"signal": "next swing ended", "trailing stop": "stop", "end": "still open"}))
    ids, labels, parents, values, colors = [], [], [], [], []
    for side, g in t.groupby("side"):
        ids.append(side), labels.append(side), parents.append(""), values.append(len(g))
        colors.append(SIDE_COLOR["sharp_follow" if side == "Follow" else "sharp_rev"])
        for p, h in g.groupby("pair_n"):
            pid = f"{side}/{p}"
            ids.append(pid), labels.append(p), parents.append(side), values.append(len(h))
            colors.append(T.pair_color(h.pair.iloc[0]))
            for how, q in h.groupby("how"):
                ids.append(f"{pid}/{how}"), labels.append(f"{how}<br>{q['ret_%'].mean():+.2f}% avg")
                parents.append(pid), values.append(len(q)), colors.append(T.SERIES[5] if q["ret_%"].mean() > 0 else T.SERIES[7])
    fig = go.Figure(go.Sunburst(ids=ids, labels=labels, parents=parents, values=values, branchvalues="total",
                                marker=dict(colors=colors, line=dict(color=T.SURFACE, width=1)),
                                insidetextfont=dict(color="#ffffff"),
                                hovertemplate="%{label}<br>%{value} trades<extra></extra>"))
    T.style(fig, height=460, legend=False, hover="closest")
    return fig


def hold_violins():
    """How long trades last, by pair: follow on the left half, reversal on the right."""
    t, _ = _trades()
    fig = go.Figure()
    for k, side in (("sharp_follow", "negative"), ("sharp_rev", "positive")):
        g = t[t.key == k]
        fig.add_violin(x=g.pair.map(T.pair_name), y=g["hours_held"] / 24, side=side, name=SIDES[k],
                       line=dict(color=SIDE_COLOR[k]), fillcolor=T._rgba(SIDE_COLOR[k], 0.3), points="all",
                       pointpos=-0.4 if side == "negative" else 0.4, jitter=0.2, marker=dict(size=4, color=SIDE_COLOR[k]),
                       scalemode="count", spanmode="hard", meanline=dict(visible=True, color=T.INK2),
                       hovertemplate="%{y:.1f} days<extra>" + SIDES[k] + "</extra>")
    fig.update_layout(violingap=0.1, violinmode="overlay")
    return T.style(fig, height=380, hover="closest", ytitle="Days held")


CHARTS = {f.__name__: f for f in (anim_candles, anim_swings, tradeoff_bubbles, heatmap_bar_length, stop_lines,
                                   surface_thresholds, equity_race, equity_lines, leg_vs_return, calendar_heat,
                                   peak_clock, trades_sunburst, hold_violins)}
