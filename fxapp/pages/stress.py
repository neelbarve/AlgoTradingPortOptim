"""Stress test: push the market around (jumps, flash crashes, trends, volatility, costs, rates, leverage, a past
crisis replayed) and see the same portfolio trade through it; then every scenario, past and possible, ranked."""
import pandas as pd
import plotly.graph_objects as go
from dash import ALL, Input, Output, State, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate

from fxsim.data import currencies
from fxsim.stress import Shock

from .. import compute
from .. import theme as T
from ..components import card, graph, grid, page, pnl, ret, simple_table, tiles
from ..scenarios import FUTURE, FUTURE_BY_ID, PAST, PAST_BY_ID, shock_of

REVERTS = [(0, "Stays"), (1, "Back within 1 hour"), (3, "Back within 3 hours"), (24, "Back within a day"),
           (24 * 7, "Back within a week"), (24 * 30, "Back within a month")]
VOL_FOR = [(24 * 7, "for a week"), (24 * 14, "for two weeks"), (24 * 30, "for a month"), (24 * 90, "for three months"),
           (0, "to the end")]
CALM = dict(revert=0, follow=0, vol=1.0, volfor=24 * 30, cost=1.0, replay="none")


def _ccys(run) -> list[str]:
    found = {c for p in run.result["pairs"] for c in currencies(p)}
    return [c for c in T.CCY_ORDER if c in found] + sorted(found - set(T.CCY_ORDER))


def _slider(id, lo, hi, step, value, marks):
    return dcc.Slider(id=id, min=lo, max=hi, step=step, value=value, marks=marks, updatemode="mouseup",
                      tooltip={"placement": "bottom", "always_visible": False})


def _label(text, *children):
    return html.Label([html.Span(text, className="stress-label"), *children], className="stress-control")


def _sim_dates(run):
    return [pd.Timestamp(d) for d in run.result["ranges"]["sim"]]


def _default_at(run) -> str:
    a, b = _sim_dates(run)
    return f"{(a + (b - a) / 3):%Y-%m-%d}"


def _shock(run, at, jumps, rates, revert, follow, vol, volfor, cost, lev, replay) -> Shock:
    ccys = _ccys(run)
    return Shock(at=at, jumps=tuple((c, float(v)) for c, v in zip(ccys, jumps) if v),
                 revert_hours=int(revert or 0), follow=float(follow or 0) / 100, vol_mult=float(vol or 1),
                 hours=int(volfor or 0), rate_shift=tuple((c, float(v)) for c, v in zip(ccys, rates) if v),
                 cost_mult=float(cost or 1),
                 leverage_cap=None if lev is None or float(lev) == float(run.settings["leverage_cap"]) else float(lev),
                 replay=PAST_BY_ID[replay][3:5] if replay in PAST_BY_ID else None)


def _moves(sid) -> str:
    """The two biggest swings of a past stretch in the candle files: how far each pair got from where it started,
    and where it ended (a crash that recovered within the stretch nets to little)."""
    _, _, _, a, b, _ = PAST_BY_ID[sid]
    out = []
    for p, f in compute.market()["frames"].items():
        c = f["close"].loc[pd.Timestamp(a, tz="UTC"):pd.Timestamp(b, tz="UTC") + pd.Timedelta(days=1)]
        if len(c) > 1:
            lo, hi = float(c.min() / c.iloc[0] - 1) * 100, float(c.max() / c.iloc[0] - 1) * 100
            out.append((lo if -lo > hi else hi, float(c.iloc[-1] / c.iloc[0] - 1) * 100, T.pair_name(p)))
    out.sort(key=lambda x: -abs(x[0]))
    return html.Span([html.Span(f"{n} {far:+.1f}% at most, ends {end:+.1f}%", style={"display": "block"})
                      for far, end, n in out[:2]])


