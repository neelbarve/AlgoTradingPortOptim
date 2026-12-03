"""Draw the one-picture project overview into fxapp/assets/architecture.png (the Architecture page and the PDF).

Seven slabs in a cabinet (oblique 3D) projection, data at the bottom and outputs at the top, each slab carrying its
main components; arrows show each layer feeding the one above, and the side panel lists the headline findings.

    python tools/make_architecture.py      # from the project folder
"""
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "fxapp" / "assets" / "architecture.png"
# bottom to top: (name, one-line role, color, components)
LAYERS = [
    ("Data", "everything is read once, by UTC time", "#2a78d6",
     ["Hourly candles\nbuilt from 5-min","5-minute candles\n9 pairs, 2015 on", "Policy rates\nBIS, ECB", "CPI, 10 economies\n+ US release times",
      "VIX, EVZ", "CME futures\nvolume", "USD/CNY, CNH", "Live news\n8 feeds + GDELT"]),
    ("Feature store", "one daily row per pair, known before the day", "#1baf7a",
     ["Momentum\n1d to 1y", "Reversal", "Carry", "Inflation gap", "CPI surprise", "VIX level\nand change",
      "Volume-implied\nvolatility", "Cointegration\npressure", "News mentions\nand tone"]),
    ("Models", "fitted walk-forward, on the past only", "#6250d6",
     ["Signal model\ndaily bias (logit)", "GARCH per pair\norder by BIC", "DCC\ncorrelations", "HAR + volume\nvolatility",
      "Engle-Granger\ncointegration"]),
    ("Strategies", "each tuned, then frozen", "#eda100",
     ["SMA", "MACD", "Carry", "SMA × MACD", "Time-series\nmomentum", "Carry +\nmomentum", "Value\n(long-run)",
      "Day-open\nbands", "Pairs\ntrading", "Sharp\nmoves"]),
    ("Portfolio and risk", "how much of each signal to hold", "#eb6834",
     ["Estimation", "Optimizer\nsizing", "Rebalancing\nclock + US CPI", "GARCH book\nt, refit, DCC", "Carry crash\nfilter",
      "Stress tests\n38 scenarios"]),
    ("Execution", "simulated like a broker would fill it", "#e34948",
     ["Spread +\nslippage", "Commission", "Trailing stops,\ntake-profits", "Rollover\ninterest", "Margin and\nleverage"]),
    ("Outputs", "what you look at", "#52514e",
     ["Dash app\n10-step flow", "Equity and P&L\nby pair, month", "Every trade\nand order", "Validation\nreport", "Reports\n(PDF)"]),
]
FINDINGS = [
    "All eleven strategies on all nine pairs: -17.6% on unseen Jan 2024 to Jun 2025, Sharpe -1.76",
    "GARCH book sizes the strategies' side: t errors, monthly refit, DCC, shrunk means",
    "Pairs trading is now a strategy: each quarter's cointegrated spreads, netted per pair",
    "Signal model: 50.8% right on days with a view (2017 on), no edge after costs yet",
    "Volume adds to volatility forecasts on 3 of 4 pairs; tracks EVZ (0.66)",
    "News engine: live keywords now, a model feature once history builds",
]

W, D, T, GAP = 15.0, 4.6, 0.62, 2.55       # slab width, depth, thickness, step between slabs
KX, KY = 0.55, 0.38                          # cabinet projection: depth recedes up and to the right


def P(x, y, z):
    return (x + KX * y, z + KY * y)


def shade(hex_color: str, f: float) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    mix = (lambda c: int(c + (255 - c) * f)) if f > 0 else (lambda c: int(c * (1 + f)))
    return "#%02x%02x%02x" % (mix(r), mix(g), mix(b))


