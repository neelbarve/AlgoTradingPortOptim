"""The daily companion data the app reads, saved under currencydata_raw/extra (kept local).

    python tools/fetch_extra.py

- VIX, daily from FRED since 1990: a risk-appetite feature for the daily model.
- CME currency futures (Yahoo), daily: real traded volume, which spot FX doesn't report, for the volume-implied
  volatility. Their trade date ends at 5 pm New York, the same day boundary as the app's (fxsim.tradingday).
Needs yfinance. Only this tool goes online; the app reads the saved files.
"""
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")
OUT = Path(__file__).resolve().parent.parent / "currencydata_raw" / "extra"
FUTURES = {"EURUSD": "6E=F", "GBPUSD": "6B=F", "AUDUSD": "6A=F", "USDCAD": "6C=F", "USDJPY": "6J=F", "USDCHF": "6S=F"}
COLS = ["Open", "High", "Low", "Close", "Volume"]


def save(df: pd.DataFrame, name: str) -> None:
    if df.empty:
        print(f"{name}: nothing returned")
        return
    df.columns = [c.lower() for c in df.columns]
    df.to_csv(OUT / name)
    print(f"{name}: {len(df):,} rows, {df.index[0]} to {df.index[-1]}", flush=True)


def main() -> None:
    import yfinance as yf
    OUT.mkdir(parents=True, exist_ok=True)
    vix = pd.read_csv("https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS", index_col=0, parse_dates=True,
                      na_values=".").dropna()
    vix.index.name = "date"
    save(vix.rename(columns={"VIXCLS": "close"}), "VIX_daily_FRED.csv")
    for pair, sym in FUTURES.items():
        d = yf.Ticker(sym).history(period="max", interval="1d", auto_adjust=False)
        if not d.empty:
            d = d[COLS]
            d.index = d.index.tz_localize(None).rename("date")  # CME trade date
        save(d, f"{pair}_futures_{sym.split('=')[0]}_daily_yahoo.csv")


if __name__ == "__main__":
    main()
