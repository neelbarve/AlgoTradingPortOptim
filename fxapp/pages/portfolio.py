"""Portfolio: the account, its P&L split, positions and currency exposure."""
from dash import dcc, html

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, formula, graph, grid, metric, page, simple_table, tiles
from fxsim.optimizer import OBJECTIVES


def layout(run):
    r, s = run.result, run.settings
    sim = r["sim"]
    sm = compute.summary(run)
    m, tot, h = sm["m"], sim["totals"], sim["hourly"]
    daily = lambda df: df.resample("1D").last().dropna(how="all")  # noqa: E731
    eq = daily(h["equity"])
    dd = h["drawdown"].resample("1D").min().dropna() * 100
    pnl, pos = daily(sim["pair_pnl"]), daily(sim["positions"])
    expo = compute.exposure(run)
    expo_d = daily(expo)
    lev = h["leverage"]
    over = sim["hours_over_cap"]

    pnl_fig = T.lines(pnl.index, [{"name": T.pair_name(p), "y": pnl[p].values, "color": T.pair_color(p)} for p in pnl.columns],
                      height=280, yprefix="$")
    pos_fig = T.lines(pos.index, [{"name": T.pair_name(p), "y": pos[p].values, "color": T.pair_color(p), "step": True}
                                  for p in pos.columns], height=280, ysuffix="×", dec=2)
    expo_fig = T.lines(expo_d.index, [{"name": c, "y": expo_d[c].values, "color": T.ccy_color(c), "step": True}
                                      for c in expo_d.columns], height=300, ysuffix="×", dec=2,
                       refs=[(s["expo_cap"], f"Cap +{s['expo_cap']:g}× (non-USD)"), (-s["expo_cap"], f"Cap −{s['expo_cap']:g}× (non-USD)")])

    avg = expo.mean()
    held_any = (expo.abs() > 1e-9).any()
    parts = [f"{'long' if avg[c] > 0 else 'short'} {c} {abs(avg[c]):.2f}×" for c in avg.abs().sort_values(ascending=False).index
             if abs(avg[c]) >= 0.005]
    never = [c for c in expo.columns if not held_any[c]]
    summary = ("On average the book is " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else (parts[0] if parts else "flat"))
               + " equity." + (f" It never holds {', '.join(never[:-1]) + ' or ' + never[-1] if len(never) > 1 else never[0]}." if never else ""))
    rows = []
    for c in expo.columns:
        e = expo[c]
        above = "—" if c == "USD" else f"{int((e.abs() > s['expo_cap'] * 1.0001).sum()):,}"
        rows.append([html.Span([html.Span(className="swatch", style={"background": T.css_color(T.ccy_color(c))}), c]),
                     T.num(e.mean(), signed=True, suffix="×"), T.num(e.max(), signed=True, suffix="×"),
                     T.num(e.min(), signed=True, suffix="×"), f"{(e.abs() > 1e-9).mean() * 100:.0f}%", above])
    entering = " Between checks, a new signal can take the capital an exit freed." if s["enter_between"] else ""
    ctx = F.context(s, "portfolio")
    return page(
        "Portfolio",
        [f"Objective: {OBJECTIVES[s['objective']][0].lower() + OBJECTIVES[s['objective']][1:]} ", formula("objective", ctx),
         f". The account checks for rebalancing every {T.hours(s['rebalance_hours'])} and re-optimizes over the open signals "
         f"when they have changed or leverage drifted above the cap. Exits and stop-losses close at once.{entering} It holds "
         "one net position per pair."],
        html.P(["Trade list and orders sent to market: ", dcc.Link("Trades", href="/trades"), " · Rebalance log and frontier: ",
                dcc.Link("Optimizer", href="/optimizer")], className="note"),
        tiles([(metric("Total return", "total_return", ctx), T.pct(m["total_return"] * 100, signed=True)),
               (metric("Annualized return", "annual_return", ctx), T.pct(m["annual_return"] * 100, signed=True)),
               (metric("Std deviation", "std", ctx), T.pct(m["std"] * 100)),
               (metric("Max drawdown", "max_drawdown", ctx), T.pct(m["max_drawdown"] * 100)),
               (metric("Sharpe", "sharpe", ctx), T.num(m["sharpe"], signed=True)),
               (metric("Sortino", "sortino", ctx), T.num(m["sortino"], signed=True)),
               (metric("Calmar", "calmar", ctx), T.num(m["calmar"], signed=True))], min_width=150),
        tiles([("Final equity", T.money(sm["final"])), ("Price P&L", T.money(tot["price_pnl"], signed=True)),
               ("Carry", T.money(tot["carry"], signed=True)), ("Interest on idle equity", T.money(tot["interest"], signed=True)),
               ("Slippage paid", T.money(tot["slippage"])), ("Transaction costs paid", T.money(tot["commission"]))],
              min_width=170),
        card("Equity curve", graph(T.lines(eq.index, [{"name": "Equity", "y": eq.values, "color": T.BLUE}], height=280,
                                           yprefix="$", refs=[(s["capital"], f"Start {T.money(s['capital'])}")]))),
        card(metric("Drawdown", "drawdown", ctx), graph(T.lines(dd.index, [{"name": "Drawdown", "y": dd.values, "color": T.BLUE, "area": True}],
                                                                height=220, ysuffix="%", dec=1)),
             note=f"Deepest drawdown {abs(sm['dd']['deepest']):.2f}% on {sm['dd']['date']:%Y-%m-%d}. Longest stretch below a "
                  f"previous peak: {sm['dd']['days']:,.0f} trading days. Now {abs(sm['dd']['now']):.2f}% below peak."),
        grid(
            card("Cumulative net P&L by pair", graph(pnl_fig), note="After costs."),
            card("Position in each pair", graph(pos_fig),
                 note=["× equity; positive = long, negative = short. Leverage averaged ", formula("leverage", ctx),
                       f" {lev.mean():.2f}× and peaked at {lev.max():.2f}× against a cap of {s['leverage_cap']:g}×"
                       + (f"; it sat above the cap for {over:,} of {len(h):,} hours, because the cap is enforced only at "
                          "rebalances." if over else ".")]),
        ),
        card("Currency exposure", html.P(summary, className="lead"), graph(expo_fig),
             simple_table(["Currency", "Average net", "Largest long", "Largest short", "Hours held", "Hours above the cap"], rows),
             note=f"The currency cap (±{s['expo_cap']:g}×) applies to non-USD currencies only. USD/CAD and USD/JPY earn their "
                  "profit in CAD or JPY, converted at that pair's current rate: a $100,000.00 long USD/JPY that gains 1% books "
                  "$990.10, not $1,000.00."),
    )
