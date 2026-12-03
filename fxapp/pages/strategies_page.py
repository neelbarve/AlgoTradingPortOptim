"""Strategies: tick which strategies the run uses, then run. Everything else stays as set in Settings."""
from dash import Input, Output, State, ctx, dcc, html, no_update

from .. import compute
from ..components import page


def layout(_run, s):
    keys = list(compute.STRATEGIES)
    return page(
        "Strategies",
        "Pick the strategies the portfolio runs. Each one is tuned, estimated and sized like the others; the rest of "
        "the settings stay as they are in Settings.",
        html.Div([html.Button("All", id="strat-all", className="button"),
                  html.Button("None", id="strat-none", className="button"),
                  html.Button("Run with these strategies", id="strat-run", className="button primary")],
                 className="actions"),
        html.Fieldset([html.Legend(f"{len(keys)} strategies"),
                       dcc.Checklist(id="strat-list", className="checks", value=[k for k in keys if k in s["strategies"]],
                                     options=[{"label": html.Span([html.B(compute.STRATEGIES[k].name), html.Br(),
                                                                   html.Span(compute.STRATEGIES[k].description, className="help")]),
                                               "value": k} for k in keys])],
                      className="card group"),
    )


def register(app):
    @app.callback(Output("strat-list", "value"), Input("strat-all", "n_clicks"), Input("strat-none", "n_clicks"),
                  prevent_initial_call=True)
    def all_or_none(_all, _none):
        return list(compute.STRATEGIES) if ctx.triggered_id == "strat-all" else []

    @app.callback(Output("active", "data", allow_duplicate=True), Output("url", "pathname", allow_duplicate=True),
                  Input("strat-run", "n_clicks"), State("strat-list", "value"), State("active", "data"),
                  prevent_initial_call=True)
    def run(n, keys, active):
        if not n or not keys:
            return no_update, no_update   # a run needs at least one strategy
        new = {**compute.ensure(active).settings, "strategies": [k for k in compute.STRATEGIES if k in keys]}
        compute.ensure(new)
        return new, "/"
