"""Architecture: the whole project on one picture (drawn by tools/make_architecture.py), with a line per layer."""
from dash import get_asset_url, html

from ..components import card, page, simple_table

LAYERS = [
    ["Data", "Hourly candles from 2015 (9 pairs), with HistData's missing hours drawn in; days end at the New York "
             "close; policy rates, CPI for 10 economies with US release times, VIX, CME futures volume, live news "
             "(8 feeds and GDELT)"],
    ["Feature store", "Momentum, reversal, carry, inflation gap, CPI surprise, VIX, volume-implied volatility, "
                      "cointegration pressure, news mentions and tone: one daily row per pair, known before the day"],
    ["Models", "Walk-forward signal model (daily bias), GARCH per pair (volatility, correlations), HAR volume-implied "
               "volatility, Engle-Granger cointegration"],
    ["Strategies", "SMA, MACD, carry, SMA×MACD, research strategies (momentum, carry-momentum, value), day-open "
                   "bands, pairs trading"],
    ["Portfolio and risk", "Tuning then freezing, estimation, the optimizer's sizing, rebalancing checks (clock and "
                           "each US CPI), the GARCH book, stress tests"],
    ["Execution", "Spread and slippage costs, commission, trailing stops and take-profits, rollover interest, "
                  "margin and leverage limits"],
    ["Outputs", "Equity, trades and orders, P&L by pair and month, validation, this app and the reports"],
]


def layout(run):
    return page(
        "Architecture",
        "The project at a glance: data at the bottom, every layer reading the one below, results at the top.",
        card(None, html.Img(src=get_asset_url("architecture.png"), alt="Layered diagram of the project, from data to outputs",
                            style={"width": "100%", "height": "auto"})),
        card("The layers", simple_table(["Layer", "What is in it"], LAYERS, right=[])),
    )
