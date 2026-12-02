"""Portfolio: the account, its P&L split, positions and currency exposure."""
from dash import dcc, html

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, formula, graph, grid, metric, page, pnl, ret, simple_table, tiles
from fxsim.optimizer import OBJECTIVES


def _conversion(pairs) -> str:
    """How profit earned in another currency reaches USD, for the pairs this run trades."""
    usd_base = [p for p in pairs if p.startswith("USD")]
    other = [p for p in pairs if not p.endswith("USD") and not p.startswith("USD")]
    if not usd_base and not other:
        return "Every pair traded is quoted in USD, so its profit needs no conversion."
    quoted = usd_base + other
    shown = [T.pair_name(p) for p in quoted]
    names = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]
    ccys = " or ".join(dict.fromkeys(p[3:] for p in quoted))
    text = (f"{names} earns its profit in {ccys}, converted at the current rate" if len(quoted) == 1 else
            f"{names} earn their profit in {ccys}, converted at the current rate")
    if usd_base:
        p = T.pair_name(usd_base[-1])
        text += f": a $100,000.00 long {p} that gains 1% books $990.10, not $1,000.00"
    return text + "."


def layout(run):
    r, s = run.result, run.settings
    sim = r["sim"]
    sm = compute.summary(run)
    m, tot, h = sm["m"], sim["totals"], sim["hourly"]
    daily = lambda df: df.resample("1D").last().dropna(how="all")  # noqa: E731
    eq = daily(h["equity"])
    # Net P&L by month: each month's change in equity, the first from the starting capital (Home has the curve itself).
    month_end = h["equity"].resample("ME").last().dropna()
    by_month = month_end - month_end.shift(1).fillna(s["capital"])
    month_fig = T.bars([f"{t:%b %Y}" for t in by_month.index],
                       [{"name": "Net P&L", "y": list(by_month.round(2)), "color": T.BLUE, "signed": True}],
                       height=260, yprefix="$", dec=2)
    up = int((by_month > 0).sum())
    dd = h["drawdown"].resample("1D").min().dropna() * 100
    by_pair, pos = daily(sim["pair_pnl"]), daily(sim["positions"])
    expo = compute.exposure(run)
    expo_d = daily(expo)
    lev = h["leverage"]
    over = sim["hours_over_cap"]

    pnl_fig = T.lines(by_pair.index, [{"name": T.pair_name(p), "y": by_pair[p].values, "color": T.pair_color(p), "signed": True}
                                      for p in by_pair.columns], height=280, yprefix="$")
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
        tiles([(metric("Total return", "total_return", ctx), ret(m["total_return"] * 100)),
               (metric("Annualized return", "annual_return", ctx), ret(m["annual_return"] * 100)),
               (metric("Std deviation", "std", ctx), T.pct(m["std"] * 100)),
               (metric("Max drawdown", "max_drawdown", ctx), T.pct(m["max_drawdown"] * 100)),
               (metric("Sharpe", "sharpe", ctx), T.num(m["sharpe"], signed=True)),
               (metric("Sortino", "sortino", ctx), T.num(m["sortino"], signed=True)),
               (metric("Calmar", "calmar", ctx), T.num(m["calmar"], signed=True))], min_width=150),
        tiles([("Final equity", T.money(sm["final"])), ("Price P&L", pnl(tot["price_pnl"])),
               ("Carry", pnl(tot["carry"])), ("Interest on idle equity", pnl(tot["interest"])),
               ("Slippage paid", T.money(tot["slippage"])), ("Transaction costs paid", T.money(tot["commission"]))],
              min_width=170),
        card("Equity curve", graph(T.lines(eq.index, [{"name": "Equity", "y": eq.values, "color": T.BLUE}], height=280,
                                           yprefix="$", refs=[(s["capital"], f"Start {T.money(s['capital'])}")])),
             extra="Daily closes"),
        card("Net P&L by month", graph(month_fig),
             note=([f"{up} of {len(by_month)} months made money. Best: {by_month.idxmax():%b %Y}, ", pnl(by_month.max()),
                    f"; worst: {by_month.idxmin():%b %Y}, ", pnl(by_month.min()),
                    ". Each month's change in equity, after every cost, with carry and interest."]
                   if len(by_month) else "No months to show.")),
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
             note=f"The currency cap (±{s['expo_cap']:g}×) applies to non-USD currencies only. " + _conversion(r["pairs"])),
    )
