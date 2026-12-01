"""Trades: every trade, and every order sent to market (fill)."""
from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, data_table, formula, metric, page, tiles


def layout(run):
    sim = run.result["sim"]
    st = compute.summary(run)["stats"]
    ctx = F.context(run.settings, "portfolio")
    trips = sim["round_trips"].copy()
    fills = sim["fills"].copy()
    exits = trips["exit_reason"].value_counts()
    reasons = fills["reason"].value_counts()

    if len(trips):
        trips["asset"] = trips["asset"].map(T.asset_name)
        for c in ("entry_time", "exit_time"):
            trips[c] = trips[c].dt.strftime("%Y-%m-%d %H:%M")
        trips["hours_held"] = trips["hours_held"].round(0)
        for c in ("entry_price", "exit_price"):
            trips[c] = trips[c].round(4)
        trips["avg_cost"] = trips["avg_cost"].round(5)
        for c in ("peak_notional", "price_pnl", "carry", "costs", "net_pnl"):
            trips[c] = trips[c].round(2)
    if len(fills):
        fills["time"] = fills["time"].dt.strftime("%Y-%m-%d %H:%M")
        fills["pair"] = fills["pair"].map(T.pair_name)
        fills["price"] = fills["price"].round(4)
        for c in ("notional", "slippage", "commission"):
            fills[c] = fills[c].round(2)

    return page(
        "Trades",
        "A trade is one strategy's position on one pair, from the fill that opened it to the fill that closed it; win "
        "rate and P&L are measured on trades. A fill is one order sent to market, and costs are charged per fill. "
        "P&L is after slippage and transaction costs. Click a column to sort; type in the row under the headers to filter.",
        tiles([("Trades", f"{st['trades']:,}"),
               (metric("Win rate", "win_rate", ctx), "—" if not st["trades"] else f"{st['win_rate'] * 100:.0f}%"),
               (metric("Profit factor", "profit_factor", ctx), T.num(st["profit_factor"])), (metric("Average win", "avg_win", ctx), T.money(st["avg_win"])),
               (metric("Average loss", "avg_loss", ctx), T.money(st["avg_loss"])), (metric("Net P&L per trade", "expectancy", ctx), T.money(st["expectancy"], signed=True)),
               (metric("Average hours held", "avg_hours", ctx), T.num(st["avg_hours"], 0))], min_width=150),
        card("Trade list",
             data_table(trips, [("asset", "Strategy · pair", "text"), ("side", "Side", "text"), ("entry_time", "Entry", "text"),
                                ("exit_time", "Exit", "text"), ("hours_held", "Hours", "num"), ("entry_price", "Entry price", "num"),
                                ("exit_price", "Exit price", "num"), ("avg_cost", "Average cost", "num"),
                                ("exit_reason", "Exit reason", "text"),
                                ("peak_notional", "Largest size", "money"), ("price_pnl", "Price P&L", "money"),
                                ("carry", "Carry", "money"), ("costs", "Costs", "money"), ("net_pnl", "Net P&L", "money")]),
             extra=["Exits: " + ", ".join(f"{n:,} by {k}" for k, n in exits.items())
                    + " · Average cost is the break-even price just before the exit ", formula("avg_cost", ctx)]),
        card("Orders sent to market",
             data_table(fills, [("time", "Time (UTC)", "text"), ("pair", "Pair", "text"), ("side", "Side", "text"),
                                ("notional", "Notional", "money"), ("price", "Price", "num"), ("slippage", "Slippage", "money"),
                                ("commission", "Transaction cost", "money"), ("reason", "Reason", "text")]),
             extra=f"{len(fills):,} fills: " + ", ".join(f"{n:,} {k}" for k, n in reasons.items())),
    )
