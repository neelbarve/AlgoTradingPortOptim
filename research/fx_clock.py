"""The numbers behind two of the app's studies, on all nine pairs: Seasonality (studies/seasonality.md) and the
"our data" tables of What Moves FX (studies/what-moves-fx.md). Prints each table as markdown to paste in.

Seasonality: for the hourly return and for its size, 16 candidate regressions (every mix of hour-of-day dummies,
weekday dummies, a daily cycle and a weekly cycle, three harmonics each) are fitted on 2015-2023; the lowest BIC wins
and is scored on 2024 on (share of the variance it explains against the training mean).
What Moves FX: July 2020 to June 2025, the span of the US Treasury bond file. Payrolls dates follow the BLS rule (the
third Friday after the week holding the 12th), released 8:30 New York time; the yield move is minus the bond's
log return. EUR/JPY has no dollar side, so the dollar tables leave it out.

Run:  python research/fx_clock.py
"""
import sys
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fxapp import compute  # noqa: E402
from fxapp.theme import pair_name  # noqa: E402

FIT_END, CHECK_FROM = "2023-12-31", "2024-01-01"
NEWS = ("2020-07-01", "2025-06-30")
PARTS = ("hour", "weekday", "daily", "weekly")


def design(ix: pd.DatetimeIndex, parts) -> np.ndarray:
    cols = [np.ones(len(ix))]
    h, d = ix.hour.to_numpy(), ix.dayofweek.to_numpy()
    if "hour" in parts:
        cols += [(h == k).astype(float) for k in range(1, 24)]
    if "weekday" in parts:
        cols += [(d == k).astype(float) for k in (1, 2, 3, 4, 6)]
    for name, t, period in (("daily", h, 24), ("weekly", d * 24 + h, 168)):
        if name in parts:
            cols += [f(2 * np.pi * k * t / period) for k in (1, 2, 3) for f in (np.sin, np.cos)]
    return np.column_stack(cols)


def label(parts) -> str:
    if not parts:
        return "No seasonality"
    if set(parts) == {"daily", "weekly"}:
        return "Daily and weekly cycles"
    names = {"hour": "hour of day", "weekday": "day of week", "daily": "daily cycle", "weekly": "weekly cycle"}
    text = ", ".join(names[p] for p in parts[:-1]) + (" and " if len(parts) > 1 else "") + names[parts[-1]]
    return text[0].upper() + text[1:]


def best_model(y: pd.Series) -> tuple[str, float]:
    """The lowest-BIC candidate on the fitting years, and the share of the check years' variance it explains."""
    fit, chk = y[:FIT_END], y[CHECK_FROM:]
    best = None
    for mask in product((0, 1), repeat=4):
        parts = tuple(p for p, m in zip(PARTS, mask) if m)
        X = design(fit.index, parts)
        beta = np.linalg.lstsq(X, fit.to_numpy(), rcond=None)[0]
        sse = float(((fit.to_numpy() - X @ beta) ** 2).sum())
        bic = len(fit) * np.log(sse / len(fit)) + X.shape[1] * np.log(len(fit))
        if best is None or bic < best[0]:
            best = (bic, parts, beta)
    _, parts, beta = best
    pred = design(chk.index, parts) @ beta
    base = ((chk - fit.mean()) ** 2).sum()
    return label(parts), float(1 - ((chk.to_numpy() - pred) ** 2).sum() / base)


