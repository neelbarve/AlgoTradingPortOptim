"""Download HistData 1-minute bars and build the 5-minute UTC candle files in currencydata_raw/5m.

    python tools/fetch_histdata.py                 # every pair below
    python tools/fetch_histdata.py USDCHF USDSGD   # just these

One pair per currency against the US dollar, no crosses (EURJPY is kept from earlier research). Files already
downloaded are skipped, so a rerun only fetches the months since. HistData has no renminbi (CNY or CNH): that
comes from tools/fetch_extra.py. Needs the `histdata` package. Only this tool goes online; the app reads the files.
The 1-minute downloads in currencydata_raw/1m_histdata can be deleted once the 5-minute files are built; the app and
the exe never read them, but a rerun of this tool downloads them again before it rebuilds the 5-minute files.
"""
import io
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd

from fill_5m_gaps import FLAT, fill

ROOT =Path(__file__).resolve().parent.parent / "currencydata_raw"
RAW, OUT = ROOT / "1m_histdata", ROOT / "5m"
PAIRS = ["EURUSD", "USDJPY", "GBPUSD", "USDCHF", "AUDUSD", "USDCAD", "USDHKD", "USDSGD", "EURJPY"]
NOW = datetime.now()


def fetch(pair: str) -> None:
    """Every yearly file (past years) and monthly file (this year) HistData has; missing ones are skipped."""
    from histdata import download_hist_data as dl
    RAW.mkdir(parents=True, exist_ok=True)
    jobs = [(str(y), None) for y in range(2000, NOW.year)] + [(str(NOW.year), m) for m in range(1, NOW.month)]
    for year, month in jobs:
        name = f"DAT_ASCII_{pair}_M1_{year}{'' if month is None else f'{month:02d}'}.zip"
        if (RAW / name).exists():
            continue
        try:
            dl(year=year, month=month, pair=pair.lower(), output_directory=str(RAW), verbose=False)
            print(pair, year, month or "", "ok", flush=True)
        except Exception as e:  # HistData has no file for that period
            print(pair, year, month or "", "none:", str(e)[:60], flush=True)
        time.sleep(1)  # be polite to a free site


def build(pair: str) -> None:
    frames = []
    for z in sorted(RAW.glob(f"DAT_ASCII_{pair}_M1_*.zip")):
        with zipfile.ZipFile(z) as f:
            csv = next(n for n in f.namelist() if n.lower().endswith(".csv"))
            frames.append(pd.read_csv(io.BytesIO(f.read(csv)), sep=";", header=None,
                                      names=["t", "open", "high", "low", "close", "volume"]))
    if not frames:
        print(pair, "no files", flush=True)
        return
    df = pd.concat(frames)
    # HistData stamps are New York local time WITH daylight saving (checked against payroll releases),
    # despite its docs saying fixed EST. The few stamps in a DST switch hour are dropped.
    t = pd.to_datetime(df.pop("t"), format="%Y%m%d %H%M%S").dt.tz_localize(
        "America/New_York", ambiguous="NaT", nonexistent="NaT")
    df.index = t.dt.tz_convert("UTC").dt.tz_localize(None)
    df = df[df.index.notna()]
    df = df[~df.index.duplicated()].sort_index()
    m5 = df.resample("5min").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    assert (m5["high"] >= m5[["open", "close"]].max(axis=1)).all() and (m5["low"] <= m5[["open", "close"]].min(axis=1)).all()
    m5.index = m5.index.tz_localize("UTC").rename("timestamp")
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{pair}_5m_{m5.index[0]:%Y-%m-%d}_to_{m5.index[-1]:%Y-%m-%d}_UTC.csv"
    for old in OUT.glob(f"{pair}_5m_*.csv"):
        old.unlink()
    m5.to_csv(path)
    print(f"{pair}: {len(m5):,} candles, {m5.index[0]} to {m5.index[-1]} -> {path.name}", flush=True)


if __name__ == "__main__":
    pairs = sys.argv[1:] or PAIRS
    for p in pairs:
        fetch(p)
        build(p)
    for p in sorted(pairs, key=lambda n: n in FLAT):   # USD/HKD and USD/SGD last: they follow the filled grid
        print(p, fill(p), "missing hours filled (tools/fill_5m_gaps.py)", flush=True)
