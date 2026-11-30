"""Rebalancing: the same portfolio at every check interval."""
from dash import html

from .. import compute
from .. import theme as T
from ..components import card, graph, grid, page, simple_table, tiles


def layout(run):
    r, s = run.result, run.settings
    rows = compute.sweep_rows(run)
    labels = [f"{x['hours']}h" for x in rows]
    cur = next((i for i, x in enumerate(rows) if x["hours"] == s["rebalance_hours"]), None)
    best_r = max(rows, key=lambda x: x["ret"])
    best_s = max(rows, key=lambda x: x["sharpe"])
    worst = min(rows, key=lambda x: x["ret"])
    panels = []
    for title, field, prefix, suffix, dec in (("Total return", "ret", "", "%", 2), ("Sharpe ratio", "sharpe", "", "", 2),
                                              ("Max drawdown", "mdd", "", "%", 2), ("Costs paid", "costs", "$", "", 0)):
        fig = T.bars(labels, [{"name": title, "y": [x[field] for x in rows], "color": T.BLUE}], height=220,
                     yprefix=prefix, ysuffix=suffix, dec=dec, highlight=cur)
        panels.append(card(f"{title} by check interval", graph(fig)))
    curves = []
    for k, (hrs, rr) in enumerate(r["sweep"].items()):
        eq = rr["hourly"]["equity"].resample("1D").last().dropna()
        mine = hrs == s["rebalance_hours"]
        curves.append({"name": T.hours(hrs), "x": eq.index, "y": eq.values, "color": T.ORANGE if mine else T.RAMP[k % len(T.RAMP)],
                       "width": 2.5 if mine else 1.5})
    eq_fig = T.lines(None, curves, height=360, yprefix="$", refs=[(s["capital"], f"Start {T.money(s['capital'])}")])
    table = simple_table(
        ["Every", "Final equity", "Total return", "Sharpe", "Max drawdown", "Rebalances", "Entries between checks", "Fills",
         "Trades", "Costs", "Average leverage", "Hours over the cap"],
        [[T.hours(x["hours"]), T.money(x["final"]), T.pct(x["ret"], signed=True), T.num(x["sharpe"], signed=True),
          T.pct(x["mdd"]), f"{x['rebalances']:,}", f"{x['between']:,}", f"{x['fills']:,}", f"{x['trades']:,}", T.money(x["costs"]),
          T.num(x["leverage"], suffix="×"), f"{x['over']:,}"] for x in rows])
    entering = " New signals can also enter between checks when an exit has freed capital." if s["enter_between"] else ""
    return page(
        "How often to check for rebalancing",
        f"The same portfolio, run with the rebalance check every hour up to every 48 hours, {r['ranges']['sim'][0]} to "
        f"{r['ranges']['sim'][1]}. Strategies, parameters, costs and the objective are unchanged. Exits and stop-losses never "
        f"wait for a check, so the interval only changes when new signals are entered and when positions are resized.{entering}",
        tiles([("Best total return", T.hours(best_r["hours"]), T.pct(best_r["ret"], signed=True)),
               ("Best Sharpe", T.hours(best_s["hours"]), T.num(best_s["sharpe"], signed=True)),
               ("Worst total return", T.hours(worst["hours"]), T.pct(worst["ret"], signed=True)),
               ("Your setting", T.hours(s["rebalance_hours"]),
                T.pct(rows[cur]["ret"], signed=True) if cur is not None else "not in the comparison")], min_width=200),
        grid(*panels, min_width=480),
        card("Equity curve at each interval", graph(eq_fig),
             # The blue ramp turns around in the dark theme, so the caption has a word for each.
             extra=[html.Span("Lighter", className="when-light"), html.Span("Darker", className="when-dark"),
                    " blue = more frequent checks · orange = your setting"]),
        card("Every interval", table, note="Orange bars and line: the interval selected in Settings."),
    )
