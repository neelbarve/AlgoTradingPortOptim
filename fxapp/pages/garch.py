"""GARCH book: a second, time-series way to trade the same pairs. AR(1)-GARCH(p,q) per pair, the order picked by BIC,
mean-variance weights, a daily rebalance check with a no-trade band, and the usual trailing stop (fxsim.garch)."""
import numpy as np
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html, no_update
from plotly.subplots import make_subplots

from fxsim.improve import IMPROVEMENTS

from .. import compute
from .. import theme as T
from ..components import card, graph, grid, page, pnl, ret, simple_table, tiles
from .portfolio import returns_vs_costs

BANDS = [(b, f"{b:.0%} of equity" if b else "none: trade every day") for b in compute.GARCH_BANDS]
VOLS = [(0.003, "0.3% a day (about 5% a year)"), (0.006, "0.6% a day (about 9.5% a year)"),
        (0.01, "1% a day (about 16% a year)")]
BARS = [(0.25, "15 minutes"), (0.5, "30 minutes"), (1, "1 hour"), (2, "2 hours"), (4, "4 hours")]
BAR_NAME = dict(BARS)
GARCH_IMPROVEMENTS = ("band", "garch_t", "garch_refit", "garch_dcc", "garch_shrink", "garch_hybrid", "rollover")


def _bic_grid(fitted) -> go.Figure:
    """Each pair's BIC over p and q, less its best: 0 is the order kept, darker is worse."""
    models = fitted["models"]
    pairs = list(models)
    fig = make_subplots(rows=1, cols=len(pairs), subplot_titles=[T.pair_name(p) for p in pairs], horizontal_spacing=0.03)
    for c, pr in enumerate(pairs, 1):
        m = models[pr]
        z = np.full((3, 3), np.nan)
        for row in m["table"]:
            z[row["p"] - 1, row["q"] - 1] = row["bic"] - m["bic"]
        text = [[("kept" if v == 0 else f"+{v:.0f}") for v in r] for r in z]
        fig.add_heatmap(z=z, x=["q=1", "q=2", "q=3"], y=["p=1", "p=2", "p=3"], text=text, texttemplate="%{text}",
                        colorscale=[[0, T.GAIN], [0.15, T.GRID], [1, T.MUTED]], zmin=0, zmax=max(30.0, float(np.nanmax(z))),
                        showscale=False, row=1, col=c, hovertemplate="GARCH(%{y}, %{x})<br>BIC %{z:+.1f} against the best<extra></extra>")
    T.style(fig, height=220, legend=False, hover="closest")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(margin=dict(t=40))
    for a in fig.layout.annotations:
        a.font = dict(color=T.INK2, size=12)
    return fig