# ---- The result of one shock ----------------------------------------------------------------------------------
def result_view(run, shock: Shock):
    base, sim = run.result["sim"], compute.stress(run, shock)
    at = shock.at
    m0, m1 = compute.stress_measures(run, base, at), compute.stress_measures(run, sim, at)
    e0 = base["hourly"]["equity"].resample("1D").last().dropna()
    e1 = sim["hourly"]["equity"].resample("1D").last().dropna()
    cap = float(run.settings["capital"])
    e1 = e1.reindex(e0.index).ffill()
    fig = T.lines(None, [
        {"name": "Actual run", "x": e0.index, "y": e0.values, "color": T.MUTED, "width": 1.5, "dash": "dash"},
        {"name": "Under the stress", "x": e1.index, "y": e1.values, "color": T.BLUE, "width": 2.2},
    ], height=360, yprefix="$", refs=[(cap, f"Start {T.money(cap, 0)}")], legend=True)
    # the gap between the two, green where the stressed run is ahead and red where it is behind
    for color, side in ((T.GAIN, e1.where(e1 >= e0, e0)), (T.LOSS, e1.where(e1 <= e0, e0))):
        fig.add_scatter(x=list(e0.index) + list(e0.index[::-1]), y=list(side.values) + list(e0.values[::-1]),
                        fill="toself", fillcolor=T._rgba(color, 0.2), line=dict(width=0), hoverinfo="skip",
                        showlegend=False)
    t = sim.get("shock_bar")
    if t is not None and not shock.is_none():
        fig.add_vline(x=t, line=dict(color=T.ORANGE, width=2, dash="dot"))
        fig.add_annotation(x=t, y=1, yref="paper", text="shock", showarrow=False, xanchor="left", yanchor="top",
                           font=dict(color=T.ORANGE, size=12))
        if shock.vol_mult != 1:
            end = e0.index[-1] if not shock.hours else t + pd.Timedelta(hours=shock.hours)
            fig.add_vrect(x0=t, x1=min(end, e0.index[-1]), fillcolor=T._rgba(T.ORANGE, 0.08), line_width=0)
    d0 = base["hourly"]["drawdown"].resample("1D").min().dropna() * 100
    d1 = sim["hourly"]["drawdown"].resample("1D").min().dropna() * 100
    dd_fig = T.lines(None, [{"name": "Actual run", "x": d0.index, "y": d0.values, "color": T.MUTED, "dash": "dash", "width": 1.2},
                            {"name": "Under the stress", "x": d1.index, "y": d1.values, "color": T.LOSS, "area": True}],
                     height=220, ysuffix="%", dec=1, legend=True)
    # The prices the strategies traded: as they were, and as shocked.
    held = sorted({a.pair for a in run.result["assets"] if a.qualifies}, key=T.pair_sort_key) or list(run.result["pairs"])
    closes = sim.get("closes")
    frames = compute.market()["frames"]
    price_cards = []
    for p in held:
        c0 = frames[p]["close"].loc[e0.index[0]:].resample("1D").last().dropna()
        series = [{"name": "Actual", "x": c0.index, "y": c0.values, "color": T.MUTED, "dash": "dash", "width": 1.2}]
        if closes is not None:
            c1 = closes[p].resample("1D").last().dropna()
            series.append({"name": "Shocked", "x": c1.index, "y": c1.values, "color": T.pair_color(p), "width": 2})
        price_cards.append(card(f"{T.pair_name(p)} price", graph(T.lines(None, series, height=220, dec=3, legend=True))))
    p0, p1 = base["pair_pnl"].iloc[-1], sim["pair_pnl"].iloc[-1]
    pairs = [p for p in p0.index if abs(p0[p]) > 0.5 or abs(p1[p]) > 0.5] or list(p0.index)
    pair_fig = T.bars([T.pair_name(p) for p in pairs], [
        {"name": "Actual run", "y": [round(float(p0[p]), 2) for p in pairs], "color": T.MUTED},
        {"name": "Under the stress", "y": [round(float(p1[p]), 2) for p in pairs], "color": T.BLUE, "signed": True}],
        height=220, yprefix="$")
    diff = m1["final"] - m0["final"]
    hit = t if t is not None else pd.Timestamp(at, tz="UTC") if at else base["positions"].index[0]
    return html.Div(className="page", children=[
        tiles([
            ("Final equity", T.money(m1["final"]), ["actual ", T.money(m0["final"]), " · ", pnl(diff)]),
            ("Total return", ret(m1["ret"]), ["actual ", ret(m0["ret"])]),
            ("Max drawdown", T.pct(m1["mdd"]), f"actual {T.pct(m0['mdd'])}"),
            ("Worst day", ret(m1["worst_day"]), f"{m1['worst_date']:%d %b %Y} · actual {T.pct(m0['worst_day'], signed=True)}"),
            ("First day of the shock", ret(m1["first_day"]), f"actual {T.pct(m0['first_day'], signed=True)}"),
            ("Lowest equity", T.money(m1["low"]), f"actual {T.money(m0['low'])}"),
        ], min_width=170),
        card("Equity: actual and under the stress", graph(fig),
             extra="Shaded: the gap between the two" + (" · orange band: higher volatility" if shock.vol_mult != 1 else ""),
             note="The strategies trade the shocked prices with their frozen parameters, so their signals, stops and "
                  "exits react to the shock; the portfolio sizes them with the same estimates as the actual run."),
        grid(card("Positions when the shock hits", graph(positions_at(base["positions"], hit)),
                  extra="% of equity, as held going into the shock",
                  note="Each pair's position as the actual run held it just before the shock, long or short; what is not "
                       "invested shows when the book holds less than its equity."),
             card("Drawdown", graph(dd_fig)), card("Net P&L by pair", graph(pair_fig)), *price_cards, min_width=380),
    ])


