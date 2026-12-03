"""Pairs trading: which currencies are cointegrated against the dollar, and how a walk-forward pairs book did with
the chosen thresholds; pairs that trade too often for their costs are flagged."""
import threading

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html

from fxsim import pairs_trading as PT

from .. import compute
from .. import theme as T
from ..components import card, graph, grid, page, simple_table, tiles
from .signals import waiting

ENTRY = [1.0, 1.25, 1.5, 2.0]
STOP = [2.0, 2.5, 3.0, 4.0]
WINDOW = [(240, "10 days"), (480, "20 days"), (960, "40 days"), (1440, "60 days")]
_MEMO: dict = {}
_LOCK = threading.Lock()


def _book(entry, stop, window):
    key = (entry, stop, window)
    with _LOCK:
        if key not in _MEMO:
            rd = compute.research()
            if (entry, stop, window) == (1.25, 2.0, 480):
                _MEMO[key] = rd["pairs"]   # the feature store's own run
            else:
                h = compute.history()
                daily = PT.usd_base({p: s for p, s in h["daily"].items() if "USD" in p})
                hourly = PT.usd_base({p: s for p, s in h["h1"].items() if "USD" in p})
                _MEMO[key] = PT.backtest(hourly, daily, "2008-01-01", pd.Timestamp.now().normalize() - pd.Timedelta(days=1),
                                         PT.PairsSettings(entry_z=entry, stop_z=stop, window_hours=window))
    return _MEMO[key]


def view(entry, stop, window):
    res = _book(entry, stop, window)
    s, trades = res["summary"], res["trades"]
    d = PT.book_returns(res["returns"]).resample("1D").sum()
    d = d[d.ne(0).cumsum() > 0]
    ann, vol = d.mean() * 260, d.std() * np.sqrt(260)
    t = d.mean() / d.std() * np.sqrt(len(d)) if len(d) > 1 else np.nan
    eq = (1 + d).cumprod()
    efig = T.lines(None, [{"name": "Pairs book (growth of 1)", "x": eq.index, "y": eq.values, "color": T.BLUE}],
                   height=300, dec=3, refs=[(1.0, "Start")])
    flagged = int((s["flag"] != "").sum())
    table = simple_table(
        ["Spread (a dollar in A / in B)", "Months in the book", "Trades", "A month", "Hit rate", "Gross %", "Costs %",
         "Net %", "Flag"],
        [[r.pair, f"{r.months_in_book:.0f}", str(r.trades), f"{r.trips_per_month:.1f}",
          "" if np.isnan(r.hit_rate) else f"{100 * r.hit_rate:.0f}%", f"{r.gross_pct:+.2f}", f"{r.costs_pct:.2f}",
          f"{r.net_pct:+.2f}", r.flag] for r in s.itertuples()], right=[1, 2, 3, 4, 5, 6, 7])
    why = trades["reason"].value_counts()
    rfig = go.Figure(go.Bar(x=why.index, y=why.values, marker=dict(color=[T.GAIN if k == "reverted" else T.LOSS
                                                                          if k == "stop" else T.ORANGE for k in why.index]),
                            hovertemplate="%{x}: %{y} trades<extra></extra>"))
    T.style(rfig, height=240, legend=False, hover="closest")
    verdict = ("No significant edge: the book's daily mean is within two standard errors of zero, so it is kept as a "
               "feature (spread pressure) rather than traded." if abs(t) < 2 else
               "The book's daily mean is more than two standard errors from zero at these thresholds.")
    return html.Div([
        tiles([("Return a year", T.pct(100 * ann, signed=True), f"volatility {T.pct(100 * vol)}"),
               ("Sharpe", T.num(ann / vol if vol else np.nan, signed=True), f"t-statistic {t:+.2f}"),
               ("Trades", f"{len(trades):,}", f"{len(res['picks'])} spread-quarters, {res['picks']['pair'].nunique()} spreads"),
               ("Flagged for costs", f"{flagged} of {len(s)}", "over 4 round trips a month or costs over half the gross")],
              min_width=190),
        html.P(verdict, className="note"),
        card("The book", graph(efig), note="Spreads open at the same hour share the capital equally; costs included."),
        grid(card("Each spread", table), card("How trades ended", graph(rfig),
                                              note="Reverted: the take-profit at the mean. Stop: the 2σ (or chosen) "
                                                   "stop. Trailing stop: a gain given back."), min_width=420),
    ])


def scan_view():
    with _LOCK:
        if "scan" not in _MEMO:
            h = compute.history()
            daily = PT.usd_base({p: s for p, s in h["daily"].items() if "USD" in p})
            _MEMO["scan"] = PT.scan(daily, "2010-01-01", pd.Timestamp.now())
    sc = _MEMO["scan"]
    return simple_table(["A", "B", "Days", "Hedge ratio β", "p-value", "Half-life (days)"],
                        [[r.a, r.b, f"{r.days:,}", f"{r.beta:.3f}", f"{r.p:.3f}", f"{r.half_life:.0f}"]
                         for r in sc.head(12).itertuples()])


def layout(run):
    return page(
        "Pairs trading",
        "Every currency priced against the dollar, every two of them tested for cointegration (Engle-Granger), and "
        "the cointegrated ones traded on their spread: in at 1.25σ, out when it reverts to the mean or stopped at "
        "2σ, with a trailing stop on gains. Pairs and hedge ratios are picked each quarter from the previous 12 "
        "months only.",
        html.Div(className="controls", children=[
            html.Label(["Entry", dcc.Dropdown(id="pt-entry", clearable=False, value=1.25,
                                              options=[{"label": f"{v:g}σ", "value": v} for v in ENTRY])], className="control"),
            html.Label(["Stop", dcc.Dropdown(id="pt-stop", clearable=False, value=2.0,
                                             options=[{"label": f"{v:g}σ", "value": v} for v in STOP])], className="control"),
            html.Label(["z-score window", dcc.Dropdown(id="pt-window", clearable=False, value=480,
                                                       options=[{"label": l, "value": v} for v, l in WINDOW])], className="control"),
        ]),
        html.P("A new setting reruns the walk-forward book, about a minute.", className="note"),
        # polls only while the feature store is being built
        dcc.Interval(id="pt-poll", interval=3000, disabled=compute.research(wait=False) is not None),
        dcc.Loading(html.Div(id="pt-out"), type="dot", color="var(--accent)"),
        card("Cointegration over the whole history (2010 on)", html.Div(id="pt-scan"),
             note="Lowest p-value first. A whole-history test looks back with hindsight; the book above only uses "
                  "each quarter's past. HKD is pegged, so it is scanned but never traded."),
    )


def register(app):
    @app.callback(Output("pt-out", "children"), Output("pt-scan", "children"), Output("pt-poll", "disabled"),
                  Input("pt-poll", "n_intervals"), Input("pt-entry", "value"), Input("pt-stop", "value"),
                  Input("pt-window", "value"), State("theme", "data"))
    def show(_, entry, stop, window, mode):
        T.use(mode)
        if compute.research(wait=False) is None:
            w = waiting(compute.research_state())
            return w, None, compute.research_state()["status"] == "error"
        if stop <= entry:
            return html.P("The stop has to be further out than the entry.", className="note"), scan_view(), True
        return view(float(entry), float(stop), int(window)), scan_view(), True
