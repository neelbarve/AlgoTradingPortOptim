"""Charts over time with their trades on them, one look for Home, Optimizer and Strategy trades.

- The lines (equity or price) answer hover together ("x unified"), and every trade is placed on the lines' own
  time grid, so hovering a day lists the lines' values and that day's trades.
- Buys are triangles, up for a long and down for a short (a diamond when one day holds both); sales and closes
  are circles, stops crosses. A sale's hover says what it realized and where the total stands; a buy's, its size
  and the average cost it leaves.
- Zoomed out, the lines are daily (each day's last value) and trades are grouped by day. Zoomed in to
  HOURLY_DAYS or less, the chart is rebuilt hour by hour for the visible window (register): the figure keeps its
  uirevision, so the reader's zoom stays where it was.

A chart is named "kind" or "kind|arg|...", and BUILDERS[kind](run, args, window) draws it; the name is all the
callback needs to draw it again.

Every marker carries what it shows (customdata "<book>::<ref>,<ref>"): a position's signal, "asset|k", or a strategy
trade's row. Clicking a marker (assets/chart-picks.js, which puts the click in the "chart-pick" store) opens its trades
in their list: the Trades page, the Optimizer's every-signal table, or the Strategy trades page's trade list.
"""
from urllib.parse import parse_qs, urlencode

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import MATCH, Input, Output, State, ctx, dcc, no_update

from . import compute
from . import theme as T
from .theme import GRAPH_CONFIG

HOURLY_DAYS = 45
WHEN = "%b %d %H:%M"  # each trade line carries its own date: hover can list a nearby day's trade too
BUY_KINDS = ("entry", "re-entry", "add")
STOP_KINDS = ("trailing stop", "target")
BUY_VERBS = {"entry": "opened", "re-entry": "bought back", "add": "added to"}
SALE_VERBS = {"trim": "cut back", "signal": "closed (strategy exit)", "rebalanced out": "dropped by the optimizer",
              "trailing stop": "stopped out", "target": "closed at the take-profit", "end of simulation": "closed at the end",
              "end": "closed at the end"}


# ---- Formats ---------------------------------------------------------------------------------------------
def pair_of(asset: str) -> str:
    return asset.rsplit(" · ", 1)[-1]


def price(pair: str, v) -> str:
    if v is None or v != v:
        return "—"
    return f"{v:,.3f}" if pair.endswith("JPY") else f"{v:,.5f}"


def units(pair: str, u: float) -> str:
    return f"{abs(u):,.0f} {pair[:3]}"


def _signed_money(v) -> str:
    """Dollars with their sign, in the gain or loss color (hover text)."""
    return T.colored(T.money(v, signed=True), v)


# ---- Trades as events ------------------------------------------------------------------------------------
# A frame of events: time, side ("long"/"short"), sale (bool), stop (bool), price, text (one hover line) and ref (what
# a click opens: a position's signal "asset|k", or a strategy trade's row number).
EVENT_COLS = ["time", "side", "sale", "stop", "price", "text", "ref"]
REF_SEP = "::"


def position_events(log: pd.DataFrame) -> pd.DataFrame:
    """A book's positions log (fxsim.portfolio, positions_log) as events."""
    if log.empty:
        return pd.DataFrame(columns=EVENT_COLS)
    rows = []
    for e in log.itertuples(index=False):
        pair = pair_of(e.asset)
        sale = e.kind not in BUY_KINDS
        if sale:
            text = (f"{e.time:{WHEN}} {T.asset_name(e.asset)} {SALE_VERBS.get(e.kind, e.kind)} {units(pair, e.units)} at "
                    f"{price(pair, e.price)} · realized {_signed_money(e.realized)} · signal so far "
                    f"{_signed_money(e.signal_total)}")
        else:
            text = (f"{e.time:{WHEN}} {T.asset_name(e.asset)} {BUY_VERBS.get(e.kind, e.kind)} {e.side} {units(pair, e.units)} "
                    f"at {price(pair, e.price)} · average cost {price(pair, e.avg_cost)}")
        rows.append({"time": e.time, "side": e.side, "sale": sale, "stop": e.kind in STOP_KINDS, "price": e.price,
                     "text": text, "ref": f"{e.asset}|{int(e.signal)}"})
    return pd.DataFrame(rows, columns=EVENT_COLS)


