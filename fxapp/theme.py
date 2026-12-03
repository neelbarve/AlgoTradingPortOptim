"""Colors, number formats and chart styling shared by every page.

The categorical palette is the validated reference order (pairs and currencies keep their slot,
whatever is selected).

Two themes. Pages build every chart in the light colors below; in the dark theme, recolor() swaps
each one for its dark step (the same hues stepped for the dark surface, validated there, not an
automatic flip). The rest of the page follows the CSS variables in assets/style.css.
"""
import contextvars
import re

import pandas as pd
import plotly.graph_objects as go

INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
SURFACE, GRID, AXIS = "#fcfcfb", "#e1e0d9", "#c3c2b7"
BLUE, ORANGE = "#2a78d6", "#eb6834"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]

# The dark theme, slot for slot: the reference palette's dark column, checked on the dark card surface.
DARK_SERIES = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"]
DARK_INKS = {INK: "#f0efec", INK2: "#c3c2b7", MUTED: "#898781", SURFACE: "#1a1a19", GRID: "#2c2c2a", AXIS: "#383835"}
TO_DARK = {**dict(zip(SERIES, DARK_SERIES)), **DARK_INKS}
TO_LIGHT = {dark: light for light, dark in TO_DARK.items()}
assert len(TO_LIGHT) == len(TO_DARK), "each dark step must come from one light color"
PAGE = {"light": "#f3f3f0", "dark": "#0d0d0d"}  # the page plane, also the window's color while it loads

# Gains and losses as text: the palette's success green and critical red, with their dark steps (text contrast 7.4
# and 4.7 on the light surface, 5.2 and 5.4 on the dark one). The sign stays in the text, so color never carries
# it alone. The same two are --pos and --neg in assets/style.css. In chart text (hover, labels) they sit inside
# the strings, so recolor() steps them there too.
POS, NEG = "#006300", "#d03b3b"
INLINE_DARK = {POS: "#0ca30c", NEG: "#e66767"}
INLINE_LIGHT = {dark: light for light, dark in INLINE_DARK.items()}
# Gains and losses as chart marks (bars, fills, lines): the palette's green and red, so recolor() steps them for dark.
GAIN, LOSS = SERIES[5], SERIES[7]
TEXT_KEYS = ("hovertext", "text", "hovertemplate", "customdata")

# Display order and colours of the pairs we know. Any other pair with a candle file comes after them, in name order,
# and takes one of the colours these leave free (pair_color).
PAIR_ORDER = ["EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY", "USDCHF", "USDHKD", "USDSGD", "EURJPY"]
CCY_ORDER = ["USD", "EUR", "GBP", "AUD", "CAD", "JPY", "CHF", "HKD", "SGD"]
STRATEGY_COLOR = {"sma": SERIES[0], "macd": SERIES[1], "carry": SERIES[2]}
FONT = '"Segoe UI", system-ui, -apple-system, sans-serif'
GRAPH_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
                "toImageButtonOptions": {"format": "png", "scale": 2}}


_MODE = contextvars.ContextVar("fx_theme", default="light")


def use(mode) -> str:
    """Set the theme for the charts the current callback builds."""
    _MODE.set("dark" if mode == "dark" else "light")
    return _MODE.get()


def mode() -> str:
    return _MODE.get()


def pair_color(p: str) -> str:
    if p in PAIR_ORDER:   # the palette has eight colours; the ninth pair takes the secondary ink
        return SERIES[PAIR_ORDER.index(p)] if PAIR_ORDER.index(p) < len(SERIES) else INK2
    free = SERIES[len(PAIR_ORDER):] or SERIES
    return free[sum(map(ord, p)) % len(free)]  # a new pair keeps the same colour from run to run


def pair_sort_key(p: str) -> tuple:
    """Known pairs in PAIR_ORDER, then any others by name."""
    return (PAIR_ORDER.index(p), "") if p in PAIR_ORDER else (len(PAIR_ORDER), p)


