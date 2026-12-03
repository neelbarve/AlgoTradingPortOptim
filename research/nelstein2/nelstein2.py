"""(A finished study, kept as its record. It needs 5-minute files in currencydata_raw/5m, which the project no
longer keeps: the app uses hourly candles only.)

Nelstein2: a 2-hour trend found by a volatility-sized trailing reversal, traded two ways on 5-minute bars.

2-hour trend  Built from 2-hour candles. The trend is up until a 2-hour close falls thr below the highest close since
              the trend began; then down until a close rises thr above the lowest. thr = k x the 2-hour volatility
              (realized, or EUR/USD implied from EVZ), or a fixed percent for comparison.
A  swing      Hold the 2-hour trend's side; flip when it reverses.
B  breakout   While the 2-hour trend is up (down), wait until the last m 5-minute bars sit in a tight band
              (high - low <= b x 5-minute volatility x sqrt(m)), then buy (sell) a 5-minute close above (below) it.
              Stop at the band's other edge; exit when the 2-hour trend turns. After an exit, the next band can
              start a new trade in the same trend.

Timing  Decisions use closed bars only and fill at the next 5-minute open. A stop fills at the stop, or at the open
        if the price gaps through it. A 2-hour bar counts once its last 5-minute bar has closed.
Costs   0.01% per fill + slippage 0.05 x the last day's hourly volatility; carry from ratesdata/policy_rates.csv.
        Returns are per unit of notional, no leverage.

Run:  python research/nelstein2/nelstein2.py
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from fxsim.data import currencies  # noqa: E402
from fxsim.rates import load_changes, on_clock  # noqa: E402

DATA, EXTRA = ROOT / "currencydata_raw" / "5m", ROOT / "currencydata_raw" / "extra"
OUT = Path(__file__).resolve().parent / "results"
PAIRS = ["EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY", "EURJPY"]
START, SPLIT = "2003-01-01", "2016-01-01"          # tune before SPLIT, test from SPLIT to the end of the data
COMM, SLIP = 0.0001, 0.05
VOL_2H, VOL_5M = 120, 288                           # about two weeks of 2-hour bars; one day of 5-minute bars
BARS_2H_YEAR = 252 * 12
K_GRID = (4, 6, 8, 12, 16, 24)
FIXED_PCT = (1.0, 2.0)
KB_GRID, M_GRID, B_GRID = (6, 8, 12, 16), (12, 24, 48), (1.0, 1.5, 2.0)
YEAR_NS = 365.25 * 24 * 3600e9


# ---- data -------------------------------------------------------------------------------------------------
def load(pair):
    f = next(DATA.glob(f"{pair}_5m_*.csv"))
    df = pd.read_csv(f, index_col=0, parse_dates=True)
    df.index = df.index.as_unit("ns")   # pandas reads microseconds; every time sum below is in nanoseconds
    return df.loc[START:, ["open", "high", "low", "close"]]


def two_hour(df):
    r = df.resample("2h", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return r, (r.index + pd.Timedelta(hours=2)).asi8   # the time each 2-hour bar is complete


def sigma_realized(r2):
    return np.log(r2["close"]).diff().rolling(VOL_2H, min_periods=VOL_2H // 2).std().to_numpy()


def sigma_implied(r2):
    """2-hour sigma from the previous day's EVZ close (EVZ settles after the New York close, so same-day would peek)."""
    evz = pd.read_csv(EXTRA / "EVZ_EURUSD_impliedvol_daily_FRED.csv", index_col=0, parse_dates=True)["close"]
    days = r2.index.tz_convert(None).normalize()
    prev = evz.shift(1).reindex(evz.index.union(days)).ffill().reindex(days)
    return (prev.to_numpy() / 100) / np.sqrt(BARS_2H_YEAR)


# ---- the 2-hour trend ---------------------------------------------------------------------------------------
@njit(cache=True)
def zigzag(c, thr):
    n = len(c)
    d = np.zeros(n, np.int8)
    state, hi, lo = 0, c[0], c[0]
    for j in range(n):
        x, t = c[j], thr[j]
        if np.isnan(t):
            hi = lo = x
        elif state == 0:
            hi, lo = max(hi, x), min(lo, x)
            if x >= lo * (1 + t):
                state, hi = 1, x
            elif x <= hi * (1 - t):
                state, lo = -1, x
        elif state == 1:
            if x > hi:
                hi = x
            elif x <= hi * (1 - t):
                state, lo = -1, x
        else:
            if x < lo:
                lo = x
            elif x >= lo * (1 + t):
                state, hi = 1, x
        d[j] = state
    return d


def trend_on_5m(ts5, end2, d2):
    """The 2-hour trend known at the close of each 5-minute bar."""
    j = np.searchsorted(end2, ts5 + 300_000_000_000, side="right") - 1
    return np.where(j >= 0, d2[np.maximum(j, 0)], 0).astype(np.int8)


