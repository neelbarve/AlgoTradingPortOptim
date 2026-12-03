"""Trades: every trade, and every order sent to market (fill). Each table has filters and a CSV download of the rows
it shows; a chart click elsewhere can open the trade list on the trades it picked (?signals=...)."""
import pandas as pd
from dash import Input, Output, State, dcc, html, no_update

from .. import charts
from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, data_table, formula, metric, page, pnl, tiles

TRIP_COLUMNS = [("asset", "Strategy · pair", "text"), ("side", "Side", "side"), ("entry_time", "Entry", "text"),
                ("exit_time", "Exit", "text"), ("hours_held", "Hours", "num"), ("entry_price", "Entry price", "num"),
                ("exit_price", "Exit price", "num"), ("avg_cost", "Average cost", "num"),
                ("exit_reason", "Exit reason", "text"),
                ("peak_notional", "Largest size", "money"), ("price_pnl", "Price P&L", "pnl"),
                ("carry", "Carry", "pnl"), ("costs", "Costs", "money"), ("net_pnl", "Net P&L", "pnl")]
FILL_COLUMNS = [("time", "Time (UTC)", "text"), ("pair", "Pair", "text"), ("side", "Side", "side"),
                ("notional", "Notional", "money"), ("price", "Price", "num"), ("slippage", "Slippage", "money"),
                ("commission", "Transaction cost", "money"), ("reason", "Reason", "text")]
RESULTS = [{"label": "Made money", "value": "won"}, {"label": "Lost money", "value": "lost"}]


# ---- The tables' rows ---------------------------------------------------------------------------------------
def trip_frame(run) -> pd.DataFrame:
    """The portfolio's trades as the trade list shows them, with each one's signal (signal_ref) for chart picks."""
    trips = run.result["sim"]["round_trips"].copy()
    trips["signal_ref"] = compute.trip_signals(run)
    trips["id"] = trips.index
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
    return trips


def fill_frame(run) -> pd.DataFrame:
    fills = run.result["sim"]["fills"].copy()
    fills["id"] = fills.index
    if len(fills):
        fills["time"] = fills["time"].dt.strftime("%Y-%m-%d %H:%M")
        fills["pair"] = fills["pair"].map(T.pair_name)
        fills["price"] = fills["price"].round(4)
        for c in ("notional", "slippage", "commission"):
            fills[c] = fills[c].round(2)
    return fills


def filter_trips(df: pd.DataFrame, assets=None, side=None, result=None, exits=None, picked=None) -> pd.DataFrame:
    keep = pd.Series(True, index=df.index)
    if assets:
        keep &= df["asset"].isin(assets)
    if side:
        keep &= df["side"] == side
    if result == "won":
        keep &= df["net_pnl"] > 0
    elif result == "lost":
        keep &= df["net_pnl"] <= 0
    if exits:
        keep &= df["exit_reason"].isin(exits)
    if picked:
        keep &= df["signal_ref"].isin(picked)
    return df[keep]


def filter_fills(df: pd.DataFrame, pairs=None, side=None, reasons=None) -> pd.DataFrame:
    keep = pd.Series(True, index=df.index)
    if pairs:
        keep &= df["pair"].isin(pairs)
    if side:
        keep &= df["side"] == side
    if reasons:
        keep &= df["reason"].isin(reasons)
    return df[keep]


# ---- The page ---------------------------------------------------------------------------------------------
def _control(label: str, dropdown) -> html.Label:
    return html.Label([label, dropdown], className="control")


def _count(shown: int, total: int, noun: str) -> str:
    return f"{total:,} {noun}" if shown == total else f"Showing {shown:,} of {total:,} {noun}"


def picked_note(picked: list[str], shown: int):
    if not picked:
        return None
    what = "trade" if shown == 1 else "trades"
    return html.Div([html.Span(f"Showing the {shown:,} {what} picked on a chart "
                               f"({len(picked):,} signal{'s' if len(picked) != 1 else ''})."),
                     html.Button("Show every trade", id="tr-show-all", className="button small")],
                    className="picked-note")


