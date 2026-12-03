"""Tuning: the parameter search, and the set each strategy is frozen with."""
from dash import ALL, Input, Output, State, ctx, dcc, html, no_update

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, graph, grid, metric, page, signed, simple_table, tiles
from fxsim.measures import MEASURES


def layout(run):
    r, s = run.result, run.settings
    sections = []
    for k in r["keys"]:
        mk = s["measure"]
        measure = MEASURES[mk][0]
        is_risk = MEASURES[mk][1] == "Risk"  # std, downside, max drawdown, CVaR: lower is better, never below zero
        ctx = F.context({**s, "measure": mk}, "tuning")
        is_return = mk in ("total_return", "annual_return")  # then the scores are returns: gain and loss colors

        def score(v, is_return=is_return):
            text = T.num(v, signed=True)
            return signed(text, v) if is_return else text

        rep = r["tuned"][k]
        strat = compute.STRATEGIES[k]
        frozen = r["frozen"][k][0]
        pick = rep["pick"]
        wf, folds = rep["wf"], rep["folds"]
        oos = rep["oos_score"] if len(rep["oos"]) else None
        above = int((wf["Out-of-sample"] > 0).sum()) if len(wf) else 0
        wf_fig = T.bars([str(x) for x in wf["Test from"]], [{"name": "In-sample", "y": list(wf["In-sample"]), "color": T.BLUE, "signed": is_return},
                                                            {"name": "Out-of-sample", "y": list(wf["Out-of-sample"]), "color": T.ORANGE,
                                                             "signed": is_return}],
                        height=230) if len(wf) else None
        kf_fig = T.bars([f"Fold {int(x)}" for x in folds["Fold"]], [{"name": "In-sample", "y": list(folds["In-sample"]), "color": T.BLUE, "signed": is_return},
                                                                   {"name": "Out-of-sample", "y": list(folds["Out-of-sample"]), "color": T.ORANGE,
                                                                    "signed": is_return}],
                        height=230) if len(folds) else None
        params = rep["params"]
        overridden = frozen != rep["suggested"]
        sections.append(card(
            strat.name,
            html.Label([f"Frozen parameter set (default: walk-forward's next pick){' · your choice' if overridden else ''}",
                        dcc.Dropdown(id={"type": "frozen-pick", "key": k}, options=rep["labels"], value=frozen, clearable=False)],
                       className="control wide"),
            tiles([(metric("Walk-forward's next pick", "tuning_score", ctx), pick["label"],
                    [f"best {measure} (", score(pick["score"]), f") over {pick['from']} to {pick['to']}"]),
                   (metric("Walk-forward out-of-sample " + measure, "tuning_stitched", ctx), score(oos) if oos is not None else "—",
                    "its picks, each tested only on later data, stitched · "
                    + ("lower is better" if is_risk else f"above zero in {above} of {len(wf)} windows")),
                   (metric("K-fold's choice, for comparison", "tuning_mean_test_fold", ctx), rep["kfold_suggested"],
                    "best mean test-fold score; its test blocks tile the whole tuning period")], min_width=280),
            grid(html.Div([html.H3(metric(f"Walk-forward: {s['train_months']}-month training, {s['test_months']}-month test",
                                          "tuning_windows", ctx)),
                           graph(wf_fig) if wf_fig else html.P("The tuning period is too short for these window lengths.", className="note")]),
                 html.Div([html.H3(metric(f"{s['folds']}-fold cross-validation, {s['embargo']}-bar embargo", "tuning_folds", ctx)),
                           graph(kf_fig) if kf_fig else html.P("No folds.", className="note")]), min_width=480),
            html.Details([html.Summary("Every parameter set tried (K-fold scores) and the walk-forward windows"),
                          grid(simple_table(["Parameters", metric("Mean test fold", "tuning_mean_test_fold", ctx),
                                             metric("Worst fold", "tuning_worst_fold", ctx),
                                             metric("Full period", "tuning_full_period", ctx)],
                                            [[x["Parameters"], score(x["Mean test-fold score"]), score(x["Worst fold"]),
                                              score(x["Full-period score"])] for x in params.to_dict("records")]),
                               simple_table(["Test block", "Chosen", metric("In-sample", "tuning_in_sample", ctx),
                                             metric("Out-of-sample", "tuning_out_of_sample", ctx)],
                                            [[str(x["Test from"]), x["Chosen parameters"], score(x["In-sample"]),
                                              score(x["Out-of-sample"])] for x in wf.to_dict("records")], right=[2, 3]),
                               min_width=420)], className="details"),
            extra=f"{len(rep['labels'])} parameter sets in the grid · scored by {measure}",
        ))
    return page(
        "Strategy tuning",
        f"Each parameter set is backtested over the tuning period ({r['ranges']['tune'][0]} to {r['ranges']['tune'][1]}) on the "
        f"pairs each strategy trades, pooled at equal notional, with all costs and its trailing stop, and scored by its tuning "
        f"objective ({MEASURES[s['measure']][0]}). The frozen set "
        f"is walk-forward's next pick: the best set over the last {s['train_months']} months of the tuning period. The earlier "
        f"walk-forward windows and {s['folds']}-fold cross-validation show how that way of choosing holds up out of sample. "
        "Picking another set re-runs the portfolio with it.",
        *sections,
        dcc.Loading(html.Div(id="tu-val"), type="dot", color="var(--accent)"),
    )


def validation_view(run):
    """Every parameter set of every strategy over the unseen simulation period, on each pair: where tuning's pick ranks."""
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
    return html.Div([html.H2("Validation: every parameter set on unseen data"),
                     html.P("Net P&L of each strategy traded alone on $100,000 a trade over the simulation period, "
                            "which tuning never saw, best first. A pick that ranks high and works on most pairs is "
                            "less likely to be luck.", className="note"),
                     grid(*cards, min_width=480)])


def register(app):
    @app.callback(Output("tu-val", "children"), Input("tu-val", "id"), State("active", "data"), State("theme", "data"))
    def show_validation(_, active, mode):
        run = compute.ensure(active)
        if not run.done:
            return None
        T.use(mode)
        return validation_view(run)

    @app.callback(Output("active", "data", allow_duplicate=True), Output("url", "pathname", allow_duplicate=True),
                  Input({"type": "frozen-pick", "key": ALL}, "value"), State("active", "data"), prevent_initial_call=True)
    def pick(values, active):
        if not ctx.triggered_id:
            return no_update, no_update
        run = compute.ensure(active)
        if not run.done:
            return no_update, no_update
        frozen = dict(run.settings.get("frozen") or {})
        changed = False
        for item, value in zip(ctx.inputs_list[0], values):
            k = item["id"]["key"]
            suggested = run.result["tuned"][k]["suggested"]
            new = None if value == suggested else value
            if frozen.get(k) != new and run.result["frozen"][k][0] != value:
                changed = True
            if new is None:
                frozen.pop(k, None)
            else:
                frozen[k] = new
        if not changed:
            return no_update, no_update
        return {**run.settings, "frozen": frozen}, "/tuning"