def md(header, rows) -> str:
    return "\n".join(["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
                     + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def payrolls_hours(ix: pd.DatetimeIndex) -> list[pd.Timestamp]:
    out = []
    for m in pd.date_range("2020-06-01", "2025-06-01", freq="MS"):
        d12 = m + pd.Timedelta(days=11)
        saturday = d12 + pd.Timedelta(days=(5 - d12.dayofweek) % 7)
        friday = saturday + pd.Timedelta(days=20)   # the third Friday after the reference week
        t = pd.Timestamp(f"{friday:%Y-%m-%d} 08:30", tz="America/New_York").tz_convert("UTC").floor("h")
        if t in ix:
            out.append(t)
    return out


def main():
    frames = compute.market()["frames"]
    ret = pd.DataFrame({p: np.log(f["close"]).diff() for p, f in frames.items()}).dropna() * 1e4   # basis points

    print("## Seasonality\n")
    rows = []
    for p in ret:
        r_lab, _ = best_model(ret[p])
        s_lab, s_r2 = best_model(ret[p].abs())
        rows.append([pair_name(p), r_lab, s_lab, f"{100 * s_r2:.1f}%"])
    print(md(["Pair", "Best model for returns", "Best model for move size", "Move size explained out of sample"], rows))
    eu = ret["EURUSD"]["2024":"2025"].abs()
    prof = eu.groupby(eu.index.hour).mean() / eu.mean()
    for half in (range(12), range(12, 24)):
        print("\n" + md(["Hour"] + [f"{h:02d}" for h in half], [["Move"] + [f"{prof[h]:.2f}" for h in half]]))

    r = ret[NEWS[0]:NEWS[1]]
    bond = pd.read_csv(next((ROOT / "currencydata_raw").glob("USTBOND.TRUSD_1h_*.csv")), index_col=0, parse_dates=True)
    bond.index = pd.to_datetime(bond.index, utc=True)
    yld = (-np.log(bond["close"]).diff() * 1e4).reindex(r.index)
    usd = [p for p in r if "USD" in p]
    dollar = pd.DataFrame({p: r[p] * (1 if p.startswith("USD") else -1) for p in usd})

    print("\n## Median hourly move by hour (bp)\n")
    med = r.abs().groupby(r.index.hour).median()
    print(md(["Hour (UTC)"] + [pair_name(p) for p in r], [[f"{h:02d}"] + [f"{med.loc[h, p]:.1f}" for p in r] for h in med.index]))

    nfp = payrolls_hours(r.index)
    is_nfp = r.index.isin(nfp)
    print(f"\n## Payrolls: {len(nfp)} releases, {nfp[0]:%b %Y} to {nfp[-1]:%b %Y}\n")
    ny = r.index.tz_convert("America/New_York")
    same = (ny.dayofweek == 4) & (ny.hour == 8) & ~is_nfp
    print(md(["Pair", "Payrolls hour", "Same hour, other Fridays", "Any hour", "Share of all variance in payrolls hours"],
             [[pair_name(p), f"{r[p][is_nfp].abs().median():.1f} bp", f"{r[p][same].abs().median():.1f} bp",
               f"{r[p].abs().median():.1f} bp", f"{100 * (r[p][is_nfp] ** 2).sum() / (r[p] ** 2).sum():.1f}%"] for p in r]))
    print("\n" + md(["Pair", "Payrolls hour", "All other hours"],
                    [[pair_name(p), f"{dollar[p][is_nfp].corr(yld[is_nfp]):.2f}", f"{dollar[p][~is_nfp].corr(yld[~is_nfp]):.2f}"]
                     for p in usd]))
    good, bad = is_nfp & (yld > 0).to_numpy(), is_nfp & (yld < 0).to_numpy()
    print(f"\ngood {good.sum()}, bad {bad.sum()}\n")
    print(md(["Pair", "Good report (yields up)", "Bad report (yields down)", "Average size, good", "Average size, bad"],
             [[pair_name(p), f"{dollar[p][good].mean():+.1f} bp", f"{dollar[p][bad].mean():+.1f} bp",
               f"{dollar[p][good].abs().mean():.1f} bp", f"{dollar[p][bad].abs().mean():.1f} bp"] for p in usd]))
    rows = []
    for p in r:
        x = r[p]
        nxt = {k: x.rolling(k).sum().shift(-k) for k in (1, 3, 6)}
        a = x[is_nfp]
        rows.append([pair_name(p), f"{a.corr(nxt[1][is_nfp]):+.2f}", f"{100 * (np.sign(a) == np.sign(nxt[1][is_nfp])).mean():.0f}%",
                     f"{a.corr(nxt[3][is_nfp]):+.2f}", f"{a.corr(nxt[6][is_nfp]):+.2f}"])
    print("\n" + md(["Pair", "Next 1 h corr.", "Same direction, next 1 h", "Next 3 h corr.", "Next 6 h corr."], rows))

    daily = dollar.resample("1D").sum()
    daily = daily[(daily != 0).any(axis=1)]
    dxy = pd.read_csv(next((ROOT / "currencydata_raw").glob("DOLLAR.IDXUSD_1h_*.csv")), index_col=0, parse_dates=True)["close"]
    dxy.index = pd.to_datetime(dxy.index, utc=True)
    dxy_d = np.log(dxy.resample("1D").last()).diff().reindex(daily.index)
    c = daily.corr().where(~np.eye(len(usd), dtype=bool)).stack()
    print(f"\ndollar index daily corr {daily.corrwith(dxy_d).min():.2f} to {daily.corrwith(dxy_d).max():.2f}; "
          f"dollar legs with each other {c.min():.2f} to {c.max():.2f}; USD/JPY with yields, daily "
          f"{daily['USDJPY'].corr(yld.resample('1D').sum().reindex(daily.index)):.2f}")


if __name__ == "__main__":
    main()
