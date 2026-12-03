"""Historic central bank policy rates: the interest rates behind carry and the cash rate.

`ratesdata/policy_rates.csv` lists every change: the currency, the date it took effect and the new
rate in percent a year. A rate holds from 00:00 UTC on its date until the next change.
`tools/fetch_rates.py` rebuilds the file from the published series (SOURCES); the file is part of the
repository, so a run never goes online.

On the bar clock, each bar carries the rate in effect when it opens. Carry and cash interest for the
time between two bars accrue at the earlier bar's rate, so a weekend accrues at Friday's rate. Before
a currency's first listed date its first rate applies. A currency in PROXIES takes another's rates while the file
doesn't list it; any other currency the file doesn't list counts at 0% (the app's Data page says so).

Results are in USD, so idle cash earns the USD rate (cash_rate).
"""
from pathlib import Path

import numpy as np
import pandas as pd

from .config import ROOT
from .data import currencies as pair_currencies

RATES_FILE = ROOT / "ratesdata" / "policy_rates.csv"
ACCOUNT_CCY = "USD"

# currency -> (central bank, the rate used, where tools/fetch_rates.py takes it from)
SOURCES = {
    "USD": ("Federal Reserve", "federal funds target range, midpoint", "BIS"),
    "EUR": ("European Central Bank", "deposit facility rate", "ECB"),
    "GBP": ("Bank of England", "Bank Rate", "BIS"),
    "JPY": ("Bank of Japan", "short-term policy rate; from 21 Mar 2024 the overnight call rate target (0–0.1% as 0.05%)",
            "BIS"),
    "CHF": ("Swiss National Bank", "SNB policy rate", "BIS"),
    "AUD": ("Reserve Bank of Australia", "cash rate target", "BIS"),
    "NZD": ("Reserve Bank of New Zealand", "official cash rate", "BIS"),
    "CAD": ("Bank of Canada", "target for the overnight rate", "BIS"),
    "SEK": ("Sveriges Riksbank", "policy rate", "BIS"),
    "NOK": ("Norges Bank", "policy rate", "BIS"),
    "HKD": ("Hong Kong Monetary Authority", "base rate (follows the Fed under the peg)", "BIS"),
    "SGD": ("Monetary Authority of Singapore", "no policy rate (it steers the exchange rate); the USD rate stands in "
            "until a SORA series is added", "USD rate"),
}
# shortcut: no free source for SORA could be fetched; SGD takes the USD rate (carry near zero, where SORA has run about
# 1 to 2 points under it). Add SGD rows to the rates file and this stops applying.
PROXIES = {"SGD": "USD"}


def changes_of(changes: pd.DataFrame, c: str) -> pd.DataFrame:
    """A currency's rate changes: its own, else those of the currency standing in for it (PROXIES)."""
    g = changes[changes["currency"] == c]
    return changes[changes["currency"] == PROXIES[c]] if g.empty and c in PROXIES else g


def load_changes(path: Path = RATES_FILE) -> pd.DataFrame:
    """Every rate change, sorted: currency, from (UTC timestamp), rate (percent a year). Empty if there is no file."""
    path = Path(path)
    if not path.is_file():
        return pd.DataFrame({"currency": pd.Series(dtype=str), "from": pd.Series(dtype="datetime64[ns, UTC]"),
                             "rate": pd.Series(dtype=float)})
    df = pd.read_csv(path, dtype={"currency": str, "rate": float})
    df["from"] = pd.to_datetime(df["from"], utc=True)
    return df.sort_values(["currency", "from"]).reset_index(drop=True)


def on_clock(changes: pd.DataFrame, index: pd.DatetimeIndex, currencies) -> dict[str, np.ndarray]:
    """Each currency's rate in effect at each bar of `index`, percent a year (0 for a currency not listed)."""
    t = index.to_numpy()
    out = {}
    for c in currencies:
        g = changes_of(changes, c)
        if g.empty:
            out[c] = np.zeros(len(index))
            continue
        pos = np.searchsorted(g["from"].to_numpy(), t, side="right") - 1
        out[c] = g["rate"].to_numpy()[np.maximum(pos, 0)]
    return out


def policy_rates(market, path: Path = RATES_FILE) -> dict[str, np.ndarray]:
    """The policy rate of every currency in the market's pairs at each of its bars, percent a year."""
    ccys = sorted({c for p in market.pairs for c in pair_currencies(p)})
    return on_clock(load_changes(path), market.index, ccys)


def per_bar(x, n: int) -> np.ndarray:
    """A rate given as a constant or as one value per bar, as one value per bar."""
    return np.broadcast_to(np.asarray(x, dtype=float), (n,))


def cash_rate(rates: dict, n: int) -> np.ndarray:
    """What idle cash earns at each bar, as a yearly fraction: the USD rate."""
    return per_bar(rates.get(ACCOUNT_CCY, 0.0), n) / 100.0


def accrued(rate: np.ndarray, dt: np.ndarray) -> np.ndarray:
    """What a yearly `rate` adds over each bar's interval since the previous bar, at the previous bar's rate."""
    out = np.zeros(len(dt))
    out[1:] = rate[:-1] * dt[1:]
    return out


def mean_rate(rate: np.ndarray, dt: np.ndarray, mask=None) -> float:
    """Time-weighted average of a per-bar yearly rate over the bars given (all, or where `mask` is True)."""
    a, w = accrued(rate, dt), np.asarray(dt, dtype=float).copy()
    w[0] = 0.0
    if mask is not None:
        a, w = a[mask], w[mask]
    return float(a.sum() / w.sum()) if w.sum() > 0 else float(rate[0]) if len(rate) else 0.0
