"""The About page's two diagrams, drawn as SVG from the current settings.

The SVG goes into the page inline, through dcc.Markdown(dangerously_allow_html=True), so its colours come from
the page's CSS variables (the .dg-* rules in assets/style.css) and follow the Light | Dark switch. Arrowheads are
plain triangles, not SVG markers, so nothing depends on element ids.
"""
import math
from html import escape

import pandas as pd


def _hours(h) -> str:
    return f"{h:g} hour" + ("" if h == 1 else "s")

FULL = 920      # viewBox width of both diagrams
ARROW = 7       # arrowhead length


def _lines(cx, cy, lines, gap=16.5):
    """Text lines centred on (cx, cy). Each line is (text, css class)."""
    top = cy - (len(lines) - 1) * gap / 2 + 4.5
    return "".join(f'<text class="dg-c {cls}" x="{cx:g}" y="{top + i * gap:g}">{escape(text)}</text>'
                   for i, (text, cls) in enumerate(lines))


def _box(x, y, w, h, lines, kind="dg-box"):
    return f'<rect class="{kind}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="10"/>' + _lines(x + w / 2, y + h / 2, lines)


def _diamond(cx, cy, hw, hh, lines):
    pts = f"{cx:g},{cy - hh:g} {cx + hw:g},{cy:g} {cx:g},{cy + hh:g} {cx - hw:g},{cy:g}"
    return f'<polygon class="dg-decision" points="{pts}"/>' + _lines(cx, cy, lines, gap=16)


def _edge(points, label=None, at=None, anchor="dg-s", dashed=False):
    """A line through the points with an arrowhead at the end, and an optional label at `at`."""
    d = "M" + " L".join(f"{x:g} {y:g}" for x, y in points)
    (x0, y0), (x1, y1) = points[-2], points[-1]
    a = math.atan2(y1 - y0, x1 - x0)
    left = (x1 - ARROW * math.cos(a) + ARROW / 2 * math.sin(a), y1 - ARROW * math.sin(a) - ARROW / 2 * math.cos(a))
    right = (x1 - ARROW * math.cos(a) - ARROW / 2 * math.sin(a), y1 - ARROW * math.sin(a) + ARROW / 2 * math.cos(a))
    out = (f'<path class="dg-edge{" dg-dash" if dashed else ""}" d="{d}"/>'
           f'<polygon class="dg-head" points="{x1:g},{y1:g} {left[0]:.1f},{left[1]:.1f} {right[0]:.1f},{right[1]:.1f}"/>')
    if label:
        out += f'<text class="dg-label {anchor}" x="{at[0]:g}" y="{at[1]:g}">{escape(label)}</text>'
    return out


def _svg(height, title, body):
    # The opening tag sits on a line of its own so Markdown passes the whole block through as HTML.
    return (f'<svg class="dg" viewBox="0 0 {FULL} {height}" role="img" aria-label="{escape(title)}">\n'
            f"<title>{escape(title)}</title>{body}\n</svg>")


def _months(a, b) -> str:
    return f"{pd.Timestamp(a):%b %Y} – {pd.Timestamp(b):%b %Y}"


def setup(s: dict, short_names: list[str]) -> str:
    """Before trading, done once: candles -> strategies -> tune -> estimate -> trade."""
    names = ", ".join(short_names)
    if len(names) > 24:
        names = f"{len(short_names)} strategies"
    steps = [
        ("Hourly candles", f"{len(s['pairs'])} pairs on one clock", "missing hours drawn in"),
        ("Strategies", names or "none selected", "long, short or flat"),
        ("Tune", "walk-forward's pick", _months(s["tune_from"], s["tune_to"])),
        ("Estimate", "only return > 0 trades", _months(s["est_from"], s["est_to"])),
        ("Trade", "the hourly loop below", _months(s["sim_from"], s["sim_to"])),
    ]
    gap, y, h = 32, 6, 84
    w = (FULL - 4 - gap * (len(steps) - 1)) / len(steps)
    body = ""
    for i, (title, a, b) in enumerate(steps):
        x = 2 + i * (w + gap)
        body += _box(x, y, w, h, [(title, "dg-title"), (a, "dg-sub"), (b, "dg-sub")],
                     "dg-box dg-start" if i == len(steps) - 1 else "dg-box")
        if i:
            body += _edge([(x - gap + 5, y + h / 2), (x - 4, y + h / 2)])
    return _svg(y + h + 6, "Before trading, done once: hourly candles, then strategies, then tuning (walk-forward's pick), "
                "then estimation (return after costs and cash, and risk; only strategy–pairs whose return is above zero "
                "send signals), then trading in the hourly loop.", body)