# ---- the backtest -------------------------------------------------------------------------------------------
@njit(cache=True)
def run(o, h, l, c, trend, long_sig, short_sig, band_hi, band_lo, cost, carry, dt, mode, i0, i1):
    """Per-bar net return and a trade log. mode 0 = swing, 1 = breakout."""
    ret = np.zeros(i1 - i0)
    T = np.zeros((i1 - i0, 6))   # side, entry bar, exit bar, entry price, exit price, reason (0 signal, 1 stop, 2 end)
    k = 0
    pos, mark, stop = 0, o[i0], np.nan
    tgt, tgt_stop, tgt_cost, pending = 0, np.nan, 0.0, False
    for i in range(i0, i1):
        r = 0.0
        if pos != 0:                                        # the gap from the last close to this open
            r += pos * (o[i] / mark - 1)
        mark = o[i]
        if pending and tgt != pos:
            r -= abs(tgt - pos) * tgt_cost
            if pos != 0:
                T[k - 1, 2], T[k - 1, 4], T[k - 1, 5] = i, o[i], 0
            if tgt != 0:
                T[k, 0], T[k, 1], T[k, 3] = tgt, i, o[i]
                k += 1
                stop = tgt_stop
            pos = tgt
        pending = False
        if pos != 0 and mode == 1 and ((pos == 1 and l[i] <= stop) or (pos == -1 and h[i] >= stop)):
            px = min(stop, o[i]) if pos == 1 else max(stop, o[i])   # an open already past the stop fills at the open
            r += pos * (px / mark - 1) - cost[i - 1]
            T[k - 1, 2], T[k - 1, 4], T[k - 1, 5] = i, px, 1
            pos = 0
        if pos != 0:
            r += pos * (c[i] / mark - 1) + pos * carry[i] * dt[i]
        mark = c[i]
        if i < i1 - 1:                                      # decide at this close, fill at the next open
            if mode == 0:
                tgt, tgt_stop = trend[i], np.nan
                pending = tgt != pos
            elif pos != 0 and trend[i] != pos:
                tgt, pending = 0, True
            elif pos == 0 and trend[i] == 1 and long_sig[i]:
                tgt, tgt_stop, pending = 1, band_lo[i], True
            elif pos == 0 and trend[i] == -1 and short_sig[i]:
                tgt, tgt_stop, pending = -1, band_hi[i], True
            tgt_cost = cost[i]
        ret[i - i0] = r
    if pos != 0:                                            # close what is left at the last close
        ret[-1] -= cost[i1 - 1]
        T[k - 1, 2], T[k - 1, 4], T[k - 1, 5] = i1 - 1, c[i1 - 1], 2
    return ret, T[:k]


# ---- measures -----------------------------------------------------------------------------------------------
def measures(ret, ts, trades, all_ts):
    day = ts // 86_400_000_000_000
    starts = np.r_[0, np.flatnonzero(np.diff(day)) + 1]
    daily = np.expm1(np.add.reduceat(np.log1p(ret), starts))
    years = (ts[-1] - ts[0]) / YEAR_NS
    eq = pd.Series(np.cumprod(1 + daily), index=pd.to_datetime(day[starts] * 86_400_000_000_000))
    per_year = len(daily) / years
    ix = trades[:, 1:3].astype(np.int64)
    held = (all_ts[ix[:, 1]] - all_ts[ix[:, 0]]) / 3.6e12 if len(trades) else np.array([0.0])
    gross = trades[:, 0] * (trades[:, 4] / trades[:, 3] - 1) if len(trades) else np.array([0.0])
    return {"total_%": (eq.iloc[-1] - 1) * 100,
            "annual_%": (eq.iloc[-1] ** (1 / years) - 1) * 100,
            "sharpe": daily.mean() / daily.std() * np.sqrt(per_year) if daily.std() > 0 else 0.0,
            "max_dd_%": ((eq / eq.cummax()) - 1).min() * -100,
            "trades": len(trades), "trades_per_year": len(trades) / years,
            "win_%": (gross > 0).mean() * 100, "avg_hold_h": float(np.mean(held))}, eq


