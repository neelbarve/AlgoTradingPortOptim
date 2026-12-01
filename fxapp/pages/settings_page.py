"""Settings: every control, applied when you run."""
from dash import ALL, Input, Output, State, dcc, html, no_update

from .. import compute
from .. import formulas as F
from .. import settings as S
from .. import theme as T
from ..components import formula, formula_content, page
from fxsim.measures import MEASURES
from fxsim.optimizer import OBJECTIVES

NUMBERS = [  # (field, label, step, help)
    ("commission_pct", "Transaction cost per fill (%)", 0.005, "Charged on the traded notional of every fill, tuning included."),
    ("slip_vol_mult", "Slippage (× hourly volatility)", 0.01, "This multiple × the pair's volatility expected for that hour."),
    ("trail_pct", "Trailing stop-loss (% behind best price, 0 = off)", 0.25, "Applies to every strategy."),
    ("target_pct", "Take-profit (% from entry, 0 = off)", 0.25, ""),
    ("train_months", "Walk-forward: training window (months)", 1,
     "The frozen parameters are the best set over this many months at the end of the tuning period."),
    ("test_months", "Walk-forward: test block (months)", 1, ""),
    ("folds", "K-fold: number of folds", 1, ""),
    ("embargo", "K-fold: embargo (bars each side of the test block)", 1, ""),
    ("capital", "Starting capital (USD)", 10000, ""),
    ("leverage_cap", "Leverage cap (total notional ÷ equity)", 0.5, ""),
    ("cash_pct", "Cash rate on idle equity (% a year)", 0.25, ""),
    ("risk_cap_pct", "Risk cap (per-trade std, % of equity)", 0.05, 'Used only by "most reward with risk under a cap".'),
    ("floor_pct", "Reward floor (per-trade return, % of equity)", 0.01, 'Used only by "least risk with reward above a floor".'),
    ("expo_cap", "Max net exposure per currency (× equity)", 0.5, "Applies to non-USD currencies."),
    ("min_trade_pct", "Smallest resize worth trading (% of equity)", 0.5, "Entries and full exits always trade."),
]
GROUPS = {"Execution and costs": NUMBERS[0:4], "Tuning": NUMBERS[4:8], "Portfolio": NUMBERS[8:]}
DATES = [("tune", "Tuning"), ("est", "Estimation"), ("sim", "Simulation")]


def _num(field, label, step, help_, value):
    """A number box that takes any typed value (step="any"). The − and + beside it, and the arrow keys in it,
    move it by the field's own step (assets/number-box.js); Dash's built-in buttons would move it by 1."""
    box = f"set-{field}"
    return html.Div([
        html.Label(label, htmlFor=box),
        html.Div([
            html.Button("−", className="step-button down", type="button", **{"aria-label": f"Down {step:g}"}),
            dcc.Input(id=box, type="number", value=value, step="any", debounce=True, className="input"),
            html.Button("+", className="step-button up", type="button", **{"aria-label": f"Up {step:g}"}),
        ], className="number-box", **{"data-step": f"{step:g}"}),
        html.Span(help_, className="help") if help_ else None,
    ], className="field")


def _objective(dropdown_id: str, key: str, ctx: dict, label: str, dropdown) -> html.Div:
    """An Objective picker with a ƒx button; its overlay follows the choice (see register)."""
    return html.Div([html.Div([html.Label("Objective", htmlFor=dropdown_id),
                               formula(key, ctx, popover_id=f"{dropdown_id}-formula", label=label)], className="metric-name"),
                     dropdown], className="field")


