"""Trades: every trade and every fill."""
from .. import compute
from .. import theme as T
from ..components import card, data_table, page, tiles


def layout(run):
    sim = run.result["sim"]
    st = compute.summary(run)["stats"]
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
        for c in ("peak_notional", "price_pnl", "net_pnl"):
            trips[c] = trips[c].round(0)
        for c in ("carry", "costs"):
            trips[c] = trips[c].round(1)
    if len(fills):
        fills["time"] = fills["time"].dt.strftime("%Y-%m-%d %H:%M")
        fills["pair"] = fills["pair"].map(T.pair_name)
        fills["notional"] = fills["notional"].round(0)
        fills["price"] = fills["price"].round(4)
        for c in ("slippage", "commission"):
            fills[c] = fills[c].round(2)

    return page(
        "Trades",
        "A trade is one strategy's position on one pair, from the fill that opened it to the fill that closed it; win "
        "rate and P&L are measured on trades. A fill is one order sent to market, and costs are charged per fill. "
        "P&L is after slippage and transaction costs. Click a column to sort; type in the row under the headers to filter.",
        tiles([("Trades", f"{st['trades']:,}"),
               ("Win rate", "—" if not st["trades"] else f"{st['win_rate'] * 100:.0f}%"),
               ("Profit factor", T.num(st["profit_factor"])), ("Average win", T.money(st["avg_win"])),
               ("Average loss", T.money(st["avg_loss"])), ("Net P&L per trade", T.money(st["expectancy"], signed=True)),
               ("Average hours held", T.num(st["avg_hours"], 0))], min_width=150),
        card("Trade list",
             data_table(trips, [("asset", "Strategy · pair", "text"), ("side", "Side", "text"), ("entry_time", "Entry", "text"),
                                ("exit_time", "Exit", "text"), ("hours_held", "Hours", "num"), ("entry_price", "Entry price", "num"),
                                ("exit_price", "Exit price", "num"), ("exit_reason", "Exit reason", "text"),
                                ("peak_notional", "Largest size ($)", "num"), ("price_pnl", "Price P&L ($)", "num"),
                                ("carry", "Carry ($)", "num"), ("costs", "Costs ($)", "num"), ("net_pnl", "Net P&L ($)", "num")]),
             extra="Exits: " + ", ".join(f"{n:,} by {k}" for k, n in exits.items())),
        card("Order blotter",
             data_table(fills, [("time", "Time (UTC)", "text"), ("pair", "Pair", "text"), ("side", "Side", "text"),
                                ("notional", "Notional ($)", "num"), ("price", "Price", "num"), ("slippage", "Slippage ($)", "num"),
                                ("commission", "Transaction cost ($)", "num"), ("reason", "Reason", "text")]),
             extra=f"{len(fills):,} fills: " + ", ".join(f"{n:,} {k}" for k, n in reasons.items())),
    )
