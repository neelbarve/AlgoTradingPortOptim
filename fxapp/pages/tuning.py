"""Tuning: the parameter search, and the set each strategy is frozen with."""
import plotly.graph_objects as go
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
        dcc.Loading(html.Div(id="tu-surf"), type="dot", color="var(--accent)"),
        dcc.Loading(html.Div(id="tu-val"), type="dot", color="var(--accent)"),
    )


def surface_figure(d: dict, measure: str) -> go.Figure:
    """Mean test-fold score over fast x slow, one frame per number of folds; the frozen set is the dot."""
    ks = list(d["z"])
    fname, sname = d["names"]
    flat = [v for k in ks for row in d["z"][k] for v in row if v is not None]
    lo, hi = (min(flat), max(flat)) if flat else (0, 1)
    fi, si = d["fast"].index(d["at"][0]) if d["at"][0] in d["fast"] else None, d["slow"].index(d["at"][1]) if d["at"][1] in d["slow"] else None

    def frame(k):
        z = d["z"][k]
        out = [go.Surface(z=z, x=d["fast"], y=d["slow"], cmin=lo, cmax=hi, showscale=False, opacity=0.95,
                          # red only below zero, green only above, so an all-negative surface shows no green
                          colorscale=([[0, T.LOSS], [0.5, T.GRID], [1, T.GAIN]] if lo < 0 < hi else
                                      [[0, T.LOSS], [1, T.GRID]] if hi <= 0 else [[0, T.GRID], [1, T.GAIN]]),
                          **({"cmid": 0} if lo < 0 < hi else {}),
                          lighting=dict(ambient=0.75, diffuse=0.6, specular=0.08, roughness=0.9),
                          contours=dict(z=dict(show=True, usecolormap=True, project=dict(z=True), width=1)),
                          hovertemplate=f"{fname} %{{x}}, {sname} %{{y}}<br>mean test-fold {measure} %{{z:.3f}}<extra></extra>")]
        at = z[si][fi] if fi is not None and si is not None else None
        out.append(go.Scatter3d(x=[d["at"][0]] if at is not None else [], y=[d["at"][1]] if at is not None else [],
                                z=[at] if at is not None else [], mode="markers", marker=dict(size=5, color=T.INK),
                                hovertemplate="frozen set<br>%{z:.3f}<extra></extra>"))
        return out

    names = [f"{k} folds" for k in ks]
    fig = go.Figure(frame(ks[0]), frames=[go.Frame(data=frame(k), name=n) for k, n in zip(ks, names)])
    T.style(fig, height=480, legend=False, hover="closest")
    axis = dict(gridcolor=T.GRID, color=T.INK2, backgroundcolor="rgba(0,0,0,0)")
    fig.update_layout(scene=dict(xaxis=dict(title=fname, **axis), yaxis=dict(title=sname, **axis),
                                 zaxis=dict(title=measure, range=[lo, hi], **axis), camera=dict(eye=dict(x=1.6, y=-1.5, z=0.9))),
                      margin=dict(t=20))
    return T.anim_controls(fig, names, "K = ")


def surface_view(run):
    """One 3-D surface per strategy with a fast and a slow parameter: does the score hold across nearby settings and
    across the number of folds, or is the pick a lone peak?"""
    data = compute.surfaces(run)
    if not data:
        return None
    measure = MEASURES[run.settings["measure"]][0]
    cards = [card(compute.STRATEGIES[k].name, graph(surface_figure(d, measure)),
                  extra=f"{len(d['fast'])} × {len(d['slow'])} settings · others at the frozen set")
             for k, d in data.items()]
    return html.Div([html.H2("Fast against slow, for every number of folds"),
                     html.P(f"Each strategy's mean test-fold {measure} over a finer grid of its fast and slow lengths than "
                            "tuning searches, the other parameters at the frozen set. Play or slide to change K, the number "
                            "of folds, from 2 to 10. A broad high plateau that stays put as K changes is a setting that "
                            "holds up; a lone spike that moves is likely luck. The dot is the frozen set.", className="note"),
                     grid(*cards, min_width=480)])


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

    @app.callback(Output("tu-surf", "children"), Input("tu-surf", "id"), State("active", "data"), State("theme", "data"))
    def show_surfaces(_, active, mode):
        run = compute.ensure(active)
        if not run.done:
            return None
        T.use(mode)
        return surface_view(run)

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