def slab(ax, z, name, role, color, parts):
    top = [P(0, 0, z + T), P(W, 0, z + T), P(W, D, z + T), P(0, D, z + T)]
    front = [P(0, 0, z), P(W, 0, z), P(W, 0, z + T), P(0, 0, z + T)]
    side = [P(W, 0, z), P(W, D, z), P(W, D, z + T), P(W, 0, z + T)]
    ax.add_patch(Polygon(side, closed=True, fc=shade(color, -0.35), ec="white", lw=1.2))
    ax.add_patch(Polygon(front, closed=True, fc=color, ec="white", lw=1.2))
    ax.add_patch(Polygon(top, closed=True, fc=shade(color, 0.82), ec="white", lw=1.2))
    ax.text(*P(0.25, 0, z + T / 2), name, color="white", fontsize=15, fontweight="bold", va="center")
    ax.text(*P(W - 0.25, 0, z + T / 2), role, color="white", fontsize=10.5, va="center", ha="right", style="italic")
    # components as chips across the top face
    rows = [parts] if len(parts) <= 5 else [parts[:(len(parts) + 1) // 2], parts[(len(parts) + 1) // 2:]]
    depth = [D / 2] if len(rows) == 1 else [D * 0.74, D * 0.26]   # back row first, so the front row draws over it
    per = max(len(r) for r in rows)
    cw = (W - 1.0) / per
    for row, y in zip(rows, depth):
        for i, label in enumerate(row):
            cx, cy = P(0.5 + (i + 0.5) * cw, y, z + T)
            bw, bh = cw - 0.2, 0.74
            ax.add_patch(FancyBboxPatch((cx - bw / 2, cy - bh / 2), bw, bh, boxstyle="round,pad=0.02,rounding_size=0.12",
                                        fc="white", ec=color, lw=1.4))
            ax.text(cx, cy, label, ha="center", va="center", fontsize=9.4, color="#1f1f1d", linespacing=1.12)


def main():
    fig, ax = plt.subplots(figsize=(20, 15), dpi=130)
    ax.set_aspect("equal")
    ax.axis("off")
    for i, layer in enumerate(LAYERS):
        slab(ax, i * GAP, *layer)
    # arrows: each layer feeds the one above (left edge), and results feed back into tuning (right edge)
    for i in range(len(LAYERS) - 1):
        a, b = P(-0.55, 0, i * GAP + T), P(-0.55, 0, (i + 1) * GAP)
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=18, lw=2, color="#52514e"))
    top_z = (len(LAYERS) - 1) * GAP
    fb = FancyArrowPatch(P(W + 0.9, D / 2, top_z + T / 2), P(W + 0.9, D / 2, 3 * GAP + T / 2),
                         connectionstyle="arc3,rad=-0.25", arrowstyle="-|>", mutation_scale=18, lw=1.8, ls="--", color="#898781")
    ax.add_patch(fb)
    ax.text(*P(W + 2.4, D / 2, 4.75 * GAP), "validation\nand stress\nresults guide\nthe next tuning", fontsize=10, color="#52514e",
            ha="left", va="center")
    # title and findings
    x_title, y_title = P(0, 0, top_z + GAP + 0.9)
    ax.text(x_title, y_title + 0.6, "FX Strategy Portfolio: the project at a glance", fontsize=26, fontweight="bold", color="#0b0b0b")
    ax.text(x_title, y_title - 0.25, "Nine pairs, hourly from 2015 · simulated trading with realistic costs · "
            "every model fitted walk-forward", fontsize=13, color="#52514e")
    fx, fy = P(W + 6.2, 0, top_z + T)
    ax.text(fx, fy + 0.2, "Headline findings", fontsize=14, fontweight="bold", color="#0b0b0b")
    for k, line in enumerate(FINDINGS):
        ax.text(fx, fy - 0.8 - k * 1.55, "•  " + textwrap.fill(line, 46, subsequent_indent="    "), fontsize=11.5,
                color="#2c2c2a", va="top", linespacing=1.3)
    ax.set_xlim(-1.6, W + 15.5)
    ax.set_ylim(-0.8, top_z + GAP + 2.4)
    fig.savefig(OUT, bbox_inches="tight", facecolor="white", pad_inches=0.3)
    print(OUT, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
