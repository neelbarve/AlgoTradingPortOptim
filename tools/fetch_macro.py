"""Rebuild the consumer-price data in currencydata_raw/macro (kept local, like the candles).

    python tools/fetch_macro.py

cpi_monthly.csv      month, currency, index: the headline CPI of each of the ten currencies' economies.
                     IMF (api.imf.org, dataset CPI) for all but the euro, FRED HICP for the euro area; Australia's
                     quarterly index fills the months before its monthly series starts.
us_cpi_releases.csv  date, time_et, month: when each US CPI was published (8:30 New York time). FRED's release
                     calendar for the recent years; before that, ALFRED's vintages: the first day on which the
                     month's number exists, found by bisection over the following month.
Other countries' release days are not this exact; fxsim.macro adds a typical publication lag instead.
Only this tool goes online; the app reads the saved files.
"""
import io
import re
import time
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent.parent / "currencydata_raw" / "macro"
IMF = {"USD": "USA", "JPY": "JPN", "GBP": "GBR", "CNY": "CHN", "CHF": "CHE", "AUD": "AUS", "CAD": "CAN",
       "HKD": "HKG", "SGD": "SGP"}
IMF_URL = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,CPI/{areas}.CPI._T.IX.M?startPeriod=1999-01"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
ALFRED_CSV = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=CPIAUCSL&cosd={start}&vintage_date={day}"
CALENDAR = "https://fred.stlouisfed.org/releases/calendar?ob=rd&rid=10&vs={y}-01-01&ve={y}-12-31"


def get(url: str) -> bytes:
    # FRED stalls on browser-like agents and the OECD/IMF gateways refuse Python's default one; curl's works for all
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def cpi() -> pd.DataFrame:
    xml = get(IMF_URL.format(areas="+".join(IMF.values()))).decode("utf-8")
    code = {v: k for k, v in IMF.items()}
    rows = []
    for attrs, body in re.findall(r"<Series ([^>]*)>(.*?)</Series>", xml, re.S):
        ccy = code[re.search(r'COUNTRY="(\w+)"', attrs).group(1)]
        rows += [(pd.Timestamp(t.replace("-M", "-") + "-01"), ccy, float(v))
                 for t, v in re.findall(r'TIME_PERIOD="([^"]+)" OBS_VALUE="([^"]+)"', body)]
    # Australia published CPI quarterly until its monthly series began (2024): earlier months take their quarter's
    # value, scaled to meet the monthly series where they overlap
    q = get(IMF_URL.format(areas="AUS").replace(".M?", ".Q?")).decode("utf-8")
    aq = {pd.Timestamp(f"{y}-{3 * int(n) - 2:02d}-01"): float(v)
          for y, n, v in re.findall(r'TIME_PERIOD="(\d{4})-Q(\d)" OBS_VALUE="([^"]+)"', q)}
    monthly = {m: v for m, c, v in rows if c == "AUD"}
    if aq and monthly:
        first = min(monthly)
        qs = pd.Series(aq).sort_index()
        qm = qs.reindex(pd.date_range(qs.index[0], first, freq="MS")).ffill()
        k = monthly[first] / qm.iloc[-1]
        rows += [(m, "AUD", v * k) for m, v in qm.iloc[:-1].items()]
    eur = pd.read_csv(io.BytesIO(get(FRED_CSV.format(sid="CP0000EZ19M086NEST"))))
    rows += [(pd.Timestamp(d), "EUR", float(v)) for d, v in eur.itertuples(index=False) if str(v) not in (".", "nan")]
    out = pd.DataFrame(rows, columns=["month", "currency", "index"]).sort_values(["currency", "month"])
    return out[out["month"] >= "2000-01-01"]


def has_month(day: pd.Timestamp, month: pd.Timestamp) -> bool:
    """Whether US CPI for `month` had been published by `day` (ALFRED's data as of that day)."""
    d = pd.read_csv(io.BytesIO(get(ALFRED_CSV.format(start=(month - pd.DateOffset(months=3)).date(), day=day.date()))))
    d = d[pd.to_numeric(d.iloc[:, 1], errors="coerce").notna()]
    time.sleep(0.3)  # gentle on a free service
    return len(d) > 0 and pd.Timestamp(d.iloc[-1, 0]) >= month


def release_day(month: pd.Timestamp) -> pd.Timestamp:
    lo, hi = month + pd.DateOffset(months=1), month + pd.DateOffset(months=2) - pd.Timedelta(days=1)
    if not has_month(hi, month):
        return pd.NaT
    while lo < hi:   # first day the number exists
        mid = lo + (hi - lo) // 2
        lo, hi = (lo, mid) if has_month(mid, month) else (mid + pd.Timedelta(days=1), hi)
    return lo


def us_releases(last_year: int) -> pd.DataFrame:
    rows = []
    for y in (last_year - 1, last_year):   # the calendar page shows these two years
        html = get(CALENDAR.format(y=y)).decode("utf-8", "ignore")
        rows += [pd.Timestamp(d) for d in re.findall(r"(?:Mon|Tues|Wednes|Thurs|Fri)day ([A-Z][a-z]+ \d{1,2}, \d{4})", html)]
    recent = sorted(set(rows))
    out = [(d, (d - pd.DateOffset(months=1)).to_period("M").to_timestamp()) for d in recent]
    first = min(recent)
    month = pd.Timestamp("2000-01-01")
    while month + pd.DateOffset(months=1) < first - pd.Timedelta(days=20):
        out.append((release_day(month), month))
        print("US CPI", f"{month:%Y-%m}", "published", out[-1][0].date(), flush=True)
        month += pd.DateOffset(months=1)
    # a month published late (the 2013 and 2025 shutdowns) is matched to its own reference month
    df = pd.DataFrame(out, columns=["date", "month"]).dropna().drop_duplicates("month").sort_values("date")
    df["time_et"] = "08:30"
    return df[["date", "time_et", "month"]]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    c = cpi()
    c.to_csv(OUT / "cpi_monthly.csv", index=False, date_format="%Y-%m-%d")
    print("CPI:", c.groupby("currency")["month"].agg(["min", "max", "count"]).to_string(), flush=True)
    r = us_releases(pd.Timestamp.now().year)
    r.to_csv(OUT / "us_cpi_releases.csv", index=False, date_format="%Y-%m-%d")
    print(f"US CPI releases: {len(r)} from {r['date'].min():%Y-%m-%d} to {r['date'].max():%Y-%m-%d}")


if __name__ == "__main__":
    main()