def strategy_color(key: str) -> str:
    """SMA, MACD and Carry keep their colours; any other registered strategy takes the next one they leave free."""
    if key in STRATEGY_COLOR:
        return STRATEGY_COLOR[key]
    from fxsim.strategies import STRATEGIES  # here, so the registry is complete when this runs
    others = [k for k in STRATEGIES if k not in STRATEGY_COLOR]
    free = [c for c in SERIES if c not in STRATEGY_COLOR.values()]
    return free[others.index(key) % len(free)] if key in others else MUTED


def ccy_color(c: str) -> str:
    i = CCY_ORDER.index(c) if c in CCY_ORDER else len(SERIES) + 1
    return SERIES[i] if i < len(SERIES) else INK2 if i == len(SERIES) else MUTED


def css_color(color: str) -> str:
    """A series color for HTML (legend swatches): the CSS variable, so it follows the theme switch."""
    return f"var(--series-{SERIES.index(color) + 1})" if color in SERIES else color


def pair_name(p: str) -> str:
    return f"{p[:3]}/{p[3:]}" if len(p) == 6 else p


def asset_name(key: str) -> str:
    """'MACD · EURUSD' -> 'MACD · EUR/USD'."""
    if " · " in key:
        s, p = key.rsplit(" · ", 1)
        return f"{s} · {pair_name(p)}"
    return key


def _sign(v: float, signed: bool) -> str:
    return "−" if v < 0 else ("+" if signed and v > 0 else "")


def money(v, dec: int = 2, signed: bool = False) -> str:
    """Dollars with cents: $50.00."""
    if v is None or v != v:
        return "—"
    return f"{_sign(v, signed)}${abs(v):,.{dec}f}"


def pct(v, dec: int = 2, signed: bool = False) -> str:
    """v is already in percent."""
    if v is None or v != v:
        return "—"
    return f"{_sign(v, signed)}{abs(v):,.{dec}f}%"


def num(v, dec: int = 2, signed: bool = False, suffix: str = "") -> str:
    if v is None or v != v:
        return "—"
    return f"{_sign(v, signed)}{abs(v):,.{dec}f}{suffix}"


def hours(h) -> str:
    return f"{h:g} hour" + ("" if h == 1 else "s")


def sign_class(v) -> str | None:
    """'pos' above zero, 'neg' below, None at zero or for no number (the CSS classes of the gain and loss colors)."""
    try:
        return "pos" if v > 0 else ("neg" if v < 0 else None)
    except TypeError:
        return None


def colored(text: str, v) -> str:
    """Chart text (a hover, a label) in the gain or loss color for v."""
    cls = sign_class(v)
    return text if cls is None else f'<span style="color:{POS if cls == "pos" else NEG}">{text}</span>'


def signed_text(v, yprefix: str = "", ysuffix: str = "", dec: int = 2) -> str:
    """A signed number for a hover, colored: dollars with cents, or the axis's prefix and suffix."""
    if v is None or v != v:
        return "—"
    text = money(v, signed=True) if yprefix == "$" else f"{_sign(v, True)}{yprefix}{abs(v):,.{dec}f}{ysuffix}"
    return colored(text, v)


def style(fig: go.Figure, height: int = 300, yprefix: str = "", ysuffix: str = "", ytitle: str = "",
          xtitle: str = "", legend: bool = True, hover: str = "x unified") -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=12, t=28 if legend else 8, b=8), paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(family=FONT, size=12, color=INK2), hovermode=hover,
        showlegend=legend, legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title=None, font=dict(color=INK2)),
        hoverlabel=dict(font=dict(family=FONT, color=INK), bgcolor=SURFACE, bordercolor=AXIS),
        modebar=dict(bgcolor="rgba(0,0,0,0)", color=MUTED, activecolor=INK2),
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, tickfont=dict(color=INK2), title=dict(text=xtitle),
                     zeroline=False)
    # A "$" axis shows cents, like every dollar figure in the app; d3's "$" puts the minus before the sign (−$5.00).
    money_axis = yprefix == "$"
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=AXIS, tickfont=dict(color=INK2), tickprefix="" if money_axis else yprefix,
                     tickformat="$,.2f" if money_axis else None, ticksuffix=ysuffix, separatethousands=True,
                     title=dict(text=ytitle))
    return fig


