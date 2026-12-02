"""Project-wide constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "currencydata_raw"

# About panel. Edit the founder lines here; `about` is a one-line description
# shown under each name (role, background, focus) and may be left empty.
FOUNDERS = [
    {"name": "Austin DeCicco", "about": ""},
    {"name": "Neel Barve", "about": ""},
]
AFFILIATION = "Rutgers University · Algorithmic Trading and Portfolio Management · Fall 2026"

# There is no fixed list of pairs: the pairs are the candle files in DATA_DIR (fxsim.data.find_pairs),
# and each strategy file lists the pairs it trades.

# 24 hours x 5 days x 52 weeks. The data has about 6,236 hourly bars a year.
HOURS_PER_YEAR = 6240
SECONDS_PER_YEAR = 365.25 * 24 * 3600

# Execution defaults.
COMMISSION_PCT = 0.01    # transaction cost per fill, percent of traded notional
TRAIL_STOP_PCT = 2.5     # trailing stop-loss, percent from the best price since entry
SLIP_VOL_MULT = 0.05     # slippage per fill = this x the pair's hourly volatility
VOL_WINDOW = 24          # bars of hourly returns behind the volatility estimate
HOUR_VOL_DAYS = 20       # past occurrences of each UTC hour behind the hour-of-day factor on that estimate
REBALANCE_HOURS = 4      # the portfolio checks whether to rebalance every this many hours

# Interest rates are the central banks' policy rates, history in ratesdata/policy_rates.csv (fxsim.rates).