def trade_events(trades: pd.DataFrame, hourly: pd.DataFrame, pair: str, notional: float) -> pd.DataFrame:
    """A strategy's own trades (fxsim.engine) as events: an entry and an exit each."""
    if trades.empty:
        return pd.DataFrame(columns=EVENT_COLS)
    be = hourly["breakeven"] if "breakeven" in hourly.columns else None
    rows, total = [], 0.0
    for row, t in enumerate(trades.itertuples(index=False)):
        side = "long" if t.direction > 0 else "short"
        entry_be = be.get(t.entry_time) if be is not None else None
        rows.append({"time": t.entry_time, "side": side, "sale": False, "stop": False, "price": t.entry_price, "ref": str(row),
                     "text": f"{t.entry_time:{WHEN}} opened {side} {T.money(notional)} at {price(pair, t.entry_price)}"
                             + (f" · break-even {price(pair, entry_be)}" if entry_be is not None and entry_be == entry_be else "")})
        total += t.net_pnl
        avg = getattr(t, "avg_cost", None)
        rows.append({"time": t.exit_time, "side": side, "sale": True, "stop": t.exit_reason in STOP_KINDS,
                     "price": t.exit_price, "ref": str(row),
                     "text": f"{t.exit_time:{WHEN}} {SALE_VERBS.get(t.exit_reason, t.exit_reason)} at {price(pair, t.exit_price)}"
                             + (f" (average cost {price(pair, avg)})" if avg is not None and avg == avg else "")
                             + f" · P&L {_signed_money(t.net_pnl)}: price {_signed_money(t.price_pnl)}, carry "
                               f"{_signed_money(t.carry)}, costs {_signed_money(-(t.slippage + t.commission))}"
                             + f" · total so far {_signed_money(total)}"})
    return pd.DataFrame(rows, columns=EVENT_COLS)


def trade_traces(book: str, color: str, events: pd.DataFrame, mode: str, line: pd.Series | None = None,
                 names: tuple[str, str] | None = None, visible=True) -> list:
    """Markers for a book's buys and sales, grouped by day ("D") or hour ("H"). With `line` (an equity curve on the
    same grid) the markers sit on it; without, at the trade's price. names: the two traces' names (default
    "<book> buys" and "<book> sales"); each hover group is headed by its trace's name. Both traces are always
    there, empty if need be, with fixed uids, so a chart redrawn for a zoom keeps the reader's legend choices."""
    ev = events.copy() if not events.empty else pd.DataFrame(columns=EVENT_COLS + ["x"])
    if not events.empty:
        ev["x"] = ev["time"].dt.floor("D") if mode == "D" else ev["time"]
    names = names or (f"{book} buys", f"{book} sales")
    out = []
    for sale, label in ((False, names[0]), (True, names[1])):
        part = ev[ev["sale"] == sale]
        xs, ys, symbols, texts, refs = [], [], [], [], []
        for x, g in part.groupby("x", sort=True):
            if line is not None:
                if x not in line.index:
                    continue
                y = float(line.loc[x])
            else:
                y = float(g["price"].iloc[-1])
            if sale:
                symbol = "x" if g["stop"].all() else "circle"
            else:
                sides = set(g["side"])
                symbol = "triangle-up" if sides == {"long"} else ("triangle-down" if sides == {"short"} else "diamond")
            xs.append(x)
            ys.append(y)
            symbols.append(symbol)
            texts.append(f"<b>{label}</b><br>" + "<br>".join(g["text"]))
            refs.append(book + REF_SEP + ",".join(dict.fromkeys(str(r) for r in g["ref"])))
        if xs:
            # The legend draws a trace's first marker: lead with the plainest one (a triangle up, a circle).
            prefer = ("circle", "x") if sale else ("triangle-up", "triangle-down", "diamond")
            first = min(range(len(xs)), key=lambda j: (prefer.index(symbols[j]), j))
            order = [first] + [j for j in range(len(xs)) if j != first]
            xs, ys, symbols, texts, refs = ([v[j] for j in order] for v in (xs, ys, symbols, texts, refs))
        out.append(go.Scatter(x=xs, y=ys, mode="markers", name=label, legendgroup=book, hovertext=texts, uid=label,
                              customdata=refs, visible=visible,
                              marker=dict(symbol=symbols or ("circle" if sale else "triangle-up"), size=10 if not sale else 8,
                                          color=color, line=dict(color=T.SURFACE, width=1)),
                              hovertemplate="%{hovertext}<extra></extra>"))
    return out


