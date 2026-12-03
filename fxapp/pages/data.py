"""Data: the hourly candles, the interest rates, inflation by economy, what a fill costs on each pair, and the file
checks."""
import numpy as np
import pandas as pd
from dash import html

from fxsim import macro as M
from fxsim.rates import SOURCES, changes_of

from fxsim.tradingday import trading_day

from .. import compute
from .. import theme as T
from ..components import card, graph, page, simple_table
from ..paths import data_dir


def rates_card(md, mk):
    """Each currency's policy rate over the candle data's span, day by day, and where it comes from."""
    changes, rates = md["rate_changes"], md["rates"]
    t0, t1 = mk.index[0], mk.index[-1]
    series, rows = [], []
    for c, path in rates.items():
        daily = pd.Series(path, index=mk.index).resample("1D").last().dropna()
        series.append({"name": c, "x": daily.index, "y": daily.values, "color": T.ccy_color(c), "step": True})
        g = changes_of(changes, c)
        inside = g[(g["from"] > t0) & (g["from"] <= t1)]
        bank, used, source = SOURCES.get(c, ("", "", ""))
        listed = not g.empty
        rows.append([html.Span([html.Span(className="swatch", style={"background": T.css_color(T.ccy_color(c))}), c]),
                     bank or "—", used if listed else "No rate data: counts as 0%", source or "—",
                     f"{len(inside):,}", f"{T.pct(path.min())} to {T.pct(path.max())}" if listed else "—",
                     f"{T.pct(g['rate'].iloc[-1])} from {g['from'].iloc[-1]:%Y-%m-%d}" if listed else "—"])
    fig = T.lines(None, series, height=300, ysuffix="%", dec=2, refs=[(0, None)])
    n_ccy = changes["currency"].nunique()
    last = f", the latest on {changes['from'].max():%Y-%m-%d}" if len(changes) else ""
    found = (f"{len(changes):,} rate changes for {n_ccy} currencies since 2000{last}, from the Bank for International "
             "Settlements' central bank policy rates and, for EUR, the European Central Bank's deposit facility rate."
             if len(changes) else "No interest-rate data was found, so every rate counts as 0%.")
    return card("Interest rates: each central bank's policy rate", graph(fig),
                simple_table(["Currency", "Central bank", "Rate used", "Source", "Changes in the data's span",
                              "Low to high in the span", "Latest decision"], rows, right=[4, 5, 6]),
                extra="% a year, daily",
                note=f"{found} A rate holds from 00:00 UTC on the day it took effect until the next change, and each "
                     "hour accrues at the rate in effect when it starts. Carry is the gap between a pair's two rates; "
                     "idle cash earns the USD rate.")


def inflation_card():
    """Year-on-year inflation of each economy with CPI data, from 2015 (None if the CPI file isn't there)."""
    cpi = M.load(data_dir() / "macro")["cpi"]
    if cpi.empty:
        return None
    yoy = (100 * (cpi / cpi.shift(12) - 1)).loc["2015":]
    fig = T.lines(None, [{"name": c, "x": yoy.index, "y": yoy[c].values, "color": T.ccy_color(c) if c in T.CCY_ORDER else
                          T.SERIES[(i + 3) % len(T.SERIES)], "width": 2.2 if c == "USD" else 1.3}
                         for i, c in enumerate(yoy.columns)], height=320, ysuffix="%", dec=1, legend=True)
    return card("Inflation by economy (year on year)", graph(fig),
                note="Each month's number enters the features only from its release: exact for the US (8:30 New York), "
                     "a typical lag for the others.")


