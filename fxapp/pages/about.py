"""About: what the system is, how it works, every rule once, and what isn't real yet.

Everything is written from the current settings, so the page always describes the run on the
other pages.
"""
import numpy as np
from dash import dcc, html

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import formula
from fxsim.config import AFFILIATION, FOUNDERS, HOUR_VOL_DAYS, PLACEHOLDER_RATES, VOL_WINDOW
from fxsim.measures import MEASURES
from fxsim.optimizer import OBJECTIVES


def _section(id_, title, *children):
    return html.Section([html.H2(title), *children], id=id_, className="card")


def layout(run, s):
    r = run.result if run is not None and run.done else None
    names = [compute.STRATEGIES[k].name for k in s["strategies"] if k in compute.STRATEGIES]
    pairs = ", ".join(T.pair_name(p) for p in s["pairs"])
    md = compute.market()
    mk = md["market"]
    rt = (2 * (np.mean([mk.pairs[p].vol.mean() for p in s["pairs"]]) * 1e4 * s["slip_vol_mult"] + s["commission_pct"] * 100)
          if mk is not None and s["pairs"] else None)
    objective = OBJECTIVES[s["objective"]]
    measure = MEASURES[s["measure"]][0]
    stop = f"{s['trail_pct']:g}% trailing stop on every trade" if s["trail_pct"] > 0 else "no stop-loss"
    ctx = F.context(s)

    def frozen(k):
        return r["frozen"][k][0] if r and k in r["frozen"] else "frozen after tuning"

    founders = [html.Div([html.Span(f["name"], className="founder-name"), html.Span(f["about"], className="founder-about") if f["about"] else None],
                         className="founder") for f in FOUNDERS]
    settings_rows = [
        ("Market", f"{pairs} (the pairs with data)"),
        ("Signals", ", ".join(names) or "none selected"),
        ("Sizing", f"{objective}; checks every {T.hours(s['rebalance_hours'])}; "
                   f"{'new signals can enter between checks' if s['enter_between'] else 'every entry waits for a check'}; "
                   f"leverage capped at {s['leverage_cap']:g}×"),
        ("Risk control", f"{stop}; net exposure per currency capped at {s['expo_cap']:g}× equity"),
        ("Costs", f"{s['commission_pct']:g}% per fill plus slippage that follows the hour of the day"),
        ("Validation", f"walk-forward's pick on the last {s['train_months']} months of tuning ({s['tune_from']} to {s['tune_to']}), "
                       f"estimates from {s['est_from']} to {s['est_to']}, simulation {s['sim_from']} to {s['sim_to']}"),
    ]
    setup = ["Hourly candles: one clock for all pairs", "Strategies: long, short or flat signals", "Tune: walk-forward's pick",
             "Estimate: return after costs, and risk", "Trade: the hourly loop below"]
    loop = [
        ("The bar closes and every strategy updates its signals.", []),
        ("An open position with an exit signal or a stop hit is closed at once.",
         [("Exit signal", "fills at the next bar's open."),
          ("Stop-loss", "fills inside the bar, at the stop or at the open if the bar gaps past it.")]),
        (f"Is a rebalance check due? Checks run every {T.hours(s['rebalance_hours'])} of clock time.",
         [("Yes", f"If a signal opened or closed, or leverage drifted above the cap, the optimizer sets every open signal's weight: "
                  f"leverage ≤ {s['leverage_cap']:g}× equity, each currency ≤ {s['expo_cap']:g}×.")]
         + ([("No", "If a new signal is waiting and an exit since the last check freed capital, the new signal takes that "
                    "capital. Held positions wait for the check.")] if s["enter_between"] else [])),
        (f"One net order per pair is filled at the bar's open, paying {s['commission_pct']:g}% plus slippage for that hour.", []),
        ("Positions are held to the next bar: carry accrues, the trailing stop follows the best price, and idle equity earns the cash rate.", []),
        ("Equity, drawdown, trades and fills are recorded.", []),
    ]
    signals = []
    for k in s["strategies"]:
        st = compute.STRATEGIES.get(k)
        if st is None:
            continue
        own = " ".join(rule for _, rule in st.notes)
        signals.append(f"{st.name} ({frozen(k)}): {st.description}" + (f" {own}" if own else ""))
    signals.append("Signals are computed from completed bars, at the close.")
    rules = [
        ("Data", ["Hourly candles. Only hours present for every pair are kept, so all pairs share one clock. Nothing is filled in.",
                  "There are no bars on weekends or holidays (Christmas, New Year's Day), so nothing is signalled or traded then.",
                  "Across a gap, the next return runs from the last close; carry and cash interest accrue for the hours the market was shut."]),
        ("Signals", signals),
        ("Tuning", [[f"A fixed grid per strategy is backtested over {s['tune_from']} to {s['tune_to']} on the selected pairs, pooled at "
                     f"equal notional, with costs and the trailing stop, and scored by {measure} ",
                     formula("tuning_score", F.context(s, "tuning")), "."],
                    f"The frozen set is walk-forward's next pick: the best over the last {s['train_months']} months of the tuning "
                    "period. It never changes afterwards, unless you pick another set on the Tuning page.",
                    f"The earlier walk-forward windows ({s['train_months']}-month training, {s['test_months']}-month test) and "
                    f"{s['folds']}-fold cross-validation ({s['embargo']}-bar embargo) show how that choice holds up out of sample."]),
        ("Estimation", [[f"For each strategy–pair over {s['est_from']} to {s['est_to']}, the expected return is the mean per-trade "
                         "return after costs, minus the cash interest its margin gives up ", formula("est_excess", ctx),
                         "; the risk is the standard deviation of per-trade returns before costs ", formula("est_std", ctx), "."],
                        "Both stay fixed through the simulation, and trades are treated as independent."]),
        ("Getting money", ["Only signals with a positive estimate qualify.",
                           ("A new signal is bought at the next check, or earlier, at the next bar's open, when exits since the last "
                            "check have freed capital. Several new signals share it by return ÷ variance.") if s["enter_between"] else
                           "A new signal is bought at the next check, at that bar's open. If it has closed by then, it is never traded.",
                           "On one pair, only the side with the higher estimate may be held.",
                           [f"Size = the objective's weight × equity ({objective[0].lower() + objective[1:]} ", formula("objective", ctx),
                            "). Best Sharpe holds at the leverage cap; the other two objectives also charge the cost of resizing held "
                            "positions. If an objective can't be met, positions are kept and the rebalance is flagged."]]),
        ("Rebalancing", [f"A check runs every {T.hours(s['rebalance_hours'])} of clock time from midnight UTC, at the first bar at or "
                         "after each time.",
                         f"It acts when a signal opened or closed, or leverage drifted more than {s['min_trade_pct']:g}% of equity above "
                         "the cap, and then re-optimizes every open signal.",
                         f"Limits: total notional ≤ {s['leverage_cap']:g}× equity; each non-USD currency ≤ {s['expo_cap']:g}×. Resizes "
                         f"under {s['min_trade_pct']:g}% of equity are skipped. One net order per pair."]),
        ("Exits and stops", ["A strategy exit fills at the next bar's open.",
                             (f"The trailing stop sits {s['trail_pct']:g}% behind the best price since entry, using earlier bars only. "
                              "It fills at the stop, or at the open when a bar gaps past it.") if s["trail_pct"] > 0 else
                             "No trailing stop is set; positions close only on the strategy's exit signal.",
                             (f"Take-profit {s['target_pct']:g}% from entry; if one bar reaches both stop and target, the stop fills.")
                             if s["target_pct"] > 0 else "Take-profit is off.",
                             "After a stop, the strategy stays flat until its signal changes."]),
        ("Costs on every fill", [f"Transaction cost: {s['commission_pct']:g}% of the traded notional.",
                                 f"Slippage: {s['slip_vol_mult']:g} × the volatility expected for that hour (the standard deviation of "
                                 f"the previous {VOL_WINDOW} hourly returns × an hour-of-day factor from that hour's last "
                                 f"{HOUR_VOL_DAYS} occurrences)."]
         + ([f"A round trip costs about {rt:.1f} basis points on average."] if rt is not None else [])),
        ("The account", [f"It starts with {T.money(s['capital'])}; margin = 1 ÷ the leverage cap. The caps are checked at rebalances "
                         "only, and there are no margin calls.",
                         f"Idle equity earns {s['cash_pct']:g}% a year. Carry accrues on notional for the time held, weekends included. "
                         "CAD and JPY profits convert to USD at the current rate.",
                         ["Equity = capital + price P&L + carry + interest − slippage − transaction costs, every hour. Drawdown runs "
                          "from the highest equity so far, with the starting capital as the first high ", formula("drawdown", ctx), "."]]),
    ]
    rate_text = ", ".join(f"{c} {v:.2f}" for c, v in s["rates"].items())
    usd = s["rates"].get("USD", PLACEHOLDER_RATES["USD"])
    toc = [("what", "What this is"), ("settings", "Your current settings"), ("how", "How it works"), ("rules", "The rules"),
           ("notreal", "Not real yet")]
    return html.Div(className="page about", children=[
        html.Nav([html.Span("On this page", className="toc-head")] + [html.A(t, href=f"#{i}") for i, t in toc],
                 className="toc", **{"aria-label": "On this page"}),
        html.Div(className="about-body", children=[
            _section("what", "About",
                     html.P("A multi-strategy currency portfolio. Trend-following and carry-trade signals run on the major FX pairs at "
                            "the 1-hour timeframe. Every open trade is treated as a portfolio asset, and a leveraged margin account "
                            "decides how much of each to hold.", className="lead"),
                     html.Div(founders, className="founders"), html.P(AFFILIATION, className="note")),
            _section("settings", "Your current settings",
                     html.Dl([x for k, v in settings_rows for x in (html.Dt(k), html.Dd(v))], className="facts"),
                     dcc.Link("Change in Settings", href="/settings")),
            _section("how", "How it works",
                     html.H3("1. Before trading, done once"),
                     html.Ol([html.Li(x) for x in setup], className="chain"),
                     html.H3("2. While trading, on every hourly bar"),
                     html.Ol([html.Li([html.Span(text), *[html.Div([html.Strong(w), " ", t], className="branch") for w, t in br]])
                              for text, br in loop], className="loop")),
            _section("rules", "The rules, in the order a trade lives",
                     html.P("Each rule is stated once. Numbers follow your current settings.", className="note"),
                     *[html.Div([html.H3(t), html.Ul([html.Li(x) for x in items])], className="rule-group") for t, items in rules]),
            html.Section([html.H2("Not real yet"),
                          html.P("Placeholders and parts not built. Results that depend on them should be read with that in mind.",
                                 className="note"),
                          html.Ul([html.Li([html.Strong("Interest rates"), f" are constant placeholders, not data: {rate_text} (% a year). "
                                            f"Idle cash earns {s['cash_pct']:.2f}% while USD carry uses {usd:.2f}%."]),
                                   html.Li([html.Strong("The Carry trend filter"), " that splits carry into separate trades is a placeholder rule."]),
                                   html.Li([html.Strong("The bid/ask spread"), " isn't modelled separately; slippage and the transaction cost stand in for it."]),
                                   html.Li([html.Strong("1-hour bars only."), " The 4-hour and daily timeframes aren't built."])])],
                         id="notreal", className="card warn"),
        ]),
    ])