def book_view(run, band, target_vol, bar_hours):
    book = compute.garch_book(run, band, target_vol, bar_hours)
    mine, base = compute.book_measures(run, book), compute.book_measures(run, run.result["sim"])
    checks = book["checks"]
    traded = int(checks["traded"].sum())
    pairs = list(book["models"])
    cap = float(run.settings["capital"])

    e1 = book["hourly"]["equity"].resample("1D").last().dropna()
    e0 = run.result["sim"]["hourly"]["equity"].resample("1D").last().dropna()
    eq = T.lines(None, [{"name": "Strategy portfolio", "x": e0.index, "y": e0.values, "color": T.MUTED, "dash": "dash", "width": 1.5},
                        {"name": "GARCH book", "x": e1.index, "y": e1.values, "color": T.BLUE, "width": 2.2}],
                 height=340, yprefix="$", refs=[(cap, f"Start {T.money(cap, 0)}")], legend=True)

    w = checks.set_index("time")
    weights = T.lines(None, [{"name": T.pair_name(p), "x": w.index, "y": w[f"w_{p}"].values, "color": T.pair_color(p), "step": True}
                             for p in pairs], height=280, ysuffix="×", dec=2, legend=True)
    done = w[w["traded"]]
    weights.add_scatter(x=done.index, y=[0] * len(done), mode="markers", name="Rebalanced",
                        marker=dict(symbol="line-ns-open", size=8, color=T.ORANGE), hovertemplate="rebalanced %{x|%d %b %Y}<extra></extra>")
    vols = T.lines(None, [{"name": T.pair_name(p), "x": w.index, "y": (w[f"vol_{p}"] * 100).values, "color": T.pair_color(p)}
                          for p in pairs], height=260, ysuffix="%", dec=2, legend=True)

    # Every band on the same fit: what the band saves in costs and what it does to the result.
    rows = [(b, compute.book_measures(run, compute.garch_book(run, b, target_vol, bar_hours)),
             int(compute.garch_book(run, b, target_vol, bar_hours)["checks"]["traded"].sum())) for b in compute.GARCH_BANDS]
    labels = [f"{b:.0%}" for b, _, _ in rows]
    sweep = make_subplots(specs=[[{"secondary_y": True}]])
    sweep.add_bar(x=labels, y=[m["final"] - cap for _, m, _ in rows], name="Net gain", marker=dict(
        color=[T.GAIN if m["final"] >= cap else T.LOSS for _, m, _ in rows],
        line=dict(color=[T.ORANGE if b == band else "rgba(0,0,0,0)" for b, _, _ in rows], width=3)),
        hovertemplate="band %{x}: %{y:$,.0f} net<extra></extra>")
    sweep.add_bar(x=labels, y=[-m["costs"] for _, m, _ in rows], name="Transaction costs", marker=dict(color=T.LOSS, opacity=0.55),
                  hovertemplate="band %{x}: %{y:$,.0f} in costs<extra></extra>")
    sweep.add_scatter(x=labels, y=[n for _, _, n in rows], name="Days rebalanced", mode="lines+markers", secondary_y=True,
                      line=dict(color=T.INK2, width=1.5), hovertemplate="band %{x}: rebalanced on %{y} days<extra></extra>")
    T.style(sweep, height=300, yprefix="$", hover="closest")
    sweep.update_layout(barmode="relative")
    sweep.update_xaxes(title=dict(text="No-trade band (sum of weight changes, × equity)"))
    sweep.update_yaxes(title=dict(text="Days rebalanced"), secondary_y=True, showgrid=False, tickprefix="")

    models = book["models"]
    table = simple_table(
        ["Pair", "Order kept", "BIC", "Mean μ (bp a bar)", "AR φ", "ω", "α (shocks)", "β (variance)", "Persistence"],
        [[T.pair_name(p), f"GARCH({m['p']},{m['q']})", f"{m['bic']:,.1f}", f"{m['mu']:+.3f}", f"{m['phi']:+.4f}",
          f"{m['omega']:.4f}", ", ".join(f"{a:.3f}" for a in m["alpha"]), ", ".join(f"{b:.3f}" for b in m["beta"]),
          f"{m['alpha'].sum() + m['beta'].sum():.4f}"] for p, m in models.items()])
    corr = book["corr"]
    corr_fig = go.Figure(go.Heatmap(z=corr.to_numpy(), x=[T.pair_name(p) for p in corr.columns], y=[T.pair_name(p) for p in corr.index],
                                    text=np.round(corr.to_numpy(), 2), texttemplate="%{text}", zmin=-1, zmax=1, showscale=False,
                                    colorscale=[[0, T.LOSS], [0.5, T.GRID], [1, T.GAIN]], hovertemplate="%{y} · %{x}: %{z:.2f}<extra></extra>"))
    T.style(corr_fig, height=300, legend=False, hover="closest")
    corr_fig.update_yaxes(autorange="reversed")
    return html.Div(className="page", children=[
        tiles([
            ("Final equity", T.money(mine["final"]), ["strategy portfolio ", T.money(base["final"])]),
            ("Total return", ret(mine["ret"]), ["strategy portfolio ", ret(base["ret"])]),
            ("Max drawdown", T.pct(mine["mdd"]), f"strategy portfolio {T.pct(base['mdd'])}"),
            ("Sharpe", T.num(mine["sharpe"], signed=True), f"strategy portfolio {T.num(base['sharpe'], signed=True)}"),
            ("Transaction costs", T.money(mine["costs"]), f"strategy portfolio {T.money(base['costs'])}"),
            ("Daily checks that traded", f"{traded} of {len(checks)}", f"{len(checks) - traded} kept, inside the band"),
        ], min_width=170),
        card("Equity: the GARCH book against the strategy portfolio", graph(eq),
             note="Same account, costs, carry, cash interest, leverage cap and trailing stop; only the way positions are "
                  "chosen differs."),
        grid(card("Weights at each daily check", graph(weights), extra="× equity; ticks on the axis: days it rebalanced"),
             card("Forecast daily volatility", graph(vols), extra="from each pair's GARCH model"), min_width=480),
        card("What the no-trade band saves", graph(sweep), extra="Orange outline: the band selected",
             note="Each band run on the same fitted models. A wider band trades on fewer days and pays less in costs; "
                  "the trailing stops still fire whenever they are hit."),
        card("Each pair: returns against transaction costs", graph(returns_vs_costs(book)),
             note="Green: what the pair made before costs (pale red: lost before costs). Hatched red: what its fills "
                  "paid. Diamond: net."),
        card("The models: GARCH order picked by BIC", graph(_bic_grid(book["fitted"])), table,
             note="For each pair every AR(1)-GARCH(p,q) with p, q from 1 to 3 is fitted by maximum likelihood on the "
                  "estimation period; the lowest BIC (Bayesian information criterion: fit, less a penalty per parameter) "
                  "is kept. The grid shows how much worse each other order scored. p: lagged squared shocks (α); "
                  "q: lagged variances (β). Persistence near 1 means volatility shocks fade slowly."),
        card("Correlation of the standardized residuals", graph(corr_fig),
             note="Over the estimation period. With each pair's GARCH volatility, it gives the covariance matrix the "
                  "mean-variance weights are solved on."),
    ])


