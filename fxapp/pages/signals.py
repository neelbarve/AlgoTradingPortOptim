"""Signals: every data source joined into one feature store, the integrated model built on it, and its parts:
volume-implied volatility with VIX, and inflation with the CPI release calendar."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html

from fxsim.features import FEATURES

from .. import compute
from .. import theme as T
from ..components import card, graph, grid, page, simple_table, tiles

LABELS = {"mom_1": "Momentum, 1 day", "mom_5": "Momentum, 5 days", "mom_20": "Momentum, 20 days",
          "mom_60": "Momentum, 60 days", "mom_250": "Momentum, 1 year", "rev_z": "Reversal (60-day z)",
          "carry": "Carry (rate gap)", "infl_diff": "Inflation gap", "cpi_surprise": "CPI surprise (fading)",
          "vix": "VIX level", "vix_chg5": "VIX 5-day change", "viv_ratio": "Volume-implied / realized vol",
          "viv_pct": "Volume-implied vol rank", "coint_pressure": "Cointegration pressure", "news_tone": "News tone",
          "news_mentions": "News mentions"}


def waiting(state: dict):
    if state["status"] == "error":
        return html.P(f"The feature store couldn't be built: {state['error']}", className="note")
    return html.Section(className="card progress", children=[
        html.H2("Building the feature store"),
        html.P(f"{state['message'] or 'Starting'}. About two minutes the first time each day, then kept."),
        html.Div(html.Div(className="bar-fill"), className="bar")])


def sources_table(rd: dict):
    h = compute.history()
    first = lambda s: f"{s.index[0]:%Y-%m}" if s is not None and len(s) else "–"   # noqa: E731
    macro, extra = rd["macro"], rd["extra"]
    rows = [
        ["Hourly candles (5 pairs)", "the strategies, portfolio, GARCH book", "2020-07 to 2025-06"],
        ["5-minute candles, " + ", ".join(T.pair_name(p) for p in h["daily"]), "long history, realized volatility, "
         "15/30-minute GARCH bars, cointegration, the model's prices", f"{min(s.index[0] for s in h['daily'].values()):%Y-%m} on"],
        ["Policy rates (BIS, ECB)", "carry, cash interest, the carry feature", "2000 on"],
        ["CPI, 10 economies (IMF, FRED) and US release dates (FRED, ALFRED)", "inflation gap, CPI surprise, the CPI "
         "rebalance check", f"{macro['cpi'].index[0]:%Y-%m} on" if not macro["cpi"].empty else "not fetched"],
        ["VIX (FRED, Yahoo)", "risk appetite features", first(extra["vix"]) + " on"],
        ["EVZ, euro implied volatility (FRED)", "checks the volume-implied volatility", first(extra["evz"]) + " on"],
        ["CME futures volume (Yahoo)", "volume-implied volatility, its regime filter", ", ".join(
            f"{T.pair_name(p)} {first(v)}" for p, v in extra["volume"].items())],
        ["USD/CNY daily (FRED), USD/CNH hourly (Yahoo)", "the renminbi in the cointegration scan", "1981 on; 2024 on"],
        ["News: 8 RSS feeds and GDELT (News page)", "keywords, currency mentions and tone features", "since the engine started"],
    ]
    return simple_table(["Source", "Used for", "Span"], rows, right=[])


def view(rd: dict):
    ev, model = rd["evaluation"], rd["model"]
    P = model["predictions"]
    last = P[P["day"] == P["day"].max()]
    coefs = model["coefs"].iloc[-1].drop("year").drop("intercept").dropna()
    coefs = coefs.reindex(coefs.abs().sort_values().index)
    cfig = go.Figure(go.Bar(x=coefs.values, y=[LABELS.get(k, k) for k in coefs.index], orientation="h",
                            marker=dict(color=[T.GAIN if v > 0 else T.LOSS for v in coefs.values]),
                            hovertemplate="%{y}: %{x:+.3f}<extra></extra>"))
    T.style(cfig, height=420, legend=False, hover="closest")
    by = ev["by_year"]
    yfig = go.Figure()
    yfig.add_bar(x=by.index.astype(str), y=100 * by["hit_rate"], name="Hit rate where it had a view",
                 marker=dict(color=[T.GAIN if v > 0.5 else T.LOSS for v in by["hit_rate"]]),
                 hovertemplate="%{x}: %{y:.1f}% right<extra></extra>")
    yfig.add_hline(y=50, line=dict(color=T.INK2, dash="dot"))
    T.style(yfig, height=260, ysuffix="%", legend=False, hover="closest")
    yfig.update_yaxes(range=[40, 60])
    today = simple_table(["Pair", "Probability of a rise", "Bias"],
                         [[T.pair_name(r.pair), f"{100 * r.prob_up:.1f}%",
                           {1: "bullish", -1: "bearish", 0: "no view"}[int(r.bias)]] for r in last.itertuples()])

    vol = rd["volatility"]
    e = vol["pairs"]["EURUSD"][["viv", "har", "realized_next"]].join(
        rd["extra"]["evz"].rename("evz") if rd["extra"]["evz"] is not None else pd.Series(dtype=float, name="evz"), how="left")
    e = e.loc["2019":].dropna(subset=["viv"])
    vfig = T.lines(None, [{"name": "Volume-implied (forecast)", "x": e.index, "y": e["viv"].values, "color": T.BLUE},
                          {"name": "Realized over the next 20 days", "x": e.index, "y": e["realized_next"].values,
                           "color": T.MUTED, "width": 1.2},
                          {"name": "EVZ (option-implied)", "x": e.index, "y": e["evz"].values, "color": T.ORANGE, "width": 1.2}],
                   height=320, ysuffix="%", dec=1, legend=True)
    fit = vol["fit"]
    fit_t = simple_table(["Pair", "Days", "Futures volume", "R² without volume", "R² with volume", "Correlation with EVZ"],
                         [[T.pair_name(r.pair), f"{r.days:,}", "yes" if r.uses_volume else "no", f"{r.r2_har:.3f}",
                           f"{r.r2_viv:.3f}", "" if np.isnan(r.corr_evz) else f"{r.corr_evz:.2f}"] for r in fit.itertuples()])

    cpi = rd["macro"]["cpi"]
    yoy = 100 * (cpi / cpi.shift(12) - 1)
    yoy = yoy.loc["2015":]
    ifig = T.lines(None, [{"name": c, "x": yoy.index, "y": yoy[c].values, "color": T.ccy_color(c) if c in T.CCY_ORDER else
                           T.SERIES[(i + 3) % len(T.SERIES)], "width": 2.2 if c == "USD" else 1.3}
                          for i, c in enumerate(yoy.columns)], height=320, ysuffix="%", dec=1, legend=True)
    rel = rd["macro"]["us_releases"]
    nxt = rel[rel["time_utc"] > pd.Timestamp.now(tz="UTC")].head(1)
    return html.Div([
        tiles([("Right where it had a view", f"{100 * ev['hit_rate']:.1f}%", "out of sample, 2008 on"),
               ("Days with a view", f"{100 * ev['share_with_view']:.0f}%", f"probability beyond 50% ± {100 * model['margin']:.0f}"),
               ("Sharpe after costs", T.num(ev["sharpe"], signed=True), "holding each pair on its bias for the day"),
               ("t-statistic", T.num(ev["t_stat"], signed=True), "of the daily return after costs"),
               ("Next US CPI", f"{nxt['time_utc'].iloc[0]:%d %b %Y %H:%M} UTC" if len(nxt) else "–", "a rebalance check fires then")],
              min_width=180),
        grid(card("Today's view", today, note="What the day-open strategy and the model filter read for the coming day."),
             card("Where the data comes from", sources_table(rd)), min_width=420),
        grid(card("What the model weighs (latest fit)", graph(cfig),
                  note="Coefficients on standardized features: green pushes towards a rise of the pair, red against."),
             card("How often it was right, by year", graph(yfig),
                  note="Each year predicted by a model fitted only on the years before."), min_width=460),
        card("Volume-implied volatility: EUR/USD", graph(vfig), fit_t,
             note="A HAR forecast of the next 20 days' realized volatility from the last day, week and month, plus CME "
                  "futures volume against its 60-day median. Volume helps where the R² rises; VIX did not and is a "
                  "separate feature. EVZ is the option market's own forecast."),
        card("Inflation by economy (year on year)", graph(ifig),
             note="Each month's number enters the features only from its release: exact for the US (8:30 New York), "
                  "a typical lag for the others."),
    ])


def layout(run):
    return page(
        "Signals",
        "Every source in one feature store, read the same way by every model and strategy: prices from 2000, rates, "
        "inflation and its surprises, VIX, futures volume, the cointegrated spreads and the news. A walk-forward "
        "model turns it into a daily bias per pair.",
        dcc.Interval(id="sig-poll", interval=3000, disabled=compute.research(wait=False) is not None),
        html.Div(id="sig-out"),
    )


def register(app):
    @app.callback(Output("sig-out", "children"), Output("sig-poll", "disabled"), Input("sig-poll", "n_intervals"),
                  State("theme", "data"))
    def show(_, mode):
        T.use(mode)
        rd = compute.research(wait=False)
        if rd is None:
            return waiting(compute.research_state()), compute.research_state()["status"] == "error"
        return view(rd), True