def positions_at(positions: pd.DataFrame, t) -> go.Figure:
    """A still ring of the book at one moment: each pair's position (% of equity, long or short) on the last bar before
    t, and what was not invested."""
    before = positions[positions.index < pd.Timestamp(t)]
    row = (before.iloc[-1] if len(before) else positions.iloc[0]) * 100
    held = {p: float(v) for p, v in row.items() if abs(v) > 0.5}
    gross = sum(abs(v) for v in held.values())
    labels = [f"{T.pair_name(p)} {'long' if v > 0 else 'short'}" for p, v in held.items()]
    values = [abs(v) for v in held.values()]
    colors = [T.pair_color(p) for p in held]
    if gross < 100:
        labels, values, colors = labels + ["Not invested"], values + [100 - gross], colors + [T.GRID]
    when = (before.index[-1] if len(before) else positions.index[0])
    fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.58, sort=False, texttemplate="%{value:.0f}%",
                           marker=dict(colors=colors, line=dict(color=T.SURFACE, width=2)), textfont=dict(size=11),
                           title=dict(text=f"{when:%d %b %Y %H:%M} UTC<br>{gross:.0f}% of equity<br>in positions",
                                      font=dict(color=T.INK2, size=12)),
                           hovertemplate="%{label}: %{value:.0f}% of equity<extra></extra>"))
    T.style(fig, height=300, legend=True, hover="closest")
    fig.update_layout(legend=dict(orientation="v", x=1.02, y=0.5, yanchor="middle"))
    return fig


