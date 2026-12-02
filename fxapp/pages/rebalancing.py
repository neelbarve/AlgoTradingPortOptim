"""Rebalancing: the same portfolio at every check interval."""
from dash import dcc

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, graph, grid, metric, page, ret, simple_table, tiles


def layout(run):
    r, s = run.result, run.settings
    rows = compute.sweep_rows(run)
    labels = [f"{x['hours']}h" for x in rows]
    cur = next((i for i, x in enumerate(rows) if x["hours"] == s["rebalance_hours"]), None)
    best_r = max(rows, key=lambda x: x["ret"])
    best_s = max(rows, key=lambda x: x["sharpe"])
    cheapest = min(rows, key=lambda x: x["costs"])
    shallowest = min(rows, key=lambda x: x["mdd"])
    ctx = F.context(s, "portfolio")
    panels = []
    for title, field, prefix, suffix, dec, key in (("Total return", "ret", "", "%", 2, "total_return"),
                                                   ("Sharpe ratio", "sharpe", "", "", 2, "sharpe"),
                                                   ("Max drawdown", "mdd", "", "%", 2, "max_drawdown"),
                                                   ("Costs paid", "costs", "$", "", 2, None)):
        fig = T.bars(labels, [{"name": title, "y": [x[field] for x in rows], "color": T.BLUE, "signed": field == "ret"}], height=220,
                     yprefix=prefix, ysuffix=suffix, dec=dec, highlight=cur)
        name = f"{title} by check interval"
        panels.append(card(metric(name, key, ctx) if key else name, graph(fig)))
    # Each other interval's equity minus your setting's, day by day: your setting is the zero line (Home has its curve).
    # The intervals are one faint blue group, as in the bar charts; nine shades of one blue are too close to tell apart
    # (was P9), so hover names each line and one legend entry stands for the group.
    base = r["sim"]["hourly"]["equity"]
    others = []
    for hrs, rr in r["sweep"].items():
        if hrs == s["rebalance_hours"]:
            continue
        gap = (rr["hourly"]["equity"] - base).resample("1D").last().dropna()
        others.append({"name": f"Every {T.hours(hrs)}", "x": gap.index, "y": gap.values, "color": T.BLUE, "width": 1.2,
                       "opacity": 0.55, "legend": False, "group": "others", "signed": True})
    eq_fig = T.lines(None, others, height=360, yprefix="$", legend=True)
    eq_fig.add_hline(y=0.0, line=dict(color=T.ORANGE, width=2.5))
    eq_fig.add_scatter(x=[None], y=[None], mode="lines", name="Other intervals", legendgroup="others", hoverinfo="skip",
                       line=dict(color=T.BLUE, width=1.2), opacity=0.55)  # the group's legend entry; clicking it hides or shows all
    eq_fig.add_scatter(x=[None], y=[None], mode="lines", name=f"Your setting, every {T.hours(s['rebalance_hours'])}",
                       hoverinfo="skip", line=dict(color=T.ORANGE, width=2.5))  # the zero line's legend entry
    table = simple_table(
        ["Every", "Final equity", metric("Total return", "total_return", ctx), metric("Sharpe", "sharpe", ctx),
         metric("Max drawdown", "max_drawdown", ctx), "Rebalances", "Entries between checks", "Fills", "Trades", "Costs",
         metric("Average leverage", "leverage", ctx), "Hours over the cap"],
        [[T.hours(x["hours"]), T.money(x["final"]), ret(x["ret"]), T.num(x["sharpe"], signed=True),
          T.pct(x["mdd"]), f"{x['rebalances']:,}", f"{x['between']:,}", f"{x['fills']:,}", f"{x['trades']:,}", T.money(x["costs"]),
          T.num(x["leverage"], suffix="×"), f"{x['over']:,}"] for x in rows])
    entering = " New signals can also enter between checks when an exit has freed capital." if s["enter_between"] else ""
    return page(
        "How often to check for rebalancing",
        f"The same portfolio, run with the rebalance check every {T.hours(min(r['sweep']))} up to every "
        f"{T.hours(max(r['sweep']))}, {r['ranges']['sim'][0]} to "
        f"{r['ranges']['sim'][1]}. Strategies, parameters, costs and the objective are unchanged. Exits and stop-losses never "
        f"wait for a check, so the interval only changes when new signals are entered and when positions are resized.{entering}",
        tiles([(metric("Best total return", "total_return", ctx), T.hours(best_r["hours"]), ret(best_r["ret"])),
               (metric("Best Sharpe", "sharpe", ctx), T.hours(best_s["hours"]), T.num(best_s["sharpe"], signed=True)),
               ("Lowest costs paid", T.hours(cheapest["hours"]), T.money(cheapest["costs"])),
               (metric("Smallest max drawdown", "max_drawdown", ctx), T.hours(shallowest["hours"]), T.pct(shallowest["mdd"])),
               ("Your setting", T.hours(s["rebalance_hours"]),
                ret(rows[cur]["ret"]) if cur is not None else "not in the comparison")], min_width=200),
        grid(*panels, min_width=480),
        card("Each interval against your setting", graph(eq_fig),
             extra="Equity minus your setting's, day by day · hover to see each",
             note=["Above the orange line, that interval was ahead of yours by then; below, behind. Your setting's own "
                   "equity curve is on ", dcc.Link("Home", href="/"), "."]),
        card("Every interval", table, note="Orange bars and line: the interval selected in Settings."),
    )