# ---- Clicks: what a click on a marker picked, and the address that opens it -------------------------------------
def picked(pick, chart) -> dict[str, list[str]]:
    """The trades a click on `chart` picked, by book ("Portfolio", "Blind book", "Trades"), from the "chart-pick" store
    that assets/chart-picks.js fills: {"chart": name, "picks": ["<book>::<ref>,<ref>", ...]}. Empty for another chart.
    `chart` is a name, or a prefix ending in "|" for charts named "kind|arg|...", such as "strategy|"."""
    name = str((pick or {}).get("chart", ""))
    if not (name.startswith(chart) if chart.endswith("|") else name == chart):
        return {}
    out: dict[str, list[str]] = {}
    for cd in (pick or {}).get("picks", []):
        if isinstance(cd, str) and REF_SEP in cd:
            book, refs = cd.split(REF_SEP, 1)
            out.setdefault(book, [])
            out[book] += [r for r in refs.split(",") if r and r not in out[book]]
    return out


def query_refs(query) -> list[str]:
    """The signals in an address's query, ?signals=asset|k,asset|k."""
    if not query:
        return []
    return [x for v in parse_qs(str(query).lstrip("?")).get("signals", []) for x in v.split(",") if x]


def href(path: str, refs) -> str:
    return f"{path}?{urlencode({'signals': ','.join(refs)})}"


# ---- The time grid ---------------------------------------------------------------------------------------
def grid(window) -> tuple[str, pd.Timestamp | None, pd.Timestamp | None]:
    """("D", None, None) for everything daily, or ("H", t0, t1): hourly over the visible window and a margin."""
    if window is None:
        return "D", None, None
    t0, t1 = window
    span = t1 - t0
    if span > pd.Timedelta(days=HOURLY_DAYS):
        return "D", None, None
    pad = max(span / 4, pd.Timedelta(hours=12))
    return "H", t0 - pad, t1 + pad


def on_grid(series: pd.Series, mode: str, t0=None, t1=None, keep_gaps: bool = False) -> pd.Series:
    """A line on the chart's grid: each day's last value, or the hours of the window."""
    if mode == "D":
        daily = series.resample("1D").last()
        return daily if keep_gaps else daily.dropna()
    return series.loc[t0:t1]


def window_events(events: pd.DataFrame, mode: str, t0=None, t1=None) -> pd.DataFrame:
    if mode == "D" or events.empty:
        return events
    return events[(events["time"] >= t0) & (events["time"] <= t1)]


def finish(fig: go.Figure, name: str, mode: str, height: int, yprefix: str = "", ysuffix: str = "") -> go.Figure:
    T.style(fig, height=height, yprefix=yprefix, ysuffix=ysuffix, hover="x unified")
    fig.update_layout(uirevision=name, meta={"grid": mode})
    return fig


# ---- The charts ------------------------------------------------------------------------------------------
def _cash_line(run, mode, t0, t1):
    return {"name": "Idle cash at the USD rate", "series": on_grid(compute.cash_path(run), mode, t0, t1)}


def _equity(fig, book, color, sim, mode, t0, t1, visible=True):
    """A book's equity line and its trades, one legend group: switching the line on or off takes its trades along."""
    shown = True if visible else "legendonly"
    line = on_grid(sim["hourly"]["equity"], mode, t0, t1)
    fig.add_scatter(x=line.index, y=line.values, name=book, mode="lines", legendgroup=book, uid=book,
                    visible=shown, line=dict(color=color, width=2),
                    hovertemplate="%{y:$,.2f}<extra>" + book + "</extra>")
    events = window_events(position_events(sim["positions_log"]), mode, t0, t1)
    for tr in trade_traces(book, color, events, mode, line, visible=shown):
        fig.add_trace(tr)