def layout(run, query=None):
    sim = run.result["sim"]
    st = compute.summary(run)["stats"]
    ctx = F.context(run.settings, "portfolio")
    trips, fills = trip_frame(run), fill_frame(run)
    exits = sim["round_trips"]["exit_reason"].value_counts()
    reasons = sim["fills"]["reason"].value_counts()
    picked = charts.query_refs(query)  # the signals a click on Home's chart picked
    shown = filter_trips(trips, picked=picked)

    trip_controls = html.Div(className="controls table-controls", children=[
        _control("Strategy · pair", dcc.Dropdown(id="tr-f-asset", options=sorted(trips["asset"].unique()) if len(trips) else [],
                                                 multi=True, placeholder="Every strategy–pair")),
        _control("Side", dcc.Dropdown(id="tr-f-side", options=[{"label": "Long", "value": "long"},
                                                               {"label": "Short", "value": "short"}], placeholder="Long and short")),
        _control("Result", dcc.Dropdown(id="tr-f-result", options=RESULTS, placeholder="Wins and losses")),
        _control("Exit reason", dcc.Dropdown(id="tr-f-exit", options=sorted(trips["exit_reason"].unique()) if len(trips) else [],
                                             multi=True, placeholder="Every exit")),
        html.Div([html.Span(_count(len(shown), len(trips), "trades"), id="tr-trips-count", className="table-count"),
                  html.Button("Download CSV", id="tr-trips-csv", className="button")], className="table-actions"),
    ])
    fill_controls = html.Div(className="controls table-controls", children=[
        _control("Pair", dcc.Dropdown(id="tr-g-pair", options=sorted(fills["pair"].unique()) if len(fills) else [], multi=True,
                                      placeholder="Every pair")),
        _control("Side", dcc.Dropdown(id="tr-g-side", options=[{"label": "Buy", "value": "buy"}, {"label": "Sell", "value": "sell"}],
                                      placeholder="Buys and sells")),
        _control("Reason", dcc.Dropdown(id="tr-g-reason", options=sorted(fills["reason"].unique()) if len(fills) else [],
                                        multi=True, placeholder="Every reason")),
        html.Div([html.Span(_count(len(fills), len(fills), "fills"), id="tr-fills-count", className="table-count"),
                  html.Button("Download CSV", id="tr-fills-csv", className="button")], className="table-actions"),
    ])
    return page(
        "Trades",
        "A trade is one strategy's position on one pair, from the fill that opened it to the fill that closed it; win "
        "rate and P&L are measured on trades. A fill is one order sent to market, and costs are charged per fill. "
        "P&L is after slippage and transaction costs. Pick filters above a table, or type in the row under its headers; "
        "click a column to sort. Download CSV saves the rows the table shows, every page of them.",
        tiles([("Trades", f"{st['trades']:,}"),
               (metric("Win rate", "win_rate", ctx), "—" if not st["trades"] else f"{st['win_rate'] * 100:.0f}%"),
               (metric("Profit factor", "profit_factor", ctx), T.num(st["profit_factor"])), (metric("Average win", "avg_win", ctx), pnl(st["avg_win"])),
               (metric("Average loss", "avg_loss", ctx), pnl(st["avg_loss"])), (metric("Net P&L per trade", "expectancy", ctx), pnl(st["expectancy"])),
               (metric("Average hours held", "avg_hours", ctx), T.num(st["avg_hours"], 0))], min_width=150),
        card("Orders sent to market",
             fill_controls,
             data_table(fills, FILL_COLUMNS, id="tr-fills"),
             dcc.Download(id="tr-fills-dl"),
             extra=f"{len(fills):,} fills: " + ", ".join(f"{n:,} {k}" for k, n in reasons.items())),
        card("Trade list",
             trip_controls,
             html.Div(picked_note(picked, len(shown)), id="tr-picked-note"),
             dcc.Store(id="tr-picked", data=picked), dcc.Store(id="tr-scrolled"),
             data_table(shown, TRIP_COLUMNS, id="tr-trips"),
             dcc.Download(id="tr-trips-dl"),
             extra=["Exits: " + ", ".join(f"{n:,} by {k}" for k, n in exits.items())
                    + " · Average cost is the break-even price just before the exit ", formula("avg_cost", ctx)],
             id="tr-trade-list"),
    )


