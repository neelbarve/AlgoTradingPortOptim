"""Colors, number formats and chart styling shared by every page.

The categorical palette is the validated reference order (pairs and currencies keep their slot,
whatever is selected); the check-interval ramp is one blue hue, light to dark.
"""
import plotly.graph_objects as go

INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
SURFACE, GRID, AXIS = "#fcfcfb", "#e1e0d9", "#c3c2b7"
BLUE, ORANGE = "#2a78d6", "#eb6834"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
RAMP = ["#86b6ef", "#6da7ec", "#5598e7", "#3987e5", "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281"]
PAIR_ORDER = ["EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDJPY", "EURJPY"]
CCY_ORDER = ["USD", "EUR", "GBP", "AUD", "CAD", "JPY"]
STRATEGY_COLOR = {"sma": SERIES[0], "macd": SERIES[1], "carry": SERIES[2]}
FONT = '"Segoe UI", system-ui, -apple-system, sans-serif'
GRAPH_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
                "toImageButtonOptions": {"format": "png", "scale": 2}}


def pair_color(p: str) -> str:
    return SERIES[PAIR_ORDER.index(p) % len(SERIES)] if p in PAIR_ORDER else MUTED


def ccy_color(c: str) -> str:
    return SERIES[CCY_ORDER.index(c) % len(SERIES)] if c in CCY_ORDER else MUTED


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


def money(v, dec: int = 0, signed: bool = False) -> str:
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


def style(fig: go.Figure, height: int = 300, yprefix: str = "", ysuffix: str = "", ytitle: str = "",
          xtitle: str = "", legend: bool = True, hover: str = "x unified") -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=12, t=28 if legend else 8, b=8), paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(family=FONT, size=12, color=INK2), hovermode=hover,
        showlegend=legend, legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title=None, font=dict(color=INK2)),
        hoverlabel=dict(font=dict(family=FONT, color=INK), bgcolor=SURFACE, bordercolor=AXIS),
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, tickfont=dict(color=INK2), title=dict(text=xtitle),
                     zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=AXIS, tickfont=dict(color=INK2), tickprefix=yprefix,
                     ticksuffix=ysuffix, separatethousands=True, title=dict(text=ytitle))
    return fig


def lines(x, series, height: int = 300, yprefix: str = "", ysuffix: str = "", dec: int = 0, refs=(),
          legend: bool | None = None) -> go.Figure:
    """series: dicts with name, y, color, and optional width, dash, step, area."""
    fig = go.Figure()
    fmt = f"{yprefix}%{{y:,.{dec}f}}{ysuffix}"
    for s in series:
        fig.add_scatter(
            x=x if s.get("x") is None else s["x"], y=s["y"], name=s["name"], mode="lines",
            line=dict(color=s["color"], width=s.get("width", 2), dash=s.get("dash", "solid"),
                      shape="hv" if s.get("step") else "linear"),
            fill="tozeroy" if s.get("area") else None,
            fillcolor=_rgba(s["color"], 0.16) if s.get("area") else None,
            hovertemplate=fmt + "<extra>" + s["name"] + "</extra>",
        )
    for value, label in refs:
        fig.add_hline(y=value, line=dict(color=MUTED, width=1, dash="dot"),
                      annotation=dict(text=label, font=dict(size=11, color=INK2), xanchor="right", x=1) if label else None)
    return style(fig, height=height, yprefix=yprefix, ysuffix=ysuffix,
                 legend=len(series) >= 2 if legend is None else legend)


def bars(categories, series, height: int = 220, yprefix: str = "", ysuffix: str = "", dec: int = 2,
         highlight: int | None = None) -> go.Figure:
    """Grouped bars; the highlighted category is drawn in orange (the selected setting)."""
    fig = go.Figure()
    for s in series:
        colors = [ORANGE if (highlight is not None and i == highlight) else s["color"] for i in range(len(categories))]
        fig.add_bar(x=list(categories), y=s["y"], name=s["name"], marker=dict(color=colors, line=dict(color=SURFACE, width=2)),
                    hovertemplate=f"{yprefix}%{{y:,.{dec}f}}{ysuffix}<extra>" + s["name"] + "</extra>")
    fig.update_layout(barmode="group", bargap=0.3)
    fig.update_xaxes(type="category")
    return style(fig, height=height, yprefix=yprefix, ysuffix=ysuffix, legend=len(series) >= 2, hover="x unified")


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})"
