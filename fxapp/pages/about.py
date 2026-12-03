"""About: what the system is, how it works, every rule once, and what isn't real yet.

Everything is written from the current settings, so the page always describes the run on the
other pages.
"""
import numpy as np
from dash import dcc, get_asset_url, html

from .. import compute
from .. import diagrams as D
from .. import formulas as F
from .. import theme as T
from ..components import formula
from fxsim.config import AFFILIATION, FOUNDERS, HOUR_VOL_DAYS, VOL_WINDOW
from fxsim.data import currencies
from fxsim.measures import MEASURES
from fxsim.optimizer import OBJECTIVES


def _section(id_, title, *children):
    return html.Section([html.H2(title), *children], id=id_, className="card")


def _diagram(svg: str) -> dcc.Markdown:
    """An SVG from diagrams.py, inline so the page's theme colours reach it."""
    return dcc.Markdown(svg, dangerously_allow_html=True, className="diagram")


# The project on one picture (drawn by the project's architecture tool), with a line per layer.
LAYERS = [
    ["Data", "Hourly candles from 2015 (9 pairs), with the data source's missing hours drawn in; days end at the New "
             "York close; policy rates, CPI for 10 economies with US release times, VIX, CME futures volume, live news "
             "(8 feeds and GDELT)"],
    ["Feature store", "Momentum, reversal, carry, inflation gap, CPI surprise, VIX, volume-implied volatility, "
                      "cointegration pressure, news mentions and tone: one daily row per pair, known before the day"],
    ["Models", "Walk-forward signal model (daily bias), GARCH per pair (volatility, correlations), HAR volume-implied "
               "volatility, Engle-Granger cointegration"],
    ["Strategies", "SMA, MACD, carry, SMA × MACD, sharp moves, time-series momentum, carry-momentum ranking, value, "
                   "day-open bands, pairs trading"],
    ["Portfolio and risk", "Tuning then freezing, estimation, the optimizer's sizing, rebalancing checks (clock and "
                           "each US CPI), the GARCH book, stress tests"],
    ["Execution", "Spread and slippage costs, commission, trailing stops and take-profits, rollover interest, "
                  "margin and leverage limits"],
    ["Outputs", "The Dash app"],
]
REBALANCE_MATH = "**When.** A check falls every $h$ hours of clock time (now <<h>>). It acts only if, since the previous check, a signal opened or closed or leverage drifted above the cap; otherwise nothing trades. Exits, stops and take-profits never wait for a check.\n\n**What it weighs.** The open signals $i$ of strategy–pairs whose estimate is above zero, each with\n\n- $\\mu_i$: expected return per trade, after costs and the cash its margin gives up; $\\sigma_i$: standard deviation per trade; $d_i$: downside deviation per trade\n- $E_{c,i}$: its exposure to each non-USD currency $c$: $+1$ long, $-1$ short, $0$ otherwise\n\nOn one pair only the side with the higher $\\mu$ may be held. Weights are notional ÷ equity, $w_i \\ge 0$, and trades are treated as independent:\n\n$$R(w) = \\sum_i w_i \\mu_i, \\qquad S(w) = \\sqrt{\\sum_i w_i^2 \\sigma_i^2}$$\n\nwith the limits $\\sum_i w_i \\le L$ and $\\left|\\sum_i E_{c,i}\\, w_i\\right| \\le X$ for every currency (now $L$ = <<L>>, $X$ = <<X>>).\n\n**The objective** (now: <<objective>>).\n\n- Best Sharpe, $\\max R/S$: with independent trades the best mix is $x_i = \\mu_i / \\sigma_i^2$, scaled as far as the limits allow: $w = k\\,x$, $\\; k = \\min\\!\\left(L \\big/ \\sum_i x_i,\\; X \\big/ \\max_c \\left|\\sum_i E_{c,i}\\, x_i\\right|\\right)$.\n- Best Sortino: the same with $x_i = \\mu_i / d_i^2$.\n- Highest expected return: $\\max_w R(w)$ within the limits, a linear program: the cap goes to the best signals, as far as the currency limit lets each go.\n- Most reward under a risk cap: $\\max_w R(w) - \\sum_i s_i \\left|w_i - w_i^0\\right|$ subject to $S(w) \\le \\rho$ and the limits, where $w^0$ is what is held and $s_i$ the slippage per unit resized (a new position's entry cost is already in $\\mu_i$).\n- Least risk above a reward floor: $\\min_w S(w)$ subject to $R(w) - \\text{cost} \\ge r_{\\min}$ and the limits; if nothing reaches the floor, the positions are kept and the check is flagged.\n\n**Trading the weights.** With equity $V$, signal $i$'s target notional is $w_i V$. A held position is left alone when $\\left|w_i V - n_i\\right| < m\\,V$, $n_i$ being its notional now (now $m$ = <<m>>% of equity). The changes on one pair net into a single order, whose commission and slippage are shared among the signals that changed.\n\n**Between checks.** <<between>>"


