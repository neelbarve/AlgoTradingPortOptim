"""Improvements: the research note's suggestions, switched on or off here (apart from Settings) and run again.

Two lists, kept apart: the strategies the note adds (ordinary strategy blocks, also listed in Settings) and the
improvements to how the books trade (fxsim.improve). The run with them is compared with the run without.
"""
from dash import Input, Output, State, dcc, html, no_update

from fxsim.improve import IMPROVEMENTS

from .. import compute
from .. import theme as T
from ..components import card, graph, grid, page, ret, simple_table

COLORS = [T.MUTED, T.ORANGE, T.BLUE]


def _option(name, text):
    return html.Span([html.B(name), html.Br(), html.Span(text, className="help")])


def layout(run):
    s = run.settings
    return page(
        "Improvements",
        "The research note's suggestions and the newer requests, each one switchable. New strategies are listed apart from the improvements "
        "to how the books trade, and both are separate from Settings: tick what to try and run everything again with "
        "the same settings. The run is compared below with the same settings without the note's suggestions.",
        grid(
            html.Fieldset([html.Legend("New strategies"),
                           dcc.Checklist(id="imp-strats", className="checks", value=[k for k in compute.RESEARCH if k in s["strategies"]],
                                         options=[{"label": _option(compute.STRATEGIES[k].name, compute.STRATEGIES[k].description),
                                                   "value": k} for k in compute.RESEARCH]),
                           html.Span("Each is tuned, estimated and sized by the portfolio like the other strategies. "
                                     "Their daily history before July 2020 comes from the 5-minute files.", className="help")],
                          className="card group"),
            html.Fieldset([html.Legend("Improvements"),
                           dcc.Checklist(id="imp-list", className="checks", value=s["improve"],
                                         options=[{"label": _option(*v), "value": k} for k, v in IMPROVEMENTS.items()])],
                          className="card group"),
            min_width=420),
        html.Div(html.Button("Run everything with these", id="imp-run", className="button primary"), className="actions"),
        dcc.Interval(id="imp-poll", interval=2000),
        html.Div(id="imp-out"),
        card("The GARCH book with these improvements", html.Div([
            html.P("Fits both books (band 30%, target volatility 0.6% a day, hourly bars); up to two minutes with the "
                   "monthly refit or DCC.", className="note"),
            html.Button("Compare the GARCH books", id="imp-garch", className="button"),
            dcc.Loading(html.Div(id="imp-garch-out"), type="dot", color="var(--accent)")])),
        dcc.Loading(html.Div(id="imp-val"), type="dot", color="var(--accent)"),
    )


def _row(name, run):
    if run.status == "error":
        return [name, run.error, "", "", "", "", ""]
    if not run.done:
        return [name, f"running: {run.message.lower()}", "", "", "", "", ""]
    m = compute.book_measures(run, run.result["sim"])
    return [name, T.money(m["final"]), ret(m["ret"]), T.num(m["sharpe"], signed=True), T.pct(m["mdd"]),
            T.money(m["costs"]), f"{m['fills']:,}"]


def comparison(s: dict):
    """The variants' table and equity curves, and whether any is still running."""
    runs = [(name, compute.ensure(v)) for name, v in compute.variants(s)]
    table = simple_table(["Run", "Final equity", "Return", "Sharpe", "Max drawdown", "Transaction costs", "Fills"],
                         [_row(n, r) for n, r in runs])
    done = [(n, r) for n, r in runs if r.done]
    series = []
    for (n, r), c in zip(runs, COLORS):
        if r.done:
            e = r.result["sim"]["hourly"]["equity"].resample("1D").last().dropna()
            series.append({"name": n, "x": e.index, "y": e.values, "color": c, "width": 1.5 if c == T.MUTED else 2.2,
                           "dash": "dash" if c == T.MUTED else "solid"})
    cap = float(s["capital"])
    body = [table]
    if len(done) > 1:
        body.append(graph(T.lines(None, series, height=340, yprefix="$", refs=[(cap, f"Start {T.money(cap, 0)}")], legend=True)))
    if len(runs) == 1:
        body.append(html.P("Nothing from the note is switched on: tick some above and run.", className="note"))
    return card("With and without the note's suggestions", *body,
                note="Each step adds to the one before: first the new strategies, then the improvements. Same "
                     "settings, periods, costs and account in every run."), len(done) < len(runs)


