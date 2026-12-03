"""Further directions: ideas the project could take next, written up but not built. First, margin interest."""
from dash import html

from .. import compute
from .. import theme as T
from ..components import card, page, signed, simple_table

RATES = (1.0, 5.0)   # % a year: a broker's markup on the rollover; roughly the USD rate paid on borrowed money


def _bullets(items) -> html.Ul:
    return html.Ul([html.Li(x) for x in items], className="bullets")


def _by_strategy(run) -> list[list]:
    """Each strategy's trades, hours held and expected return per trade in the estimation period (trade-weighted over
    its pairs), and what margin interest at each rate would take from a trade held that long."""
    r = run.result
    est = r["est"]
    rows = []
    for k in r["keys"]:
        st = compute.STRATEGIES[k]
        mine = est[est["Asset"].str.startswith(f"{st.short} · ") & (est["n_trades"] > 0)]
        n = float(mine["n_trades"].sum())
        if not n:
            continue
        hours = float((mine["avg_hours"] * mine["n_trades"]).sum() / n)
        edge = float((mine["excess_ret"] * mine["n_trades"]).sum() / n) * 1e4
        costs = [rate / 100 * hours / 8760 * 1e4 for rate in RATES]
        rows.append([st.name, f"{int(n):,}", T.num(hours, 0), signed(T.num(edge, 1, signed=True), edge),
                     *[T.num(c, 1) for c in costs], signed(T.num(edge - costs[-1], 1, signed=True), edge - costs[-1])])
    return rows


def layout(run):
    s = run.settings
    lev = float(s["leverage_cap"])
    rows = _by_strategy(run)
    usd = run.result["cash"]["sim"] * 100
    return page(
        "Further directions",
        "Ideas the project could take next, written up but not built: what each would change, and what it would "
        "likely do to the results.",
        card("Margin interest",
             html.H3("What the simulation assumes now"),
             _bullets([
                 "Each position earns or pays carry: the gap between its two currencies' policy rates, on its notional, "
                 "for every hour it is held.",
                 "Idle equity earns the USD policy rate. The equity set aside as margin earns nothing, and the estimates "
                 "charge every trade for that lost interest.",
                 f"Borrowing to reach the {lev:g}× leverage cap costs nothing beyond that rate gap: positions are "
                 "financed at the central banks' own rates, as a bank trading with another bank would be.",
             ]),
             html.H3("What margin interest would add"),
             _bullets([
                 "A broker lends the part of the book that equity doesn't cover, and charges for it. At "
                 f"{lev:g}× leverage, up to {(1 - 1 / lev) * 100:.0f}% of each position is borrowed.",
                 "It can be charged as interest on the borrowed amount (a reference rate plus the broker's spread), or, "
                 "as FX brokers usually do, as a markup taken off the overnight rollover on every position held through "
                 "5 pm New York (three nights' worth on Wednesdays, for the weekend).",
                 "Either way it is a cost that grows with the time a position is held: about notional × rate × hours "
                 "held ÷ 8,760 for a yearly rate. Unlike the rate gap, it is paid on longs and shorts alike.",
             ]),
             html.H3("How it would change the strategies"),
             _bullets([
                 "It falls hardest on what holds longest. Carry, time-series momentum, value and the carry-momentum "
                 "ranking hold for days to weeks; MACD and SMA × MACD for hours to days. Day-open bands closes an hour "
                 "before 5 pm New York every day, so it would pay no overnight markup at all.",
                 "Carry would be hit twice: its whole edge is the rate gap it earns, and the markup comes straight off "
                 "that gap. Pairs whose gap sits just above the 0.5-point entry threshold would stop paying, so the "
                 "threshold would have to rise by the markup.",
                 "Fewer strategy–pairs would pass the estimation filter, since each trade's expected return would carry "
                 "the financing too, and the optimizer would lean towards shorter holds.",
                 "The best-Sharpe and highest-return objectives hold the book at the leverage cap because leverage is "
                 "free here. With margin interest, borrowing would only pay where a signal's expected return beats the "
                 "margin rate, so the book would sit below the cap more often.",
                 "In a book that is only partly invested, idle cash earning the USD rate would offset part of what "
                 "the borrowed money costs.",
             ]),
             html.H3("What it would cost each strategy, from this run"),
             simple_table(["Strategy", "Trades (estimation)", "Hours held per trade",
                           "Expected per trade, after costs and cash (bp)",
                           f"Margin interest per trade at {RATES[0]:g}% a year (bp)",
                           f"at {RATES[1]:g}% a year (bp)", f"Left at {RATES[1]:g}% (bp)"], rows,
                          right=[1, 2, 3, 4, 5, 6]) if rows else html.P("No strategy made trades in the estimation "
                                                                        "period.", className="note"),
             html.H3("What building it would take"),
             _bullets([
                 "A margin rate (or a markup over the rate gap) in Settings.",
                 "The charge every hour on the borrowed notional in the account, next to carry and cash interest.",
                 "The same charge in each strategy's backtest and in the estimates, so tuning and the optimizer see it.",
                 "A line for it in the P&L split, beside carry and interest.",
             ]),
             note=f"Basis points of notional per trade, averaged over each strategy's pairs and weighted by trades. "
                  f"{RATES[0]:g}% a year stands for a broker's markup on the rollover; {RATES[1]:g}% for paying about "
                  f"the USD rate on borrowed money (it averaged {usd:.2f}% over the simulation). Both assume the whole "
                  f"position is financed; at {lev:g}× only part of it is. An illustration: margin interest is not in "
                  f"the simulation."),
    )
