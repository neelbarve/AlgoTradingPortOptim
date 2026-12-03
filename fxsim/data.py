"""Load the hourly candles (currencydata_raw/PAIR_1h_*_UTC.csv, built by tools/build_hourly.py) and put the pairs on
one shared time grid. Nothing finer than an hour is kept or needed."""
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DATA_DIR, HOUR_VOL_DAYS, SECONDS_PER_YEAR, VOL_WINDOW

COLUMNS = ["open", "high", "low", "close", "volume"]
FILE_NAME = re.compile(r"^([A-Z]{6})_1h_.*\.csv$")  # e.g. EURUSD_1h_2015-01-01_to_2026-11-01_UTC.csv


def currencies(pair: str) -> tuple[str, str]:
    """'USDJPY' -> ('USD', 'JPY'): the base and quote currency, read from the pair's six-letter name."""
    return pair[:3], pair[3:]


def find_pairs(data_dir: Path = DATA_DIR) -> list[str]:
    """Every pair with an hourly file, in name order. There is no fixed list: a new file adds a pair."""
    return sorted({m.group(1) for f in Path(data_dir).glob("*_1h_*.csv") if (m := FILE_NAME.match(f.name))})


def files(data_dir: Path = DATA_DIR) -> dict[str, Path]:
    """Each pair's hourly file (the last by name if there are several)."""
    out = {}
    for f in sorted(Path(data_dir).glob("*_1h_*.csv")):
        if m := FILE_NAME.match(f.name):
            out[m.group(1)] = f
    return out


def load_pair(pair: str, data_dir: Path = DATA_DIR) -> pd.DataFrame | None:
    """One pair's hourly candles, stamped by the hour's open (UTC). Returns None when it has no file."""
    path = files(data_dir).get(pair)
    if path is None:
        return None
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.set_index("timestamp").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    return df[COLUMNS].astype(float)


def filled_hours(data_dir: Path = DATA_DIR) -> pd.DataFrame:
    """For each pair, how many hours were drawn in rather than traded: from the course's candles, built from two
    other pairs, or a straight line through a gap (the files' `source` column, written by tools/build_hourly.py)."""
    rows = []
    for pair, path in files(data_dir).items():
        cols = pd.read_csv(path, nrows=0).columns
        src = pd.read_csv(path, usecols=["source"])["source"].fillna("") if "source" in cols else pd.Series(dtype=str)
        n = src.value_counts()
        rows.append({"pair": pair, "hours": len(src), "course": int(n.get("course", 0)), "cross": int(n.get("cross", 0)),
                     "line": int(n.get("line", 0))})
    return pd.DataFrame(rows, columns=["pair", "hours", "course", "cross", "line"])


def load_available(data_dir: Path = DATA_DIR) -> dict[str, pd.DataFrame]:
    """Load every pair that has a candle file in the folder."""
    return {pair: load_pair(pair, data_dir) for pair in find_pairs(data_dir)}