def _cash(fig, run, mode, t0, t1):
    c = _cash_line(run, mode, t0, t1)
    fig.add_scatter(x=c["series"].index, y=c["series"].values, name=c["name"], mode="lines", visible="legendonly",
                    uid="idle cash", line=dict(color=T.MUTED, width=1.5, dash="dash"),
                    hovertemplate="%{y:$,.2f}<extra>" + c["name"] + "</extra>")


def home(run, args, window) -> go.Figure:
    """The portfolio's equity with its trades; the blind book (with its trades) and idle cash to switch on from the
    legend."""
    mode, t0, t1 = grid(window)
    fig = go.Figure()
    _equity(fig, "Portfolio", T.BLUE, run.result["sim"], mode, t0, t1)
    _equity(fig, "Blind book", T.ORANGE, compute.versus_blind(run)["blind"], mode, t0, t1, visible=False)
    _cash(fig, run, mode, t0, t1)
    fig.add_hline(y=run.settings["capital"], line=dict(color=T.MUTED, width=1, dash="dot"))
    return finish(fig, "home", mode, 380, yprefix="$")


def optimizer(run, args, window) -> go.Figure:
    """Both books' equity with their trades; idle cash to switch on from the legend."""
    mode, t0, t1 = grid(window)
    fig = go.Figure()
    _equity(fig, "Portfolio", T.BLUE, run.result["sim"], mode, t0, t1)
    _equity(fig, "Blind book", T.ORANGE, compute.versus_blind(run)["blind"], mode, t0, t1)
    _cash(fig, run, mode, t0, t1)
    return finish(fig, "optimizer", mode, 380, yprefix="$")


def _trade_segments(raw: pd.Series, close: pd.Series, trades: pd.DataFrame, i0: int, mode, t0, t1) -> list:
    """The close split by what the strategy held: (name, y, color, width, dash) for winning trades, losing trades
    and no position. Each part also takes the point after it, so the parts join up."""
    state = np.zeros(len(raw))   # +1 inside a winning trade, -1 inside a losing one, 0 out of the market
    for e, x, pnl in zip(trades["entry_i"], trades["exit_i"], trades["net_pnl"]):
        state[max(int(e) - i0, 0):max(int(x) - i0 + 1, 0)] = 1 if pnl > 0 else -1
    st = pd.Series(state, index=raw.index)
    if mode == "D":   # a day with a trade in it takes that trade's state (the day's last one)
        st = st.replace(0, np.nan).resample("1D").last().fillna(0)
    st = st.reindex(close.index).fillna(0).to_numpy()
    out = []
    for s, name, color, width, dash in ((1, "In a winning trade", T.GAIN, 1.8, "solid"),
                                        (-1, "In a losing trade", T.LOSS, 1.8, "solid"),
                                        (0, "Out of the market", T.MUTED, 1, "dash")):
        part = st == s
        part[1:] |= part[:-1]   # and the next point, so the line reaches where the next part starts
        out.append((name, np.where(part, close.to_numpy(), np.nan), color, width, dash))
    return out


