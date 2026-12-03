"""Rebuild ratesdata/policy_rates.csv: every change in each central bank's policy rate since 2000.

    python tools/fetch_rates.py

Sources (fxsim.rates.SOURCES says which rate each currency uses):
- BIS central bank policy rates, daily (dataset WS_CBPOL): every currency but EUR.
- ECB Data Portal, deposit facility rate (series FM.D.U2.EUR.4F.KR.DFR.LEV): EUR. The BIS euro series
  is the main refinancing rate until 17 Sep 2024 and the deposit rate after; the refinancing rate ran
  0.50 points above the deposit rate from 2019 to that switch. The deposit rate is what overnight euro
  money earned the whole time.

Only this tool goes online; the app and the pipeline read the saved file.
"""
import io
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fxsim.rates import RATES_FILE, SOURCES  # noqa: E402

START = "2000-01-01"       # the file starts here, with the rate in effect that day
FETCH_FROM = "1999-01-01"  # earlier, so that rate is known even when the first is a holiday
BIS_AREA = {"USD": "US", "GBP": "GB", "JPY": "JP", "CHF": "CH", "AUD": "AU", "NZD": "NZ", "CAD": "CA", "SEK": "SE",
            "NOK": "NO", "HKD": "HK"}
BIS_URL = "https://stats.bis.org/api/v1/data/WS_CBPOL/D.{areas}/all?startPeriod={start}&detail=dataonly&format=csv"
ECB_URL = "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?startPeriod={start}&format=csvdata"


def fetch_csv(url: str) -> pd.DataFrame:
    req = urllib.request.Request(url, headers={"User-Agent": "fx-portfolio-rates-fetch"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return pd.read_csv(io.BytesIO(resp.read()), low_memory=False)


def changes(daily: pd.DataFrame, currency: str) -> pd.DataFrame:
    """Daily values (date, value) -> the rate in effect on START, then each day the rate changed."""
    d = daily.dropna().sort_values("date")
    start = pd.Timestamp(START)
    if not (d["date"] <= start).any():
        raise SystemExit(f"{currency}: no rate on or before {START}")
    d = pd.concat([d[d["date"] <= start].tail(1).assign(date=start), d[d["date"] > start]])
    d = d[d["value"].diff().ne(0)]
    return pd.DataFrame({"currency": currency, "from": d["date"].dt.strftime("%Y-%m-%d"), "rate": d["value"].round(4)})


def main() -> None:
    bis = fetch_csv(BIS_URL.format(areas="+".join(BIS_AREA.values()), start=FETCH_FROM))
    bis = bis.rename(columns={"TIME_PERIOD": "date", "OBS_VALUE": "value"})
    bis["date"] = pd.to_datetime(bis["date"])
    parts = []
    for ccy, area in BIS_AREA.items():
        got = bis[bis["REF_AREA"] == area][["date", "value"]]
        if got.empty:
            raise SystemExit(f"BIS returned no {area} series for {ccy}")
        parts.append(changes(got, ccy))
    ecb = fetch_csv(ECB_URL.format(start=FETCH_FROM)).rename(columns={"TIME_PERIOD": "date", "OBS_VALUE": "value"})
    ecb["date"] = pd.to_datetime(ecb["date"])
    parts.append(changes(ecb[["date", "value"]], "EUR"))
    out = pd.concat(parts)
    out = out.sort_values(["currency", "from"], key=lambda s: s.map(list(SOURCES).index) if s.name == "currency" else s)
    RATES_FILE.parent.mkdir(exist_ok=True)
    out.to_csv(RATES_FILE, index=False, lineterminator="\n")
    last = out.groupby("currency", sort=False).tail(1)
    print(f"Wrote {len(out)} changes for {out['currency'].nunique()} currencies to {RATES_FILE}")
    print("Latest:", ", ".join(f"{c} {v:g}% from {d}" for c, d, v in zip(last["currency"], last["from"], last["rate"])))


if __name__ == "__main__":
    main()