def layout(run):
    r = run.result
    return page(
        "GARCH book",
        ["A second way to trade the same pairs, from time-series models instead of trading rules. Each pair's ",
         f"returns get an AR(1) mean and a GARCH(p,q) volatility, with p and q picked by BIC "
         f"on the estimation period ({r['ranges']['est'][0]} to {r['ranges']['est'][1]}). Once a day, at the New York "
         "close, the models forecast each pair's return and volatility for the next day, and mean-variance "
         "optimization turns them into weights, scaled to a target volatility and the leverage cap. The book "
         "rebalances only when the new weights are far enough from the ones held; trailing stops fire as usual."],
        html.Div(className="controls", children=[
            html.Label(["No-trade band", dcc.Dropdown(id="gb-band", clearable=False, value=0.3,
                                                      options=[{"label": l, "value": v} for v, l in BANDS])], className="control"),
            html.Label(["Target volatility", dcc.Dropdown(id="gb-vol", clearable=False, value=0.006,
                                                          options=[{"label": l, "value": v} for v, l in VOLS])], className="control"),
            html.Label(["Bars the models are fitted on", dcc.Dropdown(id="gb-bars", clearable=False, value=1,
                                                                      options=[{"label": l, "value": v} for v, l in BARS])],
                       className="control"),
        ]),
        html.P("15- and 30-minute bars are made from the 5-minute candle files; the account still trades on the hourly "
               "bars either way. A new bar length is fitted the first time it is picked (up to a minute).", className="note"),
        *([html.P(["Improvements on (Improvements page): ", ", ".join(IMPROVEMENTS[k][0] for k in mine), "."],
                  className="note")] if (mine := [k for k in run.settings["improve"] if k in GARCH_IMPROVEMENTS]) else []),
        dcc.Loading(html.Div(id="gb-out"), type="dot", color="var(--accent)"),
        card("Which bar length works best", html.Div([
            html.P("Fits and trades the book on every bar length, with the band and target volatility above: about two "
                   "minutes the first time.", className="note"),
            html.Button("Test every bar length", id="gb-test", className="button primary"),
            dcc.Loading(html.Div(id="gb-test-out"), type="dot", color="var(--accent)")])),
    )