def strategy(run, args, window) -> go.Figure:
    """One strategy on one pair, on its own: the price, its trailing stop and break-even, and its trades."""
    key, period, pair = args
    r = run.result
    res = compute.strategy_runs(run, key, period)[pair]
    md = compute.market()
    i0, i1 = md["market"].window(*r["ranges"][period])
    mode, t0, t1 = grid(window)
    fig = go.Figure()
    raw = md["frames"][pair]["close"].iloc[i0:i1]
    close = on_grid(raw, mode, t0, t1)
    # The close carries the hover; on screen it is drawn in three parts: solid green or red from each trade's entry
    # to its exit (by what the trade made), faint and dashed while the strategy is out of the market.
    fig.add_scatter(x=close.index, y=close.values, name="Close", mode="lines", line=dict(color="rgba(0,0,0,0)"),
                    showlegend=False, uid="close", hovertemplate="%{y:,.5f}<extra>Close</extra>")
    for name, y, color, width, dash in _trade_segments(raw, close, res.trades, i0, mode, t0, t1):
        fig.add_scatter(x=close.index, y=y, name=name, mode="lines", uid=name, hoverinfo="skip", connectgaps=False,
                        line=dict(color=color, width=width, dash=dash))
    hr = res.hourly
    if "stop" in hr.columns and hr["stop"].notna().any():
        stop = on_grid(hr["stop"], mode, t0, t1, keep_gaps=True)
        fig.add_scatter(x=stop.index, y=stop.values, name="Trailing stop", mode="lines", uid="stop",
                        line=dict(color=T.SERIES[4], width=1.2, dash="dot"), hovertemplate="%{y:,.5f}<extra>Trailing stop</extra>")
    if "breakeven" in hr.columns and hr["breakeven"].notna().any():
        be = on_grid(hr["breakeven"], mode, t0, t1, keep_gaps=True)
        fig.add_scatter(x=be.index, y=be.values, name="Break-even (average cost)", mode="lines", uid="break-even",
                        line=dict(color=T.BLUE, width=1.5, shape="hv"),
                        hovertemplate="%{y:,.5f}<extra>Break-even</extra>")
    events = window_events(trade_events(res.trades, hr, pair, r["ex"].notional), mode, t0, t1)
    for tr in trade_traces("Trades", T.BLUE, events, mode, names=("Entries", "Exits")):
        fig.add_trace(tr)
    return finish(fig, f"strategy|{key}|{period}|{pair}", mode, 400)


BUILDERS = {"home": home, "optimizer": optimizer, "strategy": strategy}


def build(name: str, run, window=None) -> go.Figure:
    kind, *args = name.split("|")
    return BUILDERS[kind](run, args, window)


def time_chart(name: str, run) -> dcc.Graph:
    """A chart that is daily when zoomed out and hourly when zoomed in (see the module docstring)."""
    return dcc.Graph(id={"type": "fx-timechart", "name": name}, figure=T.recolor(build(name, run), T.mode()),
                     config=GRAPH_CONFIG, className="graph")


# ---- Zooming ---------------------------------------------------------------------------------------------
def _stamp(v) -> pd.Timestamp:
    t = pd.Timestamp(v)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def x_window(relayout) -> tuple | None | bool:
    """The x range the reader moved to: (t0, t1), None for everything (a reset), or False if x didn't change."""
    if not relayout:
        return False
    if relayout.get("xaxis.autorange"):
        return None
    if "xaxis.range[0]" in relayout and "xaxis.range[1]" in relayout:
        return _stamp(relayout["xaxis.range[0]"]), _stamp(relayout["xaxis.range[1]"])
    if isinstance(relayout.get("xaxis.range"), list) and len(relayout["xaxis.range"]) == 2:
        return _stamp(relayout["xaxis.range"][0]), _stamp(relayout["xaxis.range"][1])
    return False


def register(app):
    @app.callback(Output({"type": "fx-timechart", "name": MATCH}, "figure"),
                  Input({"type": "fx-timechart", "name": MATCH}, "relayoutData"), Input("theme", "data"),
                  State({"type": "fx-timechart", "name": MATCH}, "id"), State({"type": "fx-timechart", "name": MATCH}, "figure"),
                  State("active", "data"), prevent_initial_call=True)
    def redraw(relayout, mode, gid, figure, active):
        """Zooming switches between daily and hourly; the theme switch recolors in place."""
        mode = T.use(mode)
        if ctx.triggered_id == "theme":
            return T.recolor(figure, mode)
        window = x_window(relayout)
        if window is False:
            return no_update
        now = ((figure or {}).get("layout") or {}).get("meta") or {}
        if grid(window)[0] == "D" and now.get("grid") == "D":
            return no_update  # still daily: plotly has every day already
        run = compute.ensure(active)
        if not run.done:
            return no_update
        return T.recolor(build(gid["name"], run, window), mode)