# The trade list sits under the orders: bring it into view when a chart click on the Overview picked trades.
SCROLL_TO_TRADES = """
function (picked) {
    if (picked && picked.length) {
        var el = document.getElementById("tr-trade-list");
        if (el) { setTimeout(function () { el.scrollIntoView({behavior: "smooth", block: "start"}); }, 60); }
    }
    return picked ? picked.length : 0;
}
"""


def _csv(rows, columns, name: str) -> dict:
    """The rows a table shows (after its filters and sort), its visible columns under their headers. A byte-order mark
    up front, so Excel reads the middle dot in "Carry · USD/JPY" right."""
    df = pd.DataFrame(rows or [], columns=[f for f, _, _ in columns])
    df = df[[f for f, _, _ in columns]].rename(columns={f: h for f, h, _ in columns})
    return dcc.send_string("﻿" + df.to_csv(index=False), name)


def register(app):
    app.clientside_callback(SCROLL_TO_TRADES, Output("tr-scrolled", "data"), Input("tr-picked", "data"))

    @app.callback(Output("tr-trips", "data"), Output("tr-trips", "page_current"), Output("tr-trips-count", "children"),
                  Output("tr-picked-note", "children"),
                  Input("tr-f-asset", "value"), Input("tr-f-side", "value"), Input("tr-f-result", "value"),
                  Input("tr-f-exit", "value"), Input("tr-picked", "data"), State("active", "data"), prevent_initial_call=True)
    def trip_rows(assets, side, result, exits, picked, active):
        run = compute.ensure(active)
        if not run.done:
            return no_update, no_update, no_update, no_update
        trips = trip_frame(run)
        shown = filter_trips(trips, assets, side, result, exits, picked)
        return (shown.to_dict("records"), 0, _count(len(shown), len(trips), "trades"),
                picked_note(picked or [], len(filter_trips(trips, picked=picked))))

    @app.callback(Output("tr-picked", "data"), Input("tr-show-all", "n_clicks"), prevent_initial_call=True)
    def show_all(n):
        return [] if n else no_update

    @app.callback(Output("tr-fills", "data"), Output("tr-fills", "page_current"), Output("tr-fills-count", "children"),
                  Input("tr-g-pair", "value"), Input("tr-g-side", "value"), Input("tr-g-reason", "value"),
                  State("active", "data"), prevent_initial_call=True)
    def fill_rows(pairs, side, reasons, active):
        run = compute.ensure(active)
        if not run.done:
            return no_update, no_update, no_update
        fills = fill_frame(run)
        shown = filter_fills(fills, pairs, side, reasons)
        return shown.to_dict("records"), 0, _count(len(shown), len(fills), "fills")

    @app.callback(Output("tr-trips-dl", "data"), Input("tr-trips-csv", "n_clicks"), State("tr-trips", "derived_virtual_data"),
                  prevent_initial_call=True)
    def trips_csv(n, rows):
        return _csv(rows, TRIP_COLUMNS, "trades.csv") if n else no_update

    @app.callback(Output("tr-fills-dl", "data"), Input("tr-fills-csv", "n_clicks"), State("tr-fills", "derived_virtual_data"),
                  prevent_initial_call=True)
    def fills_csv(n, rows):
        return _csv(rows, FILL_COLUMNS, "orders.csv") if n else no_update