def align(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Keep only the hours every pair has, so all pairs share one time grid."""
    common = None
    for df in frames.values():
        common = df.index if common is None else common.intersection(df.index)
    return {pair: df.loc[common] for pair, df in frames.items()}


def quality_table(raw: dict[str, pd.DataFrame], aligned: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per pair: size, range and basic integrity checks."""
    rows = []
    for pair, df in raw.items():
        gaps = df.index.to_series().diff().dt.total_seconds().div(3600)
        bad_range = (df["high"] < df[["open", "close"]].max(axis=1)) | (
            df["low"] > df[["open", "close"]].min(axis=1)
        )
        rows.append(
            {
                "Pair": pair,
                "Bars in file": len(df),
                "First bar (UTC)": df.index.min().strftime("%Y-%m-%d %H:%M"),
                "Last bar (UTC)": df.index.max().strftime("%Y-%m-%d %H:%M"),
                "Missing values": int(df.isna().sum().sum()),
                "High/low errors": int(bad_range.sum()),
                "Gaps inside the week": int(((gaps > 1) & (gaps < 48)).sum()),
                "Bars dropped to align": len(df) - len(aligned[pair]),
            }
        )
    return pd.DataFrame(rows)


def quote_to_usd(pair: str, frames: dict[str, pd.DataFrame]) -> np.ndarray:
    """USD value of one unit of the pair's quote currency at each bar's close."""
    quote = currencies(pair)[1]
    n = len(frames[pair])
    if quote == "USD":
        return np.ones(n)
    if f"USD{quote}" in frames:
        return 1.0 / frames[f"USD{quote}"]["close"].to_numpy()
    if f"{quote}USD" in frames:
        return frames[f"{quote}USD"]["close"].to_numpy()
    raise ValueError(f"No pair available to convert {quote} to USD for {pair}")


@dataclass
class PairArrays:
    """Plain arrays for the engine loops."""

    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    q_usd: np.ndarray  # USD per one unit of the quote currency
    vol: np.ndarray    # hourly volatility expected for this bar (hourly_vol), known before it opens


@dataclass
class Market:
    index: pd.DatetimeIndex
    dt_years: np.ndarray  # time since the previous bar, in years (covers weekends)
    pairs: dict[str, PairArrays]

    def window(self, start, end) -> tuple[int, int]:
        """Bar positions [i0, i1) covering the dates start..end inclusive."""
        t0 = pd.Timestamp(start, tz="UTC")
        t1 = pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)
        return int(self.index.searchsorted(t0)), int(self.index.searchsorted(t1))


def trailing_vol(close: pd.Series, window: int = VOL_WINDOW) -> np.ndarray:
    """Std of hourly returns over the last `window` bars, lagged one bar.

    The value at bar i uses closes up to bar i-1 only, so it is known when
    bar i opens. Weekend gaps count as one return, which makes the first
    hours of the week more expensive to trade, as they are in practice.
    """
    vol = close.pct_change().rolling(window).std().shift(1)
    return vol.bfill().to_numpy()


def hourly_vol(close: pd.Series, window: int = VOL_WINDOW, days: int = HOUR_VOL_DAYS) -> np.ndarray:
    """Volatility expected for each bar's hour of day, lagged so it is known when the bar opens.

    The base is trailing_vol, which spans a full day and so averages out the daily cycle. It is
    multiplied by how busy this UTC hour has been: the mean absolute return at this hour over its
    last `days` occurrences, divided by the mean absolute return over every hour in the same span.
    The factors average 1 across the day, so the overall level of slippage is unchanged and only
    its spread over the day follows the hour. Returns that span a market closure (more than an
    hour after the previous bar) are left out of the factor, so a weekend gap still counts once,
    through the base. The factor is 1 until each hour has days // 2 past occurrences.
    """
    base = trailing_vol(close, window)
    r = close.pct_change()
    gap = (close.index.to_series().diff() > pd.Timedelta(hours=1)).to_numpy()
    size = r.abs().where(~gap)
    same_hour = size.groupby(close.index.hour).transform(
        lambda s: s.rolling(days, min_periods=days // 2).mean().shift(1))
    every_hour = size.rolling(24 * days, min_periods=12 * days).mean().shift(1)
    factor = (same_hour / every_hour).to_numpy()
    factor = np.where(np.isfinite(factor) & (factor > 0), factor, 1.0)
    return base * factor


def build_market(aligned: dict[str, pd.DataFrame]) -> Market:
    index = next(iter(aligned.values())).index
    dt = index.to_series().diff().dt.total_seconds().fillna(0.0).to_numpy() / SECONDS_PER_YEAR
    pairs = {
        pair: PairArrays(
            open=df["open"].to_numpy(),
            high=df["high"].to_numpy(),
            low=df["low"].to_numpy(),
            close=df["close"].to_numpy(),
            q_usd=quote_to_usd(pair, aligned),
            vol=hourly_vol(df["close"]),
        )
        for pair, df in aligned.items()
    }
    return Market(index=index, dt_years=dt, pairs=pairs)