# ---- Every scenario -------------------------------------------------------------------------------------------
def scenario_view(run, at: str, job: dict):
    base = compute.stress_measures(run, run.result["sim"], at)
    rows = job["rows"]
    if job["done"] < job["total"]:
        status = html.P(f"Testing the scenarios: {job['done']} of {job['total']} done (about two seconds each)…",
                        className="lead")
    else:
        status = html.P(f"All {job['total']} scenarios tested, each hitting the portfolio on {at}.", className="lead")
    titles = {x[0]: f"{x[1]} · {x[2]}" for x in PAST} | {x[0]: x[1] for x in FUTURE}
    done = [(sid, rows[sid]["final"] - base["final"]) for sid in titles if sid in rows]
    done.sort(key=lambda x: x[1])
    rank = go.Figure(go.Bar(x=[round(v, 2) for _, v in done], y=[titles[s] for s, _ in done], orientation="h",
                            marker=dict(color=[T.GAIN if v >= 0 else T.LOSS for _, v in done]),
                            hovertemplate="%{y}<br>%{x:$,.0f} against the actual run<extra></extra>"))
    T.style(rank, height=max(260, 24 * len(done) + 60), legend=False, hover="closest")
    rank.update_layout(xaxis=dict(tickprefix="$", tickformat=",.0f", zeroline=True, zerolinecolor=T.AXIS),
                       yaxis=dict(autorange="reversed", automargin=True))

    def try_button(sid):
        return html.Button("Try it", id={"type": "st-try", "sid": sid}, className="button small", n_clicks=0)

    def cells(sid):
        x = rows.get(sid)
        if x is None:
            return ["…", "…", "…", "…"]
        return [pnl(x["final"] - base["final"]), T.pct(x["mdd"]), T.pct(x["worst_day"], signed=True), try_button(sid)]

    sim_eq = run.result["sim"]["hourly"]["equity"]

    def actually(a, b):
        w = sim_eq.loc[pd.Timestamp(a, tz="UTC"):pd.Timestamp(b, tz="UTC") + pd.Timedelta(days=1)]
        return ret((w.iloc[-1] / w.iloc[0] - 1) * 100) if len(w) > 1 else "before the simulation"

    past = simple_table(["Year", "What happened", "Biggest moves in the data", "Our portfolio then",
                         "Replayed: final equity vs actual", "Max drawdown", "Worst day", ""],
                        [[str(y), html.Span([html.B(t), html.Br(), html.Span(f"{a} to {b} · {why}", className="note")]),
                          _moves(sid), actually(a, b), *cells(sid)] for sid, y, t, a, b, why in PAST], right=[3, 4, 5, 6])
    future = simple_table(["What could happen", "Final equity vs actual", "Max drawdown", "Worst day", ""],
                          [[html.Span([html.B(t), html.Br(), html.Span(why, className="note")]), *cells(sid)]
                           for sid, t, why, _ in FUTURE], right=[1, 2, 3])
    return html.Div(className="page", children=[
        status,
        card("Every scenario, worst to best", graph(rank) if done else html.P("The first results appear in a few seconds.",
                                                                              className="note"),
             extra=f"Final equity against the actual run's {T.money(base['final'])}",
             note="Green: the portfolio ends ahead of the actual run; red: behind."),
        card("What happened, year by year", past,
             note="Each stretch is replayed from the date above: its real hourly moves, taken from the candle files, play "
                  "out on top of the prices from then on. \"Our portfolio then\" is what the actual run made over that "
                  "stretch, when it falls in the simulation period."),
        card("What could happen", future,
             note="The sizes are assumptions, not forecasts; some are modelled on episodes from before the data begins "
                  "(2008, 2015, 2016). Try one to see it and change any of its settings."),
    ])