def form(s: dict) -> list:
    pairs = compute.available_pairs()
    strategies = list(compute.STRATEGIES)
    groups = []
    groups.append(html.Fieldset([
        html.Legend("Strategies and pairs"),
        html.Span("Strategies", className="sub"),
        dcc.Checklist(id="set-strategies", options=[{"label": compute.STRATEGIES[k].name, "value": k} for k in strategies],
                      value=s["strategies"], className="checks"),
        html.Span("Pairs", className="sub"),
        dcc.Checklist(id="set-pairs", options=[{"label": T.pair_name(p), "value": p} for p in pairs], value=s["pairs"], className="checks"),
        html.Span("Pairs come from the candle files in the data folder. Each strategy trades the pairs its file in "
                  "fxsim/strategies lists.", className="help"),
    ], className="card group"))
    groups.append(html.Fieldset([html.Legend("Periods")] + [
        html.Div([html.Span(name, className="sub"),
                  html.Div([html.Label(["From", dcc.Input(id=f"set-{k}_from", type="text", value=s[f"{k}_from"], debounce=True,
                                                          className="input", placeholder="YYYY-MM-DD")], className="field small"),
                            html.Label(["To", dcc.Input(id=f"set-{k}_to", type="text", value=s[f"{k}_to"], debounce=True,
                                                        className="input", placeholder="YYYY-MM-DD")], className="field small")],
                           className="row")]) for k, name in DATES
    ] + [html.Span("Dates as YYYY-MM-DD, inside the data. Keep the periods apart so results stay out of sample.", className="help")],
        className="card group"))
    for title, fields in GROUPS.items():
        extra = []
        if title == "Tuning":
            extra = [_objective("set-measure", s["measure"], F.context(s, "tuning"), "tuning objective", dcc.Dropdown(
                id="set-measure", clearable=False, value=s["measure"],
                options=[{"label": f"{v[0]} ({v[1].lower()})", "value": k} for k, v in MEASURES.items()]))]
        if title == "Portfolio":
            extra = [_objective("set-objective", "objective", F.context(s), "portfolio objective", dcc.Dropdown(
                         id="set-objective", clearable=False, value=s["objective"],
                         options=[{"label": v, "value": k} for k, v in OBJECTIVES.items()])),
                     html.Label(["Check for rebalancing every", dcc.Dropdown(
                         id="set-rebalance_hours", clearable=False, value=s["rebalance_hours"],
                         options=[{"label": T.hours(h), "value": h} for h in S.REBALANCE_CHOICES]),
                         html.Span("Counted in clock time from midnight UTC. Exits and stop-losses never wait for a check.", className="help")],
                         className="field"),
                     dcc.Checklist(id="set-enter_between", options=[{"label": "Enter new signals between checks", "value": "on"}],
                                   value=["on"] if s["enter_between"] else [], className="checks"),
                     html.Span("When exits since the last check freed capital, a new signal with a positive estimate takes it at the "
                               "next bar's open instead of waiting.", className="help")]
        groups.append(html.Fieldset([html.Legend(title), *extra] + [_num(f, label, step, h, s[f]) for f, label, step, h in fields],
                                    className="card group"))
    groups.append(html.Fieldset([html.Legend("Interest rates (placeholders)"),
                                 html.Span("Constant % a year per currency. Not from the dataset; replace with real series.", className="help"),
                                 html.Div([html.Label([c, dcc.Input(id={"type": "set-rate", "ccy": c}, type="number", value=v, step="any", debounce=True,
                                                                    className="input")], className="field small")
                                           for c, v in s["rates"].items()], className="rates")], className="card group"))
    return groups


def layout(_run, s):
    return page(
        "Settings",
        "Changes apply when you run. A full run (tuning, estimation, the simulation and the interval comparison) takes about half a minute.",
        html.Div([html.Button("Reset to defaults", id="set-reset", className="button"),
                  html.Button("Run with these settings", id="set-run", className="button primary")], className="actions"),
        html.Div(form(s), id="set-form", className="settings-grid"),
    )


def _fields():
    ids = ["strategies", "pairs"] + [f"{k}_{e}" for k, _ in DATES for e in ("from", "to")] + [f for f, *_ in NUMBERS] + \
          ["measure", "objective", "rebalance_hours", "enter_between"]
    return ids


def register(app):
    fields = _fields()

    @app.callback(Output("set-measure-formula", "children"), Input("set-measure", "value"), State("active", "data"),
                  prevent_initial_call=True)
    def measure_formula(measure, active):
        s = S.normalize(active, compute.available_pairs())
        return formula_content(measure, F.context({**s, "measure": measure}, "tuning"))

    @app.callback(Output("set-objective-formula", "children"), Input("set-objective", "value"), State("active", "data"),
                  prevent_initial_call=True)
    def objective_formula(objective, active):
        s = S.normalize(active, compute.available_pairs())
        return formula_content("objective", F.context({**s, "objective": objective}))

    @app.callback(Output("active", "data", allow_duplicate=True), Output("url", "pathname", allow_duplicate=True),
                  Input("set-run", "n_clicks"), [State(f"set-{f}", "value") for f in fields] +
                  [State({"type": "set-rate", "ccy": ALL}, "value"), State({"type": "set-rate", "ccy": ALL}, "id"),
                   State("active", "data")], prevent_initial_call=True)
    def run(n, *values):
        if not n:
            return no_update, no_update
        active = values[-1] or {}
        vals = dict(zip(fields, values[:len(fields)]))
        vals["enter_between"] = "on" in (vals.get("enter_between") or [])
        rate_values, rate_ids = values[len(fields)], values[len(fields) + 1]
        vals["rates"] = {i["ccy"]: v for i, v in zip(rate_ids, rate_values) if v is not None}
        new = {**active, **{k: v for k, v in vals.items() if v is not None}}
        new["frozen"] = active.get("frozen", {})
        compute.ensure(new)
        return new, "/"

    @app.callback(Output("set-form", "children"), Input("set-reset", "n_clicks"), prevent_initial_call=True)
    def reset(n):
        return form(compute.defaults()) if n else no_update
