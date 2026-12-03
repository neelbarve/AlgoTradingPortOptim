"""Download HistData's 1-minute bars and build the app's hourly candle files with tools/build_hourly.py.

    python tools/fetch_histdata.py                 # every pair below
    python tools/fetch_histdata.py USDCHF USDSGD   # download just these; every pair is rebuilt (gaps are filled across pairs)

One pair per currency against the US dollar, and EUR/JPY. Files already downloaded are skipped, so a rerun only
fetches the months since. HistData has no renminbi. Needs the `histdata` package. Only this tool goes online; the app
reads the hourly files. The 1-minute downloads land in currencydata_raw/1m_histdata; the app never reads them, so
delete them after the build. To fill HistData's missing hours from the course's own hourly candles, put the course
files in currencydata_raw/course first (see tools/build_hourly.py).
"""
import io
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd


ROOT =Path(__file__).resolve().parent.parent / "currencydata_raw"
RAW = ROOT / "1m_histdata"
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


if __name__ == "__main__":
    for p in sys.argv[1:] or PAIRS:
        fetch(p)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_hourly
    build_hourly.main()
