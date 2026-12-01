"""Data: the hourly candle files, what a fill costs on each pair, and the file checks."""
import numpy as np

from .. import compute
from .. import theme as T
from ..components import card, graph, page, simple_table


def layout(run, settings):
    md = compute.market()
    frames, mk, q = md["frames"], md["market"], md["quality"]
    if mk is None:
        return page("Hourly candles", f"No candle files were found in {md['dir']}.")
    pairs = list(frames)
    daily = {p: frames[p]["close"].resample("1D").last().dropna() for p in pairs}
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

    checks = [[T.pair_name(x["Pair"]), f"{x['Bars in file']:,}", x["First bar (UTC)"], x["Last bar (UTC)"], f"{x['Missing values']:,}",
               f"{x['High/low errors']:,}", f"{x['Gaps inside the week']:,}", f"{x['Bars dropped to align']:,}", listed_by(x["Pair"])]
              for x in q.to_dict("records")]
    return page(
        "Hourly candles",
        f"{len(pairs)} pairs, {mk.index[0]:%Y-%m-%d} to {mk.index[-1]:%Y-%m-%d}, taken from the candle files in {md['dir']}. "
        f"The pairs share {len(mk.index):,} hourly bars after alignment, about {len(mk.index) / years:,.0f} a year.",
        card("Close, indexed to 100 at the first bar", graph(fig), extra="Daily closes"),
        card("What one fill costs on each pair",
             simple_table(["Pair", "Hourly volatility, average", "Slippage, average", "Slippage, busiest 5% of hours",
                           "Transaction cost", "Round trip, average"], cost),
             note="In basis points (1 bp = 0.01% of the traded notional). A round trip is one entry plus one exit. Slippage "
                  "follows the hour of the day, so busy London and New York hours cost more."),
        card("File checks",
             simple_table(["Pair", "Bars in file", "First bar (UTC)", "Last bar (UTC)", "Missing values", "High/low errors",
                           "Gaps inside the week", "Bars dropped to align", "Strategies that trade it"], checks, right=[1, 4, 5, 6, 7]),
             note="Every candle file in the folder is a pair; a new file adds one. A strategy trades the pairs its file lists. "
                  "An hour missing from any pair is dropped from every pair, so all pairs share one clock. Nothing is filled in."),
    )
