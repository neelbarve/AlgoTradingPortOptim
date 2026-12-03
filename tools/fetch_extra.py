"""Free companion data for the FX candles, saved under currencydata_raw/extra (kept local).

    python tools/fetch_extra.py

- CME currency futures (Yahoo): real traded volume, which spot FX doesn't report; daily since listing, hourly for
  the last 730 days, 5-minute for the last 60.
- VIX (FRED daily since 1990; Yahoo hourly and 5-minute) and EVZ, the euro's implied volatility (FRED daily).
- The renminbi, which HistData doesn't carry: offshore USD/CNH (Yahoo, hourly for 730 days) and onshore USD/CNY
  (FRED daily since 1981), with FRED's daily HKD and SGD noon rates as a check on the 5-minute files.
Needs yfinance. Only this tool goes online; the app reads the saved files.
"""
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")
OUT = Path(__file__).resolve().parent.parent / "currencydata_raw" / "extra"
FUTURES = {"EURUSD": "6E=F", "GBPUSD": "6B=F", "AUDUSD": "6A=F", "USDCAD": "6C=F", "USDJPY": "6J=F", "USDCHF": "6S=F",
           "USDCNH": "CNH=F", "EURJPY": "RY=F"}
FRED = {"VIXCLS": "VIX_daily_FRED.csv", "EVZCLS": "EVZ_EURUSD_impliedvol_daily_FRED.csv",
        "DEXCHUS": "USDCNY_daily_FRED.csv", "DEXHKUS": "USDHKD_daily_FRED.csv", "DEXSIUS": "USDSGD_daily_FRED.csv"}
COLS = ["Open", "High", "Low", "Close", "Volume"]


def save(df: pd.DataFrame, name: str) -> None:
    if df.empty:
        print(f"{name}: nothing returned")
        return
    df.columns = [c.lower() for c in df.columns]
    df.to_csv(OUT / name)
    print(f"{name}: {len(df):,} rows, {df.index[0]} to {df.index[-1]}", flush=True)


def utc(df: pd.DataFrame) -> pd.DataFrame:
    df.index = df.index.tz_convert("UTC").rename("timestamp")
    return df


def main() -> None:
    import yfinance as yf
    OUT.mkdir(parents=True, exist_ok=True)
    for series, name in FRED.items():
        d = pd.read_csv(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}", index_col=0, parse_dates=True,
                        na_values=".").dropna()
        d.index.name = "date"
        save(d.rename(columns={series: "close"}), name)
    for pair, sym in FUTURES.items():
        t = yf.Ticker(sym)
        tag = sym.split("=")[0]
        d = t.history(period="max", interval="1d", auto_adjust=False)
        if not d.empty:
            d = d[COLS]
            d.index = d.index.tz_localize(None).rename("date")  # CME trade date
        save(d, f"{pair}_futures_{tag}_daily_yahoo.csv")
        save(utc(t.history(period="730d", interval="1h", auto_adjust=False)[COLS]), f"{pair}_futures_{tag}_1h_yahoo.csv")
        save(utc(t.history(period="60d", interval="5m", auto_adjust=False)[COLS]), f"{pair}_futures_{tag}_5m_yahoo.csv")
    # Yahoo gives the offshore rate (CNH=X) hourly but only a day of daily history; FRED's DEXCHUS is the long daily
    save(utc(yf.Ticker("CNH=X").history(period="730d", interval="1h", auto_adjust=False)[COLS[:4]]), "USDCNH_1h_yahoo.csv")
    v = yf.Ticker("^VIX")
    save(utc(v.history(period="730d", interval="1h")[COLS[:4]]), "VIX_1h_yahoo.csv")
    save(utc(v.history(period="60d", interval="5m")[COLS[:4]]), "VIX_5m_yahoo.csv")


if __name__ == "__main__":
    main()