def layout(run, settings):
    md = compute.market()
    frames, mk, q = md["frames"], md["market"], md["quality"]
    if mk is None:
        return page("Hourly candles", "No hourly candle data was found.")
    pairs = list(frames)
    daily = {p: frames[p]["close"].groupby(trading_day(frames[p].index)).last() for p in pairs}   # to the New York close
    fig = T.lines(None, [{"name": T.pair_name(p), "x": d.index, "y": (d / d.iloc[0] * 100).values, "color": T.pair_color(p)}
                         for p, d in daily.items()], height=340, dec=1, refs=[(100, None)])
    years = (mk.index[-1] - mk.index[0]).days / 365.25
    slip, comm = settings["slip_vol_mult"], settings["commission_pct"]
    cost = []
    for p in pairs:
        v = mk.pairs[p].vol * 1e4
        cost.append([T.pair_name(p), T.num(v.mean()), T.num(v.mean() * slip), T.num(np.quantile(v, 0.95) * slip),
                     T.num(comm * 100), T.num(2 * (v.mean() * slip + comm * 100))])
    def listed_by(p):
        return ", ".join(st.short for st in compute.STRATEGIES.values() if p in st.pairs) or "none"

    filled = md.get("filled")
    drawn = {r["pair"]: r for r in filled.to_dict("records")} if filled is not None and len(filled) else {}

    def drawn_in(p, kind):
        n = drawn.get(p, {}).get(kind, 0)
        return f"{n:,}" if n else "—"

    checks = [[T.pair_name(x["Pair"]), f"{x['Bars in file']:,}", x["First bar (UTC)"], x["Last bar (UTC)"], f"{x['Missing values']:,}",
               f"{x['High/low errors']:,}", f"{x['Gaps inside the week']:,}", drawn_in(x["Pair"], "course"),
               drawn_in(x["Pair"], "cross"), drawn_in(x["Pair"], "line"), f"{x['Bars dropped to align']:,}", listed_by(x["Pair"])]
              for x in q.to_dict("records")]
    n_drawn = sum(r["course"] + r["cross"] + r["line"] for r in drawn.values())
    return page(
        "Hourly candles",
        f"{len(pairs)} pairs, {mk.index[0]:%Y-%m-%d} to {mk.index[-1]:%Y-%m-%d}, one hourly candle per pair per hour. "
        f"The pairs share {len(mk.index):,} hourly bars after alignment, about {len(mk.index) / years:,.0f} a year.",
        card("Close, indexed to 100 at the first bar", graph(fig), extra="Daily closes"),
        rates_card(md, mk),
        inflation_card(),
        card("What one fill costs on each pair",
             simple_table(["Pair", "Hourly volatility, average", "Slippage, average", "Slippage, busiest 5% of hours",
                           "Transaction cost", "Round trip, average"], cost),
             note="In basis points (1 bp = 0.01% of the traded notional). A round trip is one entry plus one exit. Slippage "
                  "follows the hour of the day, so busy London and New York hours cost more."),
        card("Data checks",
             simple_table(["Pair", "Bars", "First bar (UTC)", "Last bar (UTC)", "Missing values", "High/low errors",
                           "Gaps inside the week", "Drawn in: course candle", "Drawn in: from two pairs",
                           "Drawn in: straight line", "Bars dropped to align", "Strategies that trade it"], checks,
                           right=[1, 4, 5, 6, 7, 8, 9, 10]),
             extra=f"{n_drawn:,} of the hours are drawn in" if n_drawn else None,
             note="Every pair with hourly data is here, and adding a pair's data adds the pair. A strategy trades the pairs "
                  "it was built for. An hour missing from any pair is dropped from every pair, so all pairs share one clock. "
                  "The candles come from HistData's finer bars, summed to the hour; where HistData has no trade at all in an "
                  "hour (above all mid-February to July 2023, 10:00 to 23:00 UTC), that hour is drawn in, real data first: "
                  "the course's own hourly candle (EUR/USD, GBP/USD, AUD/USD, USD/CAD and USD/JPY, July 2020 to June 2025); "
                  "for EUR/JPY, the candle made from EUR/USD and USD/JPY; and otherwise a straight line in price from the "
                  "last close before the gap to the first open after it (USD/CHF, USD/HKD and USD/SGD, which have no other "
                  "source, and the few hours outside the course's span). The longest such line is Good Friday 2023, "
                  "when HistData has no trades in any pair."),
    )
