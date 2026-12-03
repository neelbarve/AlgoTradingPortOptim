"""The feature store: every data source the project has, turned into one daily table per pair, so that each model,
strategy and overlay reads the same numbers and nothing fetched is left unused.

A row for day D holds only what was known before day D opened (00:00 UTC): prices to D-1's close, rates in effect,
CPI already published, VIX and futures volume of D-1, news up to D-1. The label is the pair's return over day D.

Features, all oriented so that a positive value favours being long the pair (base currency up):
  mom_1, mom_5, mom_20, mom_60, mom_250  past log returns (time-series momentum, short to slow)
  rev_z          distance of the close from its 60-day mean in standard deviations (short-term reversal)
  carry          policy rate of the base currency less the quote's (%)
  infl_diff      year-on-year inflation, base less quote (%), as published
  cpi_surprise   the latest CPI surprise of the base less the quote's, fading over 10 days (fxsim.macro)
  vix, vix_chg5  log VIX and its 5-day change (risk appetite; pairs with a safe-haven side react to it)
  viv_ratio      volume-implied volatility over realized volatility (log): traders expect more movement
  viv_pct        where the volume-implied volatility sits in its past year (0 to 1)
  coint_pressure the pull of the cointegrated spreads the pair's currencies are in (fxsim.pairs_trading), positive
                 when they say the pair is cheap
  news_tone, news_mentions  GDELT tone of the base less the quote, and the log mention ratio (fxnews), only where
                 the news log has data; a model uses them once there is enough history
"""
import numpy as np
import pandas as pd

FEATURES = ["mom_1", "mom_5", "mom_20", "mom_60", "mom_250", "rev_z", "carry", "infl_diff", "cpi_surprise", "vix",
            "vix_chg5", "viv_ratio", "viv_pct", "coint_pressure", "news_tone", "news_mentions"]


def _naive_days(s):
    s = s.copy()
    s.index = (s.index.tz_convert("UTC").tz_localize(None) if s.index.tz is not None else s.index).normalize()
    return s[~s.index.duplicated(keep="last")]


def sides(pair: str) -> tuple[str, str]:
    return pair[:3], pair[3:]


def pair_frame(pair: str, close: pd.Series, *, rates: pd.DataFrame | None = None, infl=None, surprise=None,
               vix: pd.Series | None = None, viv: pd.DataFrame | None = None, pressure: pd.DataFrame | None = None,
               news: pd.DataFrame | None = None) -> pd.DataFrame:
    """One pair's daily features and label. close: daily closes (UTC days). rates: daily policy rate per currency.
    infl, surprise: daily (as known) per currency. viv: fxsim.volatility frame of the pair. pressure: daily per
    currency, in "price of a dollar" terms. news: fxnews.engine.features()."""
    c = _naive_days(close)
    c = c[c.index.dayofweek < 5]
    lr = np.log(c)
    d = pd.DataFrame(index=c.index)
    ret = lr.diff()
    for n in (1, 5, 20, 60, 250):
        d[f"mom_{n}"] = (lr - lr.shift(n)).shift(1)
    d["rev_z"] = -((lr - lr.rolling(60).mean()) / lr.rolling(60).std()).shift(1)
    base, quote = sides(pair)

    def diff(table):
        if table is None:
            return np.nan
        b = table[base] if base in table else 0.0
        q = table[quote] if quote in table else 0.0
        return (b - q).reindex(d.index).ffill() if isinstance(b - q, pd.Series) else np.nan
    d["carry"] = diff(rates)
    d["infl_diff"] = diff(infl).shift(1) if infl is not None else np.nan
    if surprise is not None:
        s = diff(surprise)
        d["cpi_surprise"] = s.shift(1) if isinstance(s, pd.Series) else np.nan
    if vix is not None:
        v = np.log(_naive_days(vix)).reindex(d.index).ffill(limit=5)
        d["vix"], d["vix_chg5"] = v.shift(1), (v - v.shift(5)).shift(1)
    if viv is not None:
        w = _naive_days(viv)
        ratio = (np.log(w["viv"]) - w["rv22"] - np.log(100)).reindex(d.index)   # rv22 is log of a fraction
        d["viv_ratio"] = ratio.shift(1)
        d["viv_pct"] = w["viv"].rolling(260, min_periods=60).rank(pct=True).reindex(d.index).shift(1)
    if pressure is not None:
        p = _naive_days(pressure)
        # pressure is on "a dollar in X": for XXXUSD the pair is the inverse of that price
        x = base if quote == "USD" else quote
        sign = -1.0 if quote == "USD" else 1.0
        d["coint_pressure"] = (sign * p[x]).reindex(d.index).shift(1) if x in p else 0.0
    if news is not None and len(news):
        t = news["tone"].unstack() if "tone" in news else None
        m = news["mentions"].unstack() if "mentions" in news else None
        if t is not None and base in t and quote in t:
            d["news_tone"] = (t[base] - t[quote]).reindex(d.index).shift(1)
        if m is not None and base in m and quote in m:
            d["news_mentions"] = np.log((m[base].fillna(0) + 1) / (m[quote].fillna(0) + 1)).reindex(d.index).shift(1)
    for f in FEATURES:
        if f not in d:
            d[f] = np.nan
    d["label"] = ret            # the day's return: the target, never a feature
    d["pair"] = pair
    return d


def daily_rates(changes: pd.DataFrame, days: pd.DatetimeIndex) -> pd.DataFrame:
    """Policy rate per currency on each day, from fxsim.rates.load_changes."""
    out = {}
    for ccy, g in changes.groupby("currency"):
        f = pd.to_datetime(g["from"])
        s = g.set_index(f.dt.tz_localize(None) if f.dt.tz is not None else f)["rate"].sort_index()
        out[ccy] = s.reindex(days.union(s.index)).ffill().reindex(days)
    return pd.DataFrame(out, index=days)


def panel(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    return pd.concat(frames.values()).reset_index(names="day")