def validation_view(run):
    rows = compute.validation(run)
    cards = []
    for k in run.result["keys"]:
        mine = [r for r in rows if r["key"] == k]
        pairs = list(mine[0]["pnl"])
        total = sorted(mine, key=lambda r: -sum(r["pnl"].values()))
        pick = next(r for r in mine if r["picked"])
        rank = total.index(pick) + 1
        wins = sum(v > 0 for v in pick["pnl"].values())
        table = simple_table(["Parameters"] + [T.pair_name(p) for p in pairs] + ["All pairs"],
                             [[("★ " if r["picked"] else "") + r["label"]] + [T.money(r["pnl"][p], 0) for p in pairs]
                              + [T.money(sum(r["pnl"].values()), 0)] for r in total])
        cards.append(card(compute.STRATEGIES[k].name, table,
                          extra=f"tuning's pick (★) ranks {rank} of {len(mine)}; it made money on {wins} of {len(pairs)} pairs"))
    return html.Div([html.H2("Validation: every parameter set on unseen data", className="settings-heading"),
                     html.P("Net P&L of each strategy traded alone on $100,000 a trade over the simulation period, "
                            "which tuning never saw, best first. A pick that ranks high and works on most pairs is "
                            "less likely to be luck.", className="note"),
                     grid(*cards, min_width=480)])


def garch_view(s: dict):
    base_run, run = compute.ensure(compute.variants(s)[0][1]), compute.ensure(s)
    if not (base_run.done and run.done):
        return html.P("Waiting for both runs to finish.", className="note")
    out = []
    for name, r in (("Without the improvements", base_run), ("With them", run)):
        m = compute.book_measures(r, compute.garch_book(r, 0.3, 0.006, 1))
        out.append([name, T.money(m["final"]), ret(m["ret"]), T.num(m["sharpe"], signed=True), T.pct(m["mdd"]),
                    T.money(m["costs"])])
    return simple_table(["GARCH book", "Final equity", "Return", "Sharpe", "Max drawdown", "Transaction costs"], out)


def register(app):
    @app.callback(Output("imp-out", "children"), Output("imp-poll", "disabled"), Input("imp-poll", "n_intervals"),
                  State("active", "data"), State("theme", "data"))
    def show(_, active, mode):
        T.use(mode)
        view, running = comparison(compute.ensure(active).settings)
        return view, not running

    @app.callback(Output("imp-val", "children"), Input("imp-val", "id"), State("active", "data"), State("theme", "data"))
    def show_validation(_, active, mode):
        run = compute.ensure(active)
        if not run.done or "validate" not in run.settings["improve"]:
            return None
        T.use(mode)
        return validation_view(run)

    @app.callback(Output("imp-garch-out", "children"), Input("imp-garch", "n_clicks"), State("active", "data"),
                  State("theme", "data"), prevent_initial_call=True)
    def show_garch(n, active, mode):
        if not n:
            return no_update
        T.use(mode)
        return garch_view(compute.ensure(active).settings)

    @app.callback(Output("active", "data", allow_duplicate=True), Output("url", "pathname", allow_duplicate=True),
                  Input("imp-run", "n_clicks"), State("imp-strats", "value"), State("imp-list", "value"),
                  State("active", "data"), prevent_initial_call=True)
    def run(n, strats, improve, active):
        if not n:
            return no_update, no_update
        s = compute.ensure(active).settings
        new = {**s, "strategies": [k for k in s["strategies"] if k not in compute.RESEARCH] + list(strats or []),
               "improve": list(improve or [])}
        compute.ensure(new)
        return new, "/improvements"