# ---- The page -------------------------------------------------------------------------------------------------
def layout(run):
    s = run.settings
    ccys = _ccys(run)
    a, b = _sim_dates(run)
    at = _default_at(run)
    lev = float(s["leverage_cap"])
    pct_marks = {v: f"{v:+d}%" if v else "0" for v in (-20, -10, 0, 10, 20)}
    presets = ([{"label": "None: set your own", "value": "none"}]
               + [{"label": f"{y} · {t}", "value": sid} for sid, y, t, *_ in PAST]
               + [{"label": f"Could happen · {t}", "value": sid} for sid, t, *_ in FUTURE])
    months = pd.date_range(a, b, freq="MS")
    controls = card(
        "Set up the shock",
        html.Div(className="controls", children=[
            html.Label(["Start from a scenario", dcc.Dropdown(id="st-preset", options=presets, value="none", clearable=False)],
                       className="control"),
            html.Label(["The shock hits on", dcc.DatePickerSingle(id="st-at", date=at, min_date_allowed=a, max_date_allowed=b,
                                                                  display_format="D MMM YYYY")], className="control"),
            html.Button("Back to no shock", id="st-reset", className="button", n_clicks=0),
        ]),
        html.Div(className="stress-grid", children=[
            html.Fieldset([html.Legend("A currency jumps"),
                           html.P("Against a basket of the others: + strengthens, − weakens. USD +5% moves every pair "
                                  "5% toward the dollar.", className="note"),
                           *[_label(c, _slider({"type": "st-jump", "ccy": c}, -25, 25, 0.5, 0, pct_marks)) for c in ccys],
                           _label("The jump", dcc.Dropdown(id="st-revert", options=[{"label": l, "value": v} for v, l in REVERTS],
                                                           value=0, clearable=False)),
                           _label("Then, for three months, the move keeps going by this share of the jump each month "
                                  "(below 0: it fades)",
                                  _slider("st-follow", -50, 100, 5, 0, {-50: "−50%", 0: "0", 50: "50%", 100: "100%"}))],
                          className="group stress-group"),
            html.Fieldset([html.Legend("Market conditions"),
                           _label("Every move this many times larger",
                                  _slider("st-vol", 0.25, 5, 0.25, 1, {0.5: "½×", 1: "1×", 2: "2×", 3: "3×", 4: "4×", 5: "5×"})),
                           _label("Slippage and transaction costs times",
                                  _slider("st-cost", 1, 20, 0.5, 1, {1: "1×", 5: "5×", 10: "10×", 15: "15×", 20: "20×"})),
                           _label("Both of these, from the shock", dcc.Dropdown(id="st-volfor", value=24 * 30, clearable=False,
                                                                                options=[{"label": l, "value": v} for v, l in VOL_FOR])),
                           _label(f"Leverage cap (your setting: {lev:g}×)",
                                  _slider("st-lev", 0.5, 10, 0.5, lev, {1: "1×", 2: "2×", 4: "4×", 6: "6×", 8: "8×", 10: "10×"})),
                           _label("Replay a past stretch from the shock date",
                                  dcc.Dropdown(id="st-replay", value="none", clearable=False,
                                               options=[{"label": "None", "value": "none"}]
                                                       + [{"label": f"{y} · {t} ({x0} to {x1})", "value": sid}
                                                          for sid, y, t, x0, x1, _ in PAST]))],
                          className="group stress-group"),
            html.Fieldset([html.Legend("Interest rates"),
                           html.P("Percentage points added to each policy rate from the shock on; it changes carry, "
                                  "the interest on idle cash and the carry strategy's signals.", className="note"),
                           *[_label(c, _slider({"type": "st-rate", "ccy": c}, -3, 3, 0.25, 0,
                                               {-3: "−3", -2: "−2", -1: "−1", 0: "0", 1: "+1", 2: "+2", 3: "+3"}))
                             for c in ccys]],
                          className="group stress-group"),
        ]),
        note="Each change runs the portfolio again on the shocked market (about two seconds).",
    )
    return page(
        "Stress test",
        "Make the market do the unexpected and watch the same portfolio trade through it: a currency jumps or crashes "
        "and comes back, a trend runs away, volatility explodes or dies, costs blow out, rates move, leverage goes up, "
        "or a past crisis plays out again. Below, every scenario, past and possible, is ranked by what it does to the "
        "portfolio.",
        html.Div([controls, dcc.Loading(html.Div(id="st-out", children=result_view(run, Shock(at=at))), type="dot",
                                        color="var(--accent)", parent_className="stress-results")],
                 className="stress-layout"),
        html.H2("Scenarios: what happened, and what could"),
        html.Div(className="controls", children=[
            html.Label(["Hit the portfolio on", dcc.Dropdown(id="st-sc-at", clearable=False, value=f"{months[len(months) // 3]:%Y-%m-%d}",
                                                             options=[{"label": f"{m:%d %b %Y}", "value": f"{m:%Y-%m-%d}"}
                                                                      for m in months])], className="control")]),
        html.Div(id="st-scenarios"),
        dcc.Interval(id="st-poll", interval=2000, disabled=False),
    )


