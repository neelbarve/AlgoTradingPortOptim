"""Builds results/report.html and results/trades.csv from results/grid.csv (run nelstein2.py first).

Run:  python research/nelstein2/report.py
"""
import base64
import io
import sys
from html import escape
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nelstein2 as N  # noqa: E402

OUT = N.OUT
HOLD = ("2024-01-01", "2025-06-30")      # the main project's simulation window
VARIANTS = ["A swing", "B breakout", "B breakout, flip exit only"]
COLORS = {"A swing": "#2a6fdb", "B breakout": "#d1495b", "B breakout, flip exit only": "#e09f3e",
          "A swing fixed 2%": "#8a8a8a"}
FINDINGS = Path(__file__).resolve().parent / "findings.html"   # my reading of the numbers, written after the run


def png(fig):
    b = io.BytesIO()
    fig.savefig(b, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return f'<img src="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}">'


def table(df, fmt=None):
    fmt = fmt or {}
    head = "".join(f"<th>{escape(str(c))}</th>" for c in df.columns)
    rows = ""
    for _, r in df.iterrows():
        cells = ""
        for c in df.columns:
            v = r[c]
            s = fmt[c].format(v) if c in fmt and pd.notna(v) else escape(str(v))
            cls = ' class="neg"' if isinstance(v, (int, float, np.floating)) and v < 0 and c in fmt else ""
            cells += f"<td{cls}>{s}</td>"
        rows += f"<tr>{cells}</tr>"
    return f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"


def parse(setting):
    kv = dict(x.split("=") for x in setting.split()) if "=" in setting else {}
    return {k: float(v) for k, v in kv.items()}


def picked_trades(grid):
    """Re-run each pair's picked settings over the test years and log every trade."""
    out, curves = [], {}
    for pair in N.PAIRS:
        P = N.prepare(pair)
        sig = N.sigma_realized(P["r2"])
        g = grid[(grid.pair == pair) & (grid.sigma == "realized")]
        for variant in VARIANTS + ["A swing fixed 2%"]:
            if variant == "A swing fixed 2%":
                setting, thr, mode, m, b, stop = "2%", np.full_like(sig, 0.02), 0, None, None, False
            else:
                setting = g[g.variant == variant].sort_values("train_sharpe").iloc[-1]["setting"]
                p = parse(setting)
                thr, mode = p["k"] * sig, 0 if variant.startswith("A") else 1
                m, b = (int(p["m"]), p["b"]) if mode else (None, None)
                stop = variant == "B breakout"
            d2 = N.zigzag(P["r2"]["close"].to_numpy(), thr)
            trend = N.trend_on_5m(P["ts"], P["end2"], d2)
            if mode:
                hi, lo, width, unit = P["bands"][m]
                tight = width <= b * unit
                ls, ss = tight & (P["c"] > hi), tight & (P["c"] < lo)
                if not stop:
                    hi = lo = np.full(len(P["c"]), np.nan)
            else:
                hi = lo = np.zeros(len(P["c"]))
                ls = ss = np.zeros(len(P["c"]), np.bool_)
            ret, T = N.run(P["o"], P["h"], P["l"], P["c"], trend, ls, ss, hi, lo, P["cost"], P["carry"], P["dt"],
                           mode, P["split"], len(P["c"]))
            _, eq = N.measures(ret, P["ts"][P["split"]:], T, P["ts"])
            r0, _ = N.run(P["o"], P["h"], P["l"], P["c"], trend, ls, ss, hi, lo, np.zeros(len(P["c"])),
                          np.zeros(len(P["c"])), P["dt"], mode, P["split"], len(P["c"]))
            gross, _ = N.measures(r0, P["ts"][P["split"]:], T, P["ts"])   # same trades, no costs or carry
            curves[(pair, variant)] = (setting, eq, gross["annual_%"], gross["sharpe"])
            ix = T[:, 1:3].astype(int)
            out.append(pd.DataFrame({
                "pair": pair, "variant": variant, "setting": setting,
                "side": np.where(T[:, 0] > 0, "long", "short"),
                "entry_time_utc": pd.to_datetime(P["ts"][ix[:, 0]]), "exit_time_utc": pd.to_datetime(P["ts"][ix[:, 1]]),
                "entry": T[:, 3], "exit": T[:, 4],
                "exit_reason": pd.Series(T[:, 5]).map({0: "2h trend turned", 1: "band stop", 2: "end of data"}),
                "move_%": T[:, 0] * (T[:, 4] / T[:, 3] - 1) * 100,
                "hours_held": (P["ts"][ix[:, 1]] - P["ts"][ix[:, 0]]) / 3.6e12}))
        print(pair, "trades logged", flush=True)
    return pd.concat(out, ignore_index=True), curves


def equity_chart(curves):
    fig, axes = plt.subplots(3, 2, figsize=(12, 10), sharex=True)
    for ax, pair in zip(axes.flat, N.PAIRS):
        for variant in ["A swing fixed 2%"] + VARIANTS:
            setting, eq = curves[(pair, variant)][:2]
            ax.plot(eq.index, (eq - 1) * 100, color=COLORS[variant], lw=1.3 if variant != "A swing fixed 2%" else 1,
                    ls="--" if variant == "A swing fixed 2%" else "-", label=f"{variant} ({setting})")
        ax.axhline(0, color="#999", lw=0.6)
        ax.axvspan(pd.Timestamp(HOLD[0]), pd.Timestamp(HOLD[1]), color="#f2e8c9", alpha=0.6, lw=0)
        ax.set_title(pair[:3] + "/" + pair[3:], loc="left", fontsize=11, fontweight="bold")
        ax.set_ylabel("% of notional")
        ax.legend(fontsize=7, loc="upper left", frameon=False)
        ax.grid(alpha=0.25)
    fig.suptitle("Out of sample, 2016 to Nov 2026: each variant at the setting that did best before 2016 "
                 "(shaded: the project's 2024-01 to 2025-06 window)", fontsize=11)
    return png(fig)


def robustness_chart(grid):
    g = grid[grid.sigma == "realized"]
    fig, ax = plt.subplots(figsize=(7, 5))
    for variant in ["A swing", "A swing fixed"] + VARIANTS[1:]:
        s = g[g.variant == variant]
        ax.scatter(s.train_sharpe, s.test_sharpe, s=14, alpha=0.6, label=variant,
                   color=COLORS.get(variant, "#8a8a8a"))
    lim = [min(g.train_sharpe.min(), g.test_sharpe.min()) - 0.1, max(g.train_sharpe.max(), g.test_sharpe.max()) + 0.1]
    ax.plot(lim, lim, color="#bbb", lw=0.8)
    ax.axhline(0, color="#999", lw=0.6); ax.axvline(0, color="#999", lw=0.6)
    ax.set_xlabel("Sharpe 2003-2015 (tuning)"); ax.set_ylabel("Sharpe 2016-2026 (test)")
    ax.legend(fontsize=8, frameon=False); ax.grid(alpha=0.25)
    ax.set_title("Every setting on every pair, after costs", fontsize=10)
    return png(fig)


def window_return(eq, a, b):
    s = eq.loc[a:b]
    if len(s) < 2:
        return np.nan
    before = eq.loc[:a]
    start = before.iloc[-2] if len(before) > 1 else 1.0
    return (s.iloc[-1] / start - 1) * 100


def main():
    grid = pd.read_csv(OUT / "grid.csv")
    trades, curves = picked_trades(grid)
    trades.to_csv(OUT / "trades.csv", index=False)

    real = grid[grid.sigma == "realized"]
    rows = []
    for pair in N.PAIRS:
        for variant in VARIANTS + ["A swing fixed 2%"]:
            setting, eq, g_ann, g_sh = curves[(pair, variant)]
            g = real[(real.pair == pair) & (real.variant == ("A swing fixed" if variant.endswith("2%") else variant))
                     & (real.setting == setting)].iloc[0]
            rows.append({"pair": pair, "variant": variant, "setting": setting,
                         "Sharpe 03-15": g.train_sharpe, "Sharpe test": g.test_sharpe,
                         "annual % test": g["test_annual_%"], "no-cost annual %": g_ann, "no-cost Sharpe": g_sh, "max DD % test": g["test_max_dd_%"],
                         "trades/yr": g.test_trades_per_year, "win %": g["test_win_%"], "avg hours": g.test_avg_hold_h,
                         "2024-01..2025-06 %": window_return(eq, *HOLD)})
    picked = pd.DataFrame(rows)
    pooled = picked.groupby("variant", sort=False)[["Sharpe 03-15", "Sharpe test", "annual % test", "no-cost annual %", "no-cost Sharpe",
                                                     "2024-01..2025-06 %"]].mean().reset_index()

    rob = (real.groupby(["variant"], sort=False)
           .agg(settings=("test_sharpe", "size"), median_train_sharpe=("train_sharpe", "median"),
                median_test_sharpe=("test_sharpe", "median"), best_test_sharpe=("test_sharpe", "max"),
                share_test_positive=("test_sharpe", lambda s: (s > 0).mean() * 100),
                median_trades_yr=("test_trades_per_year", "median")).reset_index())
    rank_corr = real.groupby("variant")[["train_sharpe", "test_sharpe"]].apply(
        lambda d: d.train_sharpe.corr(d.test_sharpe, method="spearman"))
    rob["train/test rank corr"] = rob.variant.map(rank_corr)

    ev = grid[grid.pair.eq("EURUSD") & grid.sigma.isin(["realized, EVZ dates", "implied (EVZ)"])
              & grid.variant.isin(["A swing", "B breakout", "B breakout, flip exit only"])]
    evt = (ev.groupby(["variant", "sigma"], sort=False)
           .agg(median_test_sharpe=("test_sharpe", "median"), best_train_sharpe=("train_sharpe", "max"),
                share_test_positive=("test_sharpe", lambda s: (s > 0).mean() * 100),
                median_trades_yr=("test_trades_per_year", "median")).reset_index())
    pick_ev = ev.loc[ev.groupby(["variant", "sigma"]).train_sharpe.idxmax(),
                     ["variant", "sigma", "setting", "train_sharpe", "test_sharpe", "test_annual_%"]]

    recent = trades[trades.variant == "A swing"].groupby("pair").tail(4)
    recent = recent[["pair", "setting", "side", "entry_time_utc", "exit_time_utc", "entry", "exit", "exit_reason",
                     "move_%", "hours_held"]]

    f2 = {"Sharpe 03-15": "{:.2f}", "Sharpe test": "{:.2f}", "annual % test": "{:+.1f}", "no-cost annual %": "{:+.1f}", "no-cost Sharpe": "{:.2f}", "max DD % test": "{:.1f}",
          "trades/yr": "{:.0f}", "win %": "{:.0f}", "avg hours": "{:.0f}", "2024-01..2025-06 %": "{:+.1f}"}
    findings = FINDINGS.read_text(encoding="utf-8") if FINDINGS.exists() else "<p>(findings not written yet)</p>"
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Nelstein2 results</title>
<style>
:root {{ --bg:#fbfaf7; --fg:#1d1d1f; --mute:#666; --line:#e3e0d8; --neg:#b3261e; --card:#fff; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#17181a; --fg:#e8e6e1; --mute:#a3a09a; --line:#34332f;
  --neg:#ff8a80; --card:#202124; }} img {{ background:#fff; border-radius:6px; }} }}
body {{ background:var(--bg); color:var(--fg); font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;
  max-width:1120px; margin:0 auto; padding:24px 16px 64px; }}
h1 {{ font-size:26px; margin:0 0 4px; }} h2 {{ font-size:19px; margin:36px 0 8px; border-bottom:1px solid var(--line);
  padding-bottom:4px; }} .sub {{ color:var(--mute); margin:0 0 20px; }}
img {{ max-width:100%; height:auto; }}
.scroll {{ overflow-x:auto; }} table {{ border-collapse:collapse; font-size:13px; margin:8px 0; background:var(--card); }}
th, td {{ padding:4px 9px; border-bottom:1px solid var(--line); text-align:right; white-space:nowrap; }}
th {{ text-align:right; font-weight:600; }} td:first-child, th:first-child, td:nth-child(2), th:nth-child(2),
td:nth-child(3), th:nth-child(3) {{ text-align:left; }}
.neg {{ color:var(--neg); }} .note {{ color:var(--mute); font-size:13px; }}
code {{ font-size:13px; }}
</style></head><body>
<h1>Nelstein2: 2-hour swings, 5-minute entries</h1>
<p class="sub">Six pairs, 5-minute HistData candles 2003 to Nov 2026. Settings picked on 2003-2015, tested on 2016 to
Nov 2026. All numbers after 0.01% commission per fill, volatility-scaled slippage and carry at the policy-rate gap.
Returns are per unit of notional with no leverage.</p>
{findings}
<h2>Out-of-sample equity</h2>
{equity_chart(curves)}
<h2>The picked settings</h2>
<p class="note">Each variant's setting is the one with the best Sharpe on 2003-2015 for that pair; "A swing fixed 2%"
is your original 2% trailing reversal with no tuning. The last column is the main project's simulation window.</p>
<div class="scroll">{table(picked, f2)}</div>
<p class="note">Average over the six pairs:</p>
<div class="scroll">{table(pooled, f2)}</div>
<h2>Recent trades (A swing, last four per pair)</h2>
<p class="note">Every trade of every picked setting is in <code>results/trades.csv</code> ({len(trades):,} trades).
Times are UTC; a fill is the open of the 5-minute bar after the decision.</p>
<div class="scroll">{table(recent, {"entry": "{:.5f}", "exit": "{:.5f}", "move_%": "{:+.2f}", "hours_held": "{:.0f}"})}</div>
<h2>Is the best setting luck? The whole grid</h2>
<p class="note">Every setting tried, all six pairs pooled. If tuning found something real, settings that did well before
2016 should also do well after (rank correlation above zero) and most settings would be profitable.</p>
<div class="scroll">{table(rob, {"median_train_sharpe": "{:.2f}", "median_test_sharpe": "{:.2f}", "best_test_sharpe": "{:.2f}",
                                 "share_test_positive": "{:.0f}%", "median_trades_yr": "{:.0f}",
                                 "train/test rank corr": "{:.2f}"})}</div>
{robustness_chart(grid)}
<h2>Implied volatility (EVZ) to size the swings, EUR/USD</h2>
<p class="note">EVZ is the only free FX implied-vol series (EUR/USD, Nov 2007 to Mar 2025). The threshold uses the
previous day's EVZ close, scaled to 2 hours. Both rows run on exactly the dates EVZ exists: tuning Nov 2007-2015,
test 2016 to 11 Mar 2025.</p>
<div class="scroll">{table(evt, {"median_test_sharpe": "{:.2f}", "best_train_sharpe": "{:.2f}",
                                 "share_test_positive": "{:.0f}%", "median_trades_yr": "{:.0f}"})}</div>
<div class="scroll">{table(pick_ev, {"train_sharpe": "{:.2f}", "test_sharpe": "{:.2f}", "test_annual_%": "{:+.1f}"})}</div>
<h2>The rules as coded</h2>
<ul>
<li><b>2-hour trend.</b> 2-hour candles (UTC even hours) from the 5-minute data. Up until a 2-hour close is
thr below the highest close since the trend began, then down until a close is thr above the lowest. thr = k x the
standard deviation of the last 120 two-hour returns (about two weeks), or a flat 1% / 2%. A 2-hour bar counts once
its last 5-minute bar has closed.</li>
<li><b>A swing.</b> Long while the 2-hour trend is up, short while down; flip at the next 5-minute open after a reversal.</li>
<li><b>B breakout.</b> While the 2-hour trend is up (down), a band is the last m 5-minute bars when their high-low
range is at most b x the 5-minute volatility x sqrt(m). A 5-minute close above (below) the band buys (sells) at the
next open. With no band, no trade. Exit when the 2-hour trend turns; "B breakout" also stops out at the band's other
edge (a gap fills at the open) and can re-enter on the next band; "flip exit only" has no band stop.</li>
<li><b>Costs.</b> 0.01% per fill plus slippage of 0.05 x the last day's hourly volatility (about 0.015% on
EUR/USD); a reversal pays both legs. Carry accrues at the base minus quote policy rate. No 2.5% trailing stop: the
2-hour reversal is the trailing stop.</li>
<li><b>Grid.</b> A: k in {", ".join(map(str, N.K_GRID))}. B: k in {", ".join(map(str, N.KB_GRID))}, m in
{", ".join(map(str, N.M_GRID))} bars, b in {", ".join(f"{x:g}" for x in N.B_GRID)}. Picked by Sharpe of daily returns.</li>
</ul>
<p class="note">Code: <code>research/nelstein2/nelstein2.py</code> (grid) and <code>report.py</code> (this page).</p>
</body></html>"""
    (OUT / "report.html").write_text(html, encoding="utf-8")
    picked.to_csv(OUT / "picked.csv", index=False)
    print("wrote", OUT / "report.html")


if __name__ == "__main__":
    main()