def timeframe_view(run, band, vol):
    rows = compute.garch_timeframes(run, band, vol)
    cap = float(run.settings["capital"])
    names = [BAR_NAME[r["bars"]] for r in rows]
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=names, y=[r["final"] - cap for r in rows], name="Net gain",
                marker=dict(color=[T.GAIN if r["final"] >= cap else T.LOSS for r in rows]),
                hovertemplate="%{x}: %{y:$,.0f} net<extra></extra>")
    fig.add_bar(x=names, y=[-r["costs"] for r in rows], name="Transaction costs", marker=dict(color=T.LOSS, opacity=0.55),
                hovertemplate="%{x}: %{y:$,.0f} in costs<extra></extra>")
    fig.add_scatter(x=names, y=[r["sharpe"] for r in rows], name="Sharpe", mode="lines+markers", secondary_y=True,
                    line=dict(color=T.INK2, width=1.5), hovertemplate="%{x}: Sharpe %{y:.2f}<extra></extra>")
    T.style(fig, height=300, yprefix="$", hover="closest")
    fig.update_layout(barmode="relative")
    fig.update_xaxes(title=dict(text="Bars the models are fitted on"))
    fig.update_yaxes(title=dict(text="Sharpe"), secondary_y=True, showgrid=False, tickprefix="")
    best = max(rows, key=lambda r: r["sharpe"])
    pairs = list(rows[0]["orders"])
    table = simple_table(
        ["Bars", "Final equity", "Return", "Sharpe", "Max drawdown", "Costs", "Days rebalanced"] +
        [f"GARCH order, {T.pair_name(p)}" for p in pairs],
        [[BAR_NAME[r["bars"]], T.money(r["final"]), ret(r["ret"]), T.num(r["sharpe"], signed=True), T.pct(r["mdd"]),
          T.money(r["costs"]), str(r["rebalanced"])] + [r["orders"][p] for p in pairs] for r in rows])
    return html.Div([graph(fig), table,
                     html.P(f"Best Sharpe on {BAR_NAME[best['bars']]} bars. BIC can't compare models on different bar "
                            "lengths (they explain different data), so the bar length is judged on the trading result: "
                            "the same daily check, account and costs for all of them.", className="note")])


def register(app):
    @app.callback(Output("gb-out", "children"), Input("gb-band", "value"), Input("gb-vol", "value"),
                  Input("gb-bars", "value"), State("active", "data"), State("theme", "data"))
    def show_book(band, vol, bars, active, mode):
        run = compute.ensure(active)
        if not run.done or band is None or vol is None or bars is None:
            return no_update
        T.use(mode)
        try:
            return book_view(run, float(band), float(vol), float(bars))
        except ValueError as exc:   # no 5-minute files for bars under an hour
            return html.P(str(exc), className="note")

    @app.callback(Output("gb-test-out", "children"), Input("gb-test", "n_clicks"), State("gb-band", "value"),
                  State("gb-vol", "value"), State("active", "data"), State("theme", "data"), prevent_initial_call=True)
    def test_bars(n, band, vol, active, mode):
        run = compute.ensure(active)
        if not n or not run.done:
            return no_update
        T.use(mode)
        try:
            return timeframe_view(run, float(band), float(vol))
        except ValueError as exc:   # no 5-minute files
            return html.P(str(exc), className="note")