def lines(x, series, height: int = 300, yprefix: str = "", ysuffix: str = "", dec: int = 0, refs=(),
          legend: bool | None = None) -> go.Figure:
    """series: dicts with name, y, color, and optional width, dash, step, area, opacity, group (a legend group),
    legend (False keeps the series out of the legend; hover still names it) and signed (a P&L or return: the
    hover shows the sign and the gain or loss color)."""
    fig = go.Figure()
    fmt = _hover_fmt(yprefix, ysuffix, dec)
    for s in series:
        signed = s.get("signed")
        if s.get("area") and signed:  # a signed area: green above zero, red below (the line keeps its color)
            y = pd.Series(s["y"], dtype=float)
            for part, color in ((y.clip(lower=0), GAIN), (y.clip(upper=0), LOSS)):
                fig.add_scatter(x=x if s.get("x") is None else s["x"], y=part.to_numpy(), mode="lines", showlegend=False,
                                hoverinfo="skip", line=dict(width=0, shape="hv" if s.get("step") else "linear"),
                                fill="tozeroy", fillcolor=_rgba(color, 0.22))
        fig.add_scatter(
            x=x if s.get("x") is None else s["x"], y=s["y"], name=s["name"], mode="lines",
            showlegend=s.get("legend", True), legendgroup=s.get("group"), opacity=s.get("opacity", 1.0),
            line=dict(color=s["color"], width=s.get("width", 2), dash=s.get("dash", "solid"),
                      shape="hv" if s.get("step") else "linear"),
            fill="tozeroy" if s.get("area") and not signed else None,
            fillcolor=_rgba(s["color"], 0.16) if s.get("area") and not signed else None,
            customdata=[signed_text(v, yprefix, ysuffix, dec) for v in s["y"]] if signed else None,
            hovertemplate=("%{customdata}" if signed else fmt) + "<extra>" + s["name"] + "</extra>",
        )
    for value, label in refs:
        fig.add_hline(y=value, line=dict(color=MUTED, width=1, dash="dot"),
                      annotation=dict(text=label, font=dict(size=11, color=INK2), xanchor="right", x=1) if label else None)
    return style(fig, height=height, yprefix=yprefix, ysuffix=ysuffix,
                 legend=len(series) >= 2 if legend is None else legend)


def bars(categories, series, height: int = 220, yprefix: str = "", ysuffix: str = "", dec: int = 2,
         highlight: int | None = None) -> go.Figure:
    """Grouped bars; the highlighted category is drawn in orange (the selected setting). Signed bars (a P&L or return)
    are green for a gain and red for a loss; there the highlighted one keeps its color and gets an orange outline."""
    fig = go.Figure()
    for s in series:
        signed = s.get("signed")  # a P&L or return: the hover shows the sign and the gain or loss color
        hi = [highlight is not None and i == highlight for i in range(len(categories))]
        if signed:
            colors = [GAIN if v >= 0 else LOSS for v in s["y"]]
            outline = dict(color=[ORANGE if h else SURFACE for h in hi], width=[3 if h else 2 for h in hi])
        else:
            colors = [ORANGE if h else s["color"] for h in hi]
            outline = dict(color=SURFACE, width=2)
        fig.add_bar(x=list(categories), y=s["y"], name=s["name"], marker=dict(color=colors, line=outline),
                    customdata=[signed_text(v, yprefix, ysuffix, dec) for v in s["y"]] if signed else None,
                    hovertemplate=("%{customdata}" if signed else _hover_fmt(yprefix, ysuffix, dec)) + "<extra>" + s["name"] + "</extra>")
    fig.update_layout(barmode="group", bargap=0.3)
    fig.update_xaxes(type="category")
    return style(fig, height=height, yprefix=yprefix, ysuffix=ysuffix, legend=len(series) >= 2, hover="x unified")


def _hover_fmt(yprefix: str, ysuffix: str, dec: int) -> str:
    """The hover number: dollars always with cents."""
    if yprefix == "$":
        return f"%{{y:$,.2f}}{ysuffix}"
    return f"{yprefix}%{{y:,.{dec}f}}{ysuffix}"


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha:g})"


_RGB = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)")