def register(app):
    controls = [Output("st-preset", "value"), Output("st-at", "date"),
                Output({"type": "st-jump", "ccy": ALL}, "value"), Output({"type": "st-rate", "ccy": ALL}, "value"),
                Output("st-revert", "value"), Output("st-follow", "value"), Output("st-vol", "value"),
                Output("st-volfor", "value"), Output("st-cost", "value"), Output("st-lev", "value"),
                Output("st-replay", "value")]

    @app.callback(*controls, Input("st-preset", "value"), Input("st-reset", "n_clicks"),
                  Input({"type": "st-try", "sid": ALL}, "n_clicks"), State("st-sc-at", "value"), State("st-at", "date"),
                  State("active", "data"), prevent_initial_call=True)
    def load_preset(preset, _reset, tries, sc_at, at, active):
        """A scenario (from the list or a Try button) sets every control; the reset clears them."""
        run = compute.ensure(active)
        if not run.done:
            raise PreventUpdate
        trig = ctx.triggered_id
        if isinstance(trig, dict):          # a Try button: only a real click, not the table being redrawn
            if not ctx.triggered[0]["value"]:
                raise PreventUpdate
            preset, at = trig["sid"], sc_at
        elif trig == "st-reset":
            preset = "none"
        ccys = _ccys(run)
        lev = float(run.settings["leverage_cap"])
        v = dict(CALM, jumps={}, rates={}, lev=lev)
        if preset in PAST_BY_ID:
            v["replay"] = preset
        elif preset in FUTURE_BY_ID:
            sh = shock_of(preset, at)
            v.update(jumps=dict(sh.jumps), rates=dict(sh.rate_shift), revert=sh.revert_hours, follow=sh.follow * 100,
                     vol=sh.vol_mult, volfor=sh.hours, cost=sh.cost_mult,
                     lev=sh.leverage_cap if sh.leverage_cap is not None else lev)
        return (preset, at, [v["jumps"].get(c, 0) for c in ccys], [v["rates"].get(c, 0) for c in ccys], v["revert"],
                v["follow"], v["vol"], v["volfor"], v["cost"], v["lev"], v["replay"])

    @app.callback(Output("st-out", "children"), Input("st-at", "date"),
                  Input({"type": "st-jump", "ccy": ALL}, "value"), Input({"type": "st-rate", "ccy": ALL}, "value"),
                  Input("st-revert", "value"), Input("st-follow", "value"), Input("st-vol", "value"),
                  Input("st-volfor", "value"), Input("st-cost", "value"), Input("st-lev", "value"),
                  Input("st-replay", "value"), State("active", "data"), State("theme", "data"), prevent_initial_call=True)
    def run_shock(at, jumps, rates, revert, follow, vol, volfor, cost, lev, replay, active, mode):
        run = compute.ensure(active)
        if not run.done or not at:
            return no_update
        T.use(mode)
        return result_view(run, _shock(run, str(at)[:10], jumps, rates, revert, follow, vol, volfor, cost, lev, replay))

    @app.callback(Output("st-scenarios", "children"), Output("st-poll", "disabled"), Input("st-sc-at", "value"),
                  Input("st-poll", "n_intervals"), State("active", "data"), State("theme", "data"))
    def show_scenarios(at, _tick, active, mode):
        run = compute.ensure(active)
        if not run.done or not at:
            return no_update, True
        T.use(mode)
        job = compute.scenario_results(run, at)
        finished = job["done"] >= job["total"]
        if ctx.triggered_id == "st-poll" and job.get("shown") == (at, job["done"]):
            return no_update, finished         # nothing new since the last draw
        job["shown"] = (at, job["done"])
        return scenario_view(run, at, job), finished
