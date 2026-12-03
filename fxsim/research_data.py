"""Assemble everything for the feature store from the files on disk: candles (5-minute history), policy rates, CPI,
VIX and futures volume, the pairs book's spread pressure, and the news log; then the model's predictions.

build() is the one place that joins the sources, so the app, the scripts and the PDF all use the same numbers.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from . import features as F
from . import macro as M
from . import pairs_trading as PT
from . import signal_model as SM
from . import volatility as V

MODEL_PAIRS = ("EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY", "USDCHF")


def build(history: dict, data_dir: Path, rate_changes: pd.DataFrame, news: pd.DataFrame | None = None,
          progress=lambda m: None) -> dict:
    """history: fxsim.history.load()'s result. Returns the panel, the model, its evaluation and the parts."""
    progress("Volume-implied volatility")
    extra = V.load_extra(Path(data_dir) / "extra")
    vol = V.build({p: history["rv"][p] for p in history["rv"] if "USD" in p}, extra)
    progress("Inflation and CPI releases")
    macro = M.load(Path(data_dir) / "macro")
    days = pd.date_range("2015-01-01", pd.Timestamp.now().normalize(), freq="D")
    infl = surprise = None
    if not macro["cpi"].empty:
        inf = M.inflation(macro["cpi"])
        times = M.release_times(macro)
        idx = days.tz_localize("UTC")
        infl = M.known_at(inf["yoy"], times, idx)
        sur = M.known_at(inf["surprise"], times, idx)
        # a surprise matters most when fresh: fade it over 10 days from its release
        fresh = M.known_at(pd.DataFrame({c: pd.Series(inf["surprise"].index, index=inf["surprise"].index)
                                         for c in inf["surprise"].columns}), times, idx)
        age = (pd.DataFrame(np.repeat(idx.to_numpy()[:, None], fresh.shape[1], 1), index=idx, columns=fresh.columns)
               .apply(lambda c: (c - pd.to_datetime(fresh[c.name]).dt.tz_localize("UTC")).dt.days))
        surprise = (sur * np.exp(-age.clip(lower=0) / 10)).set_axis(days)
        infl = infl.set_axis(days)
    progress("Cointegrated spreads (walk-forward)")
    daily = PT.usd_base({p: s for p, s in history["daily"].items() if "USD" in p})
    hourly = PT.usd_base({p: s for p, s in history["h1"].items() if "USD" in p})
    pairs = PT.backtest(hourly, daily, "2016-01-01", pd.Timestamp.now().normalize() - pd.Timedelta(days=1))
    rates = F.daily_rates(rate_changes, days)
    progress("Feature store")
    frames = {}
    for pair in MODEL_PAIRS:
        if pair not in history["daily"]:
            continue
        frames[pair] = F.pair_frame(pair, history["daily"][pair], rates=rates, infl=infl, surprise=surprise,
                                    vix=extra["vix"], viv=vol["pairs"].get(pair), pressure=pairs["pressure"], news=news)
    panel = F.panel(frames)
    progress("Signal model (walk-forward)")
    model = SM.walk_forward(panel)
    return {"panel": panel, "model": model, "evaluation": SM.evaluate(model["predictions"]), "volatility": vol,
            "pairs": pairs, "macro": macro, "extra": extra}