def _swap(value, table: dict):
    """One color value (or a list of them) through the table; anything else is left alone."""
    if isinstance(value, str):
        v = value.strip().lower()
        if v in table:
            return table[v]
        m = _RGB.fullmatch(v)
        if m:
            base = "#%02x%02x%02x" % tuple(int(x) for x in m.groups()[:3])
            if base in table:
                return _rgba(table[base], float(m.group(4)) if m.group(4) is not None else 1.0)
        return value
    if isinstance(value, (list, tuple)) or hasattr(value, "tolist"):
        return [_swap(v, table) for v in (value.tolist() if hasattr(value, "tolist") else value)]
    return value


def _swap_text(value, table: dict):
    """The gain and loss colors inside chart text (hover, labels), stepped for the theme; numbers are left alone."""
    if isinstance(value, str):
        for old, new in table.items():
            if old in value:
                value = value.replace(old, new)
        return value
    if isinstance(value, (list, tuple)) or getattr(value, "ndim", 0) > 0:
        return [_swap_text(v, table) for v in value]
    return value


def _walk(node, table: dict, inline: dict):
    """Swap every *color attribute in a figure, and the gain and loss colors in its text. Data arrays and Plotly's
    template are skipped."""
    if isinstance(node, dict):
        return {k: v if k == "template" else _swap(v, table) if k.endswith("color") else
                _swap_text(v, inline) if k in TEXT_KEYS else _walk(v, table, inline) for k, v in node.items()}
    if isinstance(node, (list, tuple)) and node and isinstance(node[0], (dict, list, tuple)):
        return [_walk(v, table, inline) for v in node]
    return node


def recolor(fig, mode: str):
    """The figure in a theme's colors. Its layout's meta records the theme it is in, so asking for
    the theme it already has returns it unchanged."""
    target = "dark" if mode == "dark" else "light"
    d = fig if isinstance(fig, dict) else fig.to_plotly_json()
    meta = (d.get("layout") or {}).get("meta")
    meta = meta if isinstance(meta, dict) else {}
    if meta.get("theme", "light") == target:
        return fig
    out = _walk(d, TO_DARK if target == "dark" else TO_LIGHT, INLINE_DARK if target == "dark" else INLINE_LIGHT)
    out.setdefault("layout", {})["meta"] = {**meta, "theme": target}
    return out


BUTTONS = dict(bgcolor=SURFACE, bordercolor=AXIS, font=dict(color=INK2, size=12))


def anim_controls(fig, steps, prefix, duration=500, smooth=True):
    """A play / pause button and a slider over the figure's frames. smooth=False jumps between frames: a line whose
    number of points changes from frame to frame would otherwise be drawn half-way."""
    duration = max(700, duration * 2)   # every animation at half its old speed, none faster than 0.7 s a frame
    tween = duration // 2 if smooth else 0
    crowded = len(steps) > 40   # too many step labels to read: hide them and show only the current one
    fig.update_layout(
        updatemenus=[dict(type="buttons", direction="left", x=0, y=-0.2, xanchor="left", yanchor="top", showactive=False,
                          pad=dict(r=8, t=0), **BUTTONS, buttons=[
                              dict(label="▶ Play", method="animate",
                                   args=[None, dict(frame=dict(duration=duration, redraw=True), fromcurrent=True,
                                                    transition=dict(duration=tween))]),
                              dict(label="❚❚ Pause", method="animate",
                                   args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])])],
        sliders=[dict(active=0, x=0.2, len=0.76, y=-0.2, yanchor="top", pad=dict(t=0),
                      currentvalue=dict(prefix=prefix, xanchor="right", font=dict(color=INK2)),
                      font=dict(color="rgba(0,0,0,0)" if crowded else INK2), ticklen=2 if crowded else 7,
                      bgcolor=GRID, bordercolor=AXIS, activebgcolor=BLUE, tickcolor=AXIS,
                      steps=[dict(label=s, method="animate", args=[[s], dict(mode="immediate", frame=dict(duration=0,
                                  redraw=True), transition=dict(duration=0))]) for s in steps])])
    fig.update_layout(margin=dict(b=130))   # room under the x-axis title for the controls
    return fig