# ---- one pair -----------------------------------------------------------------------------------------------
def prepare(pair):
    df = load(pair)
    ts = df.index.asi8
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    s5 = np.log(df["close"]).diff().rolling(VOL_5M, min_periods=VOL_5M // 2).std()
    cost = (COMM + SLIP * s5 * np.sqrt(12)).fillna(1.0).to_numpy()   # no trading before volatility is known
    base, quote = currencies(pair)
    rates = on_clock(load_changes(), df.index, (base, quote))
    carry = (rates[base] - rates[quote]) / 100
    dt = np.append(np.diff(ts), 0) / YEAR_NS
    bands = {}
    for m in M_GRID:
        hi = df["high"].rolling(m).max().shift(1)
        lo = df["low"].rolling(m).min().shift(1)
        width = (hi - lo) / df["close"].shift(1)
        bands[m] = (hi.to_numpy(), lo.to_numpy(), width.to_numpy(), (s5.shift(1) * np.sqrt(m)).to_numpy())
    r2, end2 = two_hour(df)
    split = np.searchsorted(ts, pd.Timestamp(SPLIT, tz="UTC").value)
    return dict(df=df, ts=ts, o=o, h=h, l=l, c=c, cost=cost, carry=carry, dt=dt, bands=bands, r2=r2, end2=end2,
                split=split)


def backtest(P, thr, mode, m=None, b=None, i0=None, i1=None, band_stop=True):
    d2 = zigzag(P["r2"]["close"].to_numpy(), thr)
    trend = trend_on_5m(P["ts"], P["end2"], d2)
    if mode == 1:
        hi, lo, width, unit = P["bands"][m]
        tight = width <= b * unit
        long_sig, short_sig = tight & (P["c"] > hi), tight & (P["c"] < lo)
        if not band_stop:   # a NaN stop is never hit: out only when the 2-hour trend turns
            hi = lo = np.full(len(P["c"]), np.nan)
    else:
        hi = lo = np.zeros(len(P["c"]))
        long_sig = short_sig = np.zeros(len(P["c"]), np.bool_)
    i0 = 0 if i0 is None else i0
    i1 = len(P["c"]) if i1 is None else i1
    ret, trades = run(P["o"], P["h"], P["l"], P["c"], trend, long_sig, short_sig, hi, lo, P["cost"], P["carry"],
                      P["dt"], mode, i0, i1)
    return measures(ret, P["ts"][i0:i1], trades, P["ts"])


def settings(sig):
    """Every setting tested: (variant, label, thr array, mode, m, b, band stop)."""
    for k in K_GRID:
        yield "A swing", f"k={k}", k * sig, 0, None, None, False
    for p in FIXED_PCT:
        yield "A swing fixed", f"{p:g}%", np.full_like(sig, p / 100), 0, None, None, False
    for variant, stop in (("B breakout", True), ("B breakout, flip exit only", False)):
        for k in KB_GRID:
            for m in M_GRID:
                for b in B_GRID:
                    yield variant, f"k={k} m={m} b={b:g}", k * sig, 1, m, b, stop


def study(pair, P, sig, tag, test_end=None):
    rows, curves = [], {}
    n = len(P["c"]) if test_end is None else np.searchsorted(P["ts"], pd.Timestamp(test_end, tz="UTC").value)
    for variant, label, thr, mode, m, b, stop in settings(sig):
        tr, _ = backtest(P, thr, mode, m, b, 0, P["split"], stop)
        te, eq = backtest(P, thr, mode, m, b, P["split"], n, stop)
        rows.append({"pair": pair, "sigma": tag, "variant": variant, "setting": label,
                     **{f"train_{x}": v for x, v in tr.items()}, **{f"test_{x}": v for x, v in te.items()}})
        curves[(variant, label)] = eq
    return rows, curves


def main():
    OUT.mkdir(exist_ok=True)
    all_rows, picked = [], {}
    for pair in PAIRS:
        t = time.time()
        P = prepare(pair)
        rows, curves = study(pair, P, sigma_realized(P["r2"]), "realized")
        all_rows += rows
        g = pd.DataFrame(rows)
        for variant in ("A swing", "B breakout", "B breakout, flip exit only"):
            best = g[g.variant == variant].sort_values("train_sharpe").iloc[-1]
            picked[(pair, variant)] = (best["setting"], curves[(variant, best["setting"])])
        picked[(pair, "A swing fixed 2%")] = ("2%", curves[("A swing fixed", "2%")])
        if pair == "EURUSD":   # implied-vol sizing, over the dates EVZ exists, against realized on the same dates
            iv = sigma_implied(P["r2"])
            rv = np.where(np.isnan(iv), np.nan, sigma_realized(P["r2"]))
            for tag, sig in (("realized, EVZ dates", rv), ("implied (EVZ)", iv)):
                all_rows += study(pair, P, sig, tag, test_end="2025-03-11")[0]
        print(f"{pair}: {len(P['c']):,} bars, {time.time() - t:.0f}s", flush=True)
    grid = pd.DataFrame(all_rows)
    grid.to_csv(OUT / "grid.csv", index=False)
    pd.to_pickle(picked, OUT / "picked_curves.pkl")
    print("wrote", OUT / "grid.csv")


if __name__ == "__main__":
    main()