def _rebalance_math(s, objective) -> dcc.Markdown:
    between = ("Capital freed by exits buys new signals at the next bar's open, shared in proportion to "
               r"$\mu_i / \sigma_i^2$ within the same limits; the next check re-optimizes everything."
               if s["enter_between"] else "Every new signal waits for the next check.")
    body = (REBALANCE_MATH.replace("<<h>>", T.hours(s["rebalance_hours"])).replace("<<L>>", f"{s['leverage_cap']:g}")
            .replace("<<X>>", f"{s['expo_cap']:g}").replace("<<m>>", f"{s['min_trade_pct']:g}")
            .replace("<<objective>>", objective[0].lower() + objective[1:]).replace("<<between>>", between))
    return dcc.Markdown(body, mathjax=True, className="markdown")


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
    quotes = sorted({currencies(p)[1] for p in s["pairs"]} - {"USD"})  # profits earned in these convert to USD

    def frozen(k):
        return r["frozen"][k][0] if r and k in r["frozen"] else "frozen after tuning"

    founders = [html.Div([html.Span(f["name"], className="founder-name"), html.Span(f["about"], className="founder-about") if f["about"] else None],
                         className="founder") for f in FOUNDERS]
    settings_rows = [
        ("Market", f"{pairs} (the pairs with data)"),
        ("Signals", ", ".join(names) or "none selected"),
        ("Sizing", f"{objective}; checks every {T.hours(s['rebalance_hours'])} and after each US CPI release; "
                   f"{'new signals can enter between checks' if s['enter_between'] else 'every entry waits for a check'}; "
                   f"leverage capped at {s['leverage_cap']:g}×"),
        ("Risk control", f"{stop}; net exposure per currency capped at {s['expo_cap']:g}× equity"),
        ("Costs", f"{s['commission_pct']:g}% per fill plus slippage that follows the hour of the day"),
        ("Validation", f"walk-forward's pick on the last {s['train_months']} months of tuning ({s['tune_from']} to {s['tune_to']}), "
                       f"estimates from {s['est_from']} to {s['est_to']}, simulation {s['sim_from']} to {s['sim_to']}"),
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
        ("Data", ["Hourly candles. An hour the data source has no trade in is drawn in, real data first (the Data page counts "
                  "them); only hours present for every pair are kept, so all pairs share one clock. A day runs from one "
                  "5 pm New York close to the next.",
                  "There are no bars on weekends or holidays (Christmas, New Year's Day), so nothing is signalled or traded then.",
                  "Across a gap, the next return runs from the last close; carry and cash interest accrue for the hours the market was shut."]),
        ("Signals", signals),
        ("Tuning", [[f"A fixed grid per strategy is backtested over {s['tune_from']} to {s['tune_to']} on the pairs it trades, pooled at "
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
        ("Getting money", ["Only strategy–pairs with a positive estimate qualify, and only they send signals. The others' "
                           "signals never reach the portfolio, so they can't trigger a check or change anything.",
                           ("A new signal is bought at the next check, or earlier, at the next bar's open, when exits since the last "
                            "check have freed capital. Several new signals share it by return ÷ variance.") if s["enter_between"] else
                           "A new signal is bought at the next check, at that bar's open. If it has closed by then, it is never traded.",
                           "On one pair, only the side with the higher estimate may be held.",
                           [f"Size = the objective's weight × equity ({objective[0].lower() + objective[1:]} ", formula("objective", ctx),
                            "). Best Sharpe, best Sortino and highest expected return hold at the leverage cap; the risk-capped "
                            "and reward-floor objectives also charge the cost of resizing held positions. If an objective can't "
                            "be met, positions are kept and the rebalance is flagged."]]),
        ("Rebalancing", [f"A check runs every {T.hours(s['rebalance_hours'])} of clock time from midnight UTC, at the first bar at or "
                         "after each time, and one more on the first bar after each US CPI release (8:30 New York).",
                         f"It does nothing unless, since the previous check, a signal opened or closed or leverage drifted more than {s['min_trade_pct']:g}% of equity above "
                         "the cap, and then re-optimizes every open signal.",
                         f"Limits: total notional ≤ {s['leverage_cap']:g}× equity; each non-USD currency ≤ {s['expo_cap']:g}×. Resizes "
                         f"under {s['min_trade_pct']:g}% of equity are skipped. One net order per pair."]),
        ("Exits and stops", ["A strategy exit fills at the next bar's open.",
                             (f"The trailing stop sits {s['trail_pct']:g}% behind the best price since entry, using earlier bars only. "
                              "It fills at the stop, or at the open when a bar gaps past it.") if s["trail_pct"] > 0 else
                             "No trailing stop is set; positions close only on the strategy's exit signal.",
                             (f"Take-profit {s['target_pct']:g}% from entry; if one bar reaches both stop and target, the stop fills.")
                             if s["target_pct"] > 0 else "Take-profit is off.",
                             "After a stop, the strategy stays flat until its signal changes.",
                             "These are the general stops; a strategy can set its own in Settings."]),
        ("Costs on every fill", [f"Transaction cost: {s['commission_pct']:g}% of the traded notional.",
                                 f"Slippage: {s['slip_vol_mult']:g} × the volatility expected for that hour (the standard deviation of "
                                 f"the previous {VOL_WINDOW} hourly returns × an hour-of-day factor from that hour's last "
                                 f"{HOUR_VOL_DAYS} occurrences)."]
         + ([f"A round trip costs about {rt:.1f} basis points on average."] if rt is not None else [])),
        ("The account", [f"It starts with {T.money(s['capital'])}; margin = 1 ÷ the leverage cap. The caps are checked at rebalances "
                         "only, and there are no margin calls.",
                         "Interest rates are each central bank's policy rate as it was, changing on the day each decision took "
                         "effect (the Data page charts them). Idle equity earns the USD rate. Carry accrues on notional at the "
                         "gap between the pair's two rates, for the time held, weekends included. "
                         + (f"{' and '.join(quotes)} profits convert to USD at the current rate." if quotes else
                            "Every pair is quoted in USD, so profits need no conversion."),
                         ["Equity = capital + price P&L + carry + interest − slippage − transaction costs, every hour. Drawdown runs "
                          "from the highest equity so far, with the starting capital as the first high ", formula("drawdown", ctx), "."]]),
        ("Positions and the optimizer's worth", [
            ["A position is one signal's life, however often it is resized, dropped or bought back. Its average cost is the "
             "break-even price: what was paid, plus adds, minus what sales took out, with costs and carry, per unit held ",
             formula("avg_cost", ctx), "."],
            ["A sale, a cut or a close, realizes the sold units' share of the position's P&L so far, less its own cost ",
             formula("sale_pnl", ctx), ". A signal's sales add up to its P&L."],
            ["The Optimizer page compares the portfolio with a blind book: the same signals in the same account, each bought "
             "at its own fill, with the leverage cap split equally among the signals open and reset whenever one opens or "
             "closes ", formula("blind_book", ctx), "."]]),
    ]
    toc = [("what", "What this is"), ("glance", "The project at a glance"), ("settings", "Your current settings"),
           ("how", "How it works"), ("rebalancing", "Rebalancing, in symbols"), ("rules", "The rules")]
    return html.Div(className="page about", children=[
        html.Nav([html.Span("On this page", className="toc-head")] + [html.A(t, href=f"#{i}") for i, t in toc],
                 className="toc", **{"aria-label": "On this page"}),
        html.Div(className="about-body", children=[
            _section("what", "About",
                     html.P("A multi-strategy currency portfolio. Trend-following and carry-trade signals run on the major FX pairs at "
                            "the 1-hour timeframe. Every open trade is treated as a portfolio asset, and a leveraged margin account "
                            "decides how much of each to hold.", className="lead"),
                     html.Div(founders, className="founders"), html.P(AFFILIATION, className="note")),
            _section("glance", "The project at a glance",
                     html.P("Data at the bottom, every layer reading the one below, the app at the top.", className="note"),
                     html.Img(src=get_asset_url("architecture.png"), alt="Layered diagram of the project, from data to the app",
                              style={"width": "100%", "height": "auto"}),
                     html.Table([html.Tbody([html.Tr([html.Th(a, scope="row"), html.Td(b)]) for a, b in LAYERS])],
                                className="table layers")),
            _section("settings", "Your current settings",
                     html.Dl([x for k, v in settings_rows for x in (html.Dt(k), html.Dd(v))], className="facts"),
                     dcc.Link("Change in Settings", href="/settings")),
            _section("how", "How it works",
                     html.H3("1. Before trading, done once"),
                     _diagram(D.setup(s, [compute.STRATEGIES[k].short for k in s["strategies"] if k in compute.STRATEGIES])),
                     html.H3("2. While trading, on every hourly bar"),
                     _diagram(D.loop(s)),
                     html.P("Diamonds are questions; follow yes or no. Exits and stop-losses never wait for a rebalance check.",
                            className="note")),
            _section("rebalancing", "Rebalancing, in symbols",
                     html.P("How a check turns the open signals into positions. The symbols stand for your current "
                            "settings, shown beside them.", className="note"),
                     _rebalance_math(s, objective)),
            _section("rules", "The rules, in the order a trade lives",
                     html.P("Each rule is stated once. Numbers follow your current settings.", className="note"),
                     *[html.Div([html.H3(t), html.Ul([html.Li(x) for x in items])], className="rule-group") for t, items in rules]),
        ]),
    ])