def loop(s: dict) -> str:
    """While trading, on every hourly bar: exits first, then the rebalance check, then the order, hold and record."""
    mx, mw = 330, 380          # main column: centre and box width
    rx, rw = 740, 300          # right column
    left, right = mx - mw / 2, mx + mw / 2
    stop = "the stop trails" if s["trail_pct"] > 0 else "no trailing stop"
    b = ""
    b += _box(left, 10, mw, 50, [("The bar closes", "dg-title"), ("strategies that qualify update their signals", "dg-sub")], "dg-box dg-start")
    b += _edge([(mx, 60), (mx, 87)])
    # Exits never wait for a check.
    b += _diamond(mx, 128, 180, 40, [("Exit signal or", "dg-q"), ("stop hit?", "dg-q")])
    b += _edge([(mx + 180, 128), (rx - rw / 2 - 1, 128)], "yes", (mx + 192, 120))
    b += _box(rx - rw / 2, 103, rw, 50, [("Close it now", "dg-title"), ("exit: next open · stop: inside the bar", "dg-sub")])
    b += _edge([(rx, 153), (rx, 184), (mx + 8, 184)])
    b += _edge([(mx, 168), (mx, 209)], "no", (mx - 10, 200), "dg-e")
    # The rebalance check.
    b += _diamond(mx, 250, 180, 40, [("Rebalance check due?", "dg-q"), (f"every {_hours(s['rebalance_hours'])}", "dg-sub")])
    b += _edge([(mx, 290), (mx, 321)], "yes", (mx + 10, 311))
    if s["enter_between"]:
        b += _edge([(mx + 180, 250), (rx - 141, 250)], "no", (mx + 194, 242))
        b += _diamond(rx, 250, 140, 42, [("New signal waiting, and", "dg-q"), ("an exit freed capital?", "dg-q")])
        b += _edge([(rx, 292), (rx, 321)], "yes", (rx + 10, 311))
        b += _box(rx - rw / 2, 322, rw, 50, [("It takes the freed capital", "dg-title"), ("shared by return ÷ variance", "dg-sub")])
        b += _edge([(rx, 372), (rx, 538), (right + 2, 538)])
        b += _edge([(rx + 140, 250), (906, 250), (906, 624), (right + 2, 624)], "no", (rx + 148, 242))
    else:
        b += _edge([(mx + 180, 250), (560, 250), (560, 624), (right + 2, 624)], "no", (mx + 194, 242))
    b += _diamond(mx, 362, 180, 40, [("A signal opened or closed,", "dg-q"), ("or leverage above the cap?", "dg-q")])
    b += _edge([(mx, 402), (mx, 429)], "yes", (mx + 10, 420))
    b += _edge([(mx - 180, 362), (100, 362), (100, 624), (left - 2, 624)], "no", (mx - 190, 354), "dg-e")
    b += _box(left, 430, mw, 56, [("The optimizer sets each open signal's weight", "dg-title"),
                                  (f"leverage ≤ {s['leverage_cap']:g}× equity · each currency ≤ {s['expo_cap']:g}×", "dg-sub")])
    b += _edge([(mx, 486), (mx, 511)])
    b += _box(left, 512, mw, 52, [("One net order per pair", "dg-title"),
                                  (f"fills at the bar's open: {s['commission_pct']:g}% + that hour's slippage", "dg-sub")])
    b += _edge([(mx, 564), (mx, 597)])
    b += _box(left, 598, mw, 52, [("Hold to the next bar", "dg-title"),
                                  (f"carry accrues · {stop} · idle cash earns the USD rate", "dg-sub")])
    b += _edge([(mx, 650), (mx, 675)])
    b += _box(left, 676, mw, 44, [("Record equity, drawdown, trades and fills", "dg-title")])
    b += _edge([(left, 698), (40, 698), (40, 35), (left - 2, 35)], dashed=True)
    b += f'<text class="dg-label dg-c" transform="translate(30 366) rotate(-90)">next bar</text>'
    between = (" If no check is due, a new signal can still take capital an exit freed." if s["enter_between"] else "")
    return _svg(728, "While trading, on every hourly bar: the bar closes and the strategy–pairs that qualify update their "
                "signals; an exit signal or stop closes its position at once; "
                f"every {_hours(s['rebalance_hours'])} a rebalance check re-optimizes when a signal opened or closed or leverage "
                f"is above the cap; one net order per pair fills at the open; positions are held and the results recorded."
                + between, b)
