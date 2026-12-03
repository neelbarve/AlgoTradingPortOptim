"""Building blocks every page uses: the header, page frame, tiles, cards and tables."""
import hashlib
import itertools
import time

from dash import dash_table, dcc, get_asset_url, html
from dash.dash_table import FormatTemplate

from . import formulas as F
from . import theme as T
from .theme import FONT, GRAPH_CONFIG

_formula_ids = itertools.count()


def formula_content(key: str, ctx: dict) -> list:
    """The inside of a formula overlay: the metric's name, then its formula and terms. The key changes with the
    text, so when a callback swaps the formula React mounts a fresh Markdown for MathJax to draw; reusing the
    old one mixes MathJax's rewritten markup with the new text."""
    title, body = F.render(key, ctx)
    tag = hashlib.sha1(body.encode()).hexdigest()[:10]
    shown = body.count("$$") // 2  # display equations; each inline piece is a pair of single $
    pieces = shown + (body.replace(r"\$", "").count("$") - 4 * shown) // 2  # an escaped \$ is money, not math
    return html.Div([html.Div(title, className="formula-title"), dcc.Markdown(body, mathjax=True, className="formula-body")],
                    key=f"formula-{tag}", **{"data-math": str(pieces)})  # how many pieces MathJax should draw (for checks)


def formula(key: str, ctx: dict, popover_id: str | None = None, label: str | None = None) -> html.Span:
    """A ƒx button that opens a small overlay with the formula behind a metric (fxapp/formulas.py).
    assets/formula.js opens, places and closes it; the math is drawn by MathJax. popover_id names the
    overlay's inside, for a callback that redraws it (Settings' objectives); label then names the button."""
    label = label or F.render(key, ctx)[0]
    pid = f"formula-{next(_formula_ids)}"
    return html.Span(className="formula", children=[
        html.Button("ƒx", className="formula-button", type="button", title=f"Formula: {label}",
                    **{"aria-label": f"Formula: {label}", "aria-expanded": "false", "aria-controls": pid,
                       "aria-haspopup": "dialog"}),
        html.Div(id=pid, className="formula-pop", role="dialog", **{"aria-label": f"Formula: {label}"},
                 children=html.Div(formula_content(key, ctx), **({"id": popover_id} if popover_id else {}))),
    ])


def metric(label, key: str, ctx: dict) -> html.Span:
    """A metric's name followed by its ƒx button."""
    return html.Span([html.Span(label), formula(key, ctx)], className="metric-name")


def signed(text, v):
    """A P&L or return, in the gain or loss color for v (green above zero, red below); the text keeps its sign."""
    cls = T.sign_class(v)
    return html.Span(text, className=cls) if cls else text


def pnl(v, dec: int = 2):
    """Dollars with their sign, colored as a gain or a loss."""
    return signed(T.money(v, dec, signed=True), v)


def ret(v_pct, dec: int = 2):
    """A return already in percent, with its sign, colored as a gain or a loss."""
    return signed(T.pct(v_pct, dec, signed=True), v_pct)

# The steps in the order a run is built: the data, each strategy on its own, then the portfolio that combines them.
# (path, tab label, what the step shows)
FLOW = [
    ("/", "Overview", "the result at a glance"),
    ("/data", "Data", "the hourly candles, interest rates and costs everything runs on"),
    ("/tuning", "Tuning", "each strategy's parameters, searched over the tuning period and frozen"),
    ("/strategy-trades", "Strategy trades", "each tuned strategy traded on its own, outside the portfolio"),
    ("/estimation", "Estimation", "each strategy–pair's expected return and risk: what the optimizer works from"),
    ("/optimizer", "Optimizer", "how the optimizer sized the signals, against following them blindly"),
    ("/portfolio", "Portfolio", "the combined account: returns, P&L by month and pair, where the equity sits"),
    ("/rebalancing", "Rebalancing", "the same portfolio checked at other intervals, and replayed over time"),
    ("/garch", "GARCH book", "a second book from time-series models: GARCH forecasts, mean-variance weights, daily checks"),
    ("/stress", "Stress test", "the portfolio through jumps, crashes, wild markets and past crises, set by you"),
    ("/trades", "Trades", "every trade, and every order sent to market"),
]
# Beside the flow: the feature store and model, pairs trading, the news engine, the one-picture overview.
ASIDE = [("/signals", "Signals"), ("/pairs", "Pairs"), ("/news", "News"), ("/architecture", "Architecture"), ("/studies", "Studies")]
PAGES = [(href, label) for href, label, _ in FLOW] + ASIDE
MENUS = [("/settings", "Settings"), ("/strategies", "Strategies"), ("/about", "About")]


def flow_nav(path: str):
    """The previous and next step under a page, so the pages lead one to the next. None off the flow."""
    i = next((i for i, step in enumerate(FLOW) if step[0] == path), None)
    if i is None:
        return None

    def link(j, word, cls):
        href, label, what = FLOW[j]
        return dcc.Link([html.Span(f"{word}: " + (f"step {j} · " if j else "") + label, className="flow-label"),
                         html.Span(what[0].upper() + what[1:], className="flow-what")], href=href, className=f"flow-link {cls}")
    return html.Nav([link(i - 1, "← Back", "prev") if i else html.Span(),
                     link(i + 1, "Next", "next") if i + 1 < len(FLOW) else html.Span()],
                    className="flow-nav", **{"aria-label": "Steps"})


def header(path: str, mode: str = "light") -> html.Header:
    # "nav-tab", not "tab": Dash's own Tabs stylesheet styles every .tab.
    def tab(href, label, i=0):
        return dcc.Link([html.Span(str(i), className="nav-step"), label] if i else label, href=href,
                        className="nav-tab active" if href == path else "nav-tab")
    steps = [tab(href, label, i) for i, (href, label, _) in enumerate(FLOW)]   # the numbered steps, one line
    aside = [tab(href, label) for href, label in ASIDE]
    menus = [dcc.Link(label, href=href, className="menu active" if href == path else "menu") for href, label in MENUS]
    return html.Header(className="header", children=html.Div(className="header-inner", children=[
        html.Div(className="brand-row", children=[
            dcc.Link(href="/", className="brand", children=[
                html.Img(src=get_asset_url("logo.svg"), className="brand-logo", alt=""),  # tools/make_logo.py draws it
                html.Span([
                    html.Span("FX Strategy Portfolio", className="brand-name"),
                    html.Span("Simulated trading on hourly currency data · times in UTC · results in USD", className="brand-sub"),
                ], className="brand-text"),
            ]),
            html.Div([theme_switch(mode), html.Nav(menus, className="menus", **{"aria-label": "Menus"})], className="header-tools"),
        ]),
        html.Nav(steps, className="nav-tabs nav-flow", **{"aria-label": "Steps of a run"}),
        html.Nav(aside, className="nav-tabs nav-side", **{"aria-label": "More pages"}),
    ]))


def theme_switch(mode: str) -> html.Div:
    """Light and dark. The highlighted half follows the page's data-theme, so it is right the moment it changes."""
    return html.Div(className="theme-switch", role="group", **{"aria-label": "Color theme"}, children=[
        html.Button(label, id=f"theme-{key}", className="theme-option", type="button",
                    **{"data-theme-choice": key, "aria-pressed": "true" if key == mode else "false"})
        for key, label in (("light", "Light"), ("dark", "Dark"))
    ])


def page(title: str, intro=None, *children) -> html.Div:
    head = [html.H1(title)]
    if intro:
        head.append(html.P(intro, className="intro"))
    return html.Div(className="page", children=[html.Div(head, className="page-head"), *children])


def tiles(items, min_width: int = 170, columns: int | None = None) -> html.Div:
    """items: (label, value) or (label, value, note). columns=4 fixes four per row (two on a narrow window)."""
    out = []
    for it in items:
        body = [html.Span(it[0], className="tile-label"), html.Span(it[1], className="tile-value")]
        if len(it) > 2 and it[2]:
            body.append(html.Span(it[2], className="tile-note"))
        out.append(html.Div(body, className="tile"))
    if columns:
        return html.Div(out, className=f"tiles tiles-{columns}")
    return html.Div(out, className="tiles", style={"gridTemplateColumns": f"repeat(auto-fit, minmax({min_width}px, 1fr))"})


def card(title=None, *children, note=None, extra=None, id=None) -> html.Section:
    head = []
    if title or extra:
        head = [html.Div([html.H2(title) if title else None, html.Span(extra, className="card-extra") if extra else None],
                         className="card-head")]
    body = [*head, *children]
    if note:
        body.append(html.P(note, className="note"))
    return html.Section(body, className="card", **({"id": id} if id else {}))


def section_nav(links) -> html.Nav:
    """A row of links to a long page's sections: (element id, label)."""
    return html.Nav([html.Span("On this page", className="section-nav-head")]
                    + [html.A(label, href=f"#{target}", className="section-link") for target, label in links],
                    className="section-nav", **{"aria-label": "Sections on this page"})


def grid(*children, min_width: int = 480) -> html.Div:
    return html.Div(children, className="grid", style={"gridTemplateColumns": f"repeat(auto-fit, minmax(min({min_width}px, 100%), 1fr))"})


_graph_ids = itertools.count()


def graph(fig) -> dcc.Graph:
    """A chart in the current theme. The pattern id lets a theme switch recolor it in place, and the
    fixed uirevision keeps the reader's zoom and hidden series through that recolor."""
    n = next(_graph_ids)
    fig.update_layout(uirevision=n)
    return dcc.Graph(id={"type": "fx-graph", "index": n}, figure=T.recolor(fig, T.mode()), config=GRAPH_CONFIG,
                     className="graph")


def simple_table(columns, rows, right=None, total=None) -> html.Div:
    """A small static table. right: indexes of right-aligned (numeric) columns."""
    right = set(range(1, len(columns))) if right is None else set(right)
    th = [html.Th(c, className="num" if i in right else None, scope="col") for i, c in enumerate(columns)]
    body = []
    for r in rows:
        body.append(html.Tr([html.Td(v, className="num" if i in right else None) for i, v in enumerate(r)]))
    if total:
        body.append(html.Tr([html.Td(v, className="num" if i in right else None) for i, v in enumerate(total)],
                            className="total"))
    return html.Div(html.Table([html.Thead(html.Tr(th)), html.Tbody(body)], className="table"), className="table-box")


def data_table(df, columns, page_size: int = 15, id: str | None = None) -> html.Div:
    """A sortable, filterable, paged table. columns: (field, header, kind) with kind text|num|money (dollars with
    cents, still a number for sorting and filtering), pnl (money that is a gain or a loss: green above zero, red
    below), signed (a number that is a gain or a loss, such as a return, colored the same way) or side (buy/long
    in blue, sell/short in amber)."""
    kw = {"id": id} if id else {}
    money = FormatTemplate.money(2)
    colored = [f for f, _, k in columns if k in ("pnl", "signed")]
    sides = [f for f, _, k in columns if k == "side"]
    text = ("text", "side")
    return html.Div(dash_table.DataTable(
        data=df.to_dict("records"),
        columns=[{"id": f, "name": h, "type": "text"} if k in text else
                 {"id": f, "name": h, "type": "numeric", **({"format": money} if k in ("money", "pnl") else {})}
                 for f, h, k in columns],
        style_data_conditional=[rule for f in colored for rule in (
            {"if": {"filter_query": f"{{{f}}} > 0", "column_id": f}, "color": "var(--pos)"},
            {"if": {"filter_query": f"{{{f}}} < 0", "column_id": f}, "color": "var(--neg)"})]
        + [{"if": {"filter_query": f'{{{f}}} = "{v}"', "column_id": f}, "color": f"var(--{'buy' if v in ('buy', 'long') else 'sell'})"}
           for f in sides for v in ("buy", "long", "sell", "short")],
        page_size=page_size, sort_action="native", filter_action="native", page_action="native",
        style_as_list_view=True,
        style_table={"overflowX": "auto"},
        # CSS variables, so the table follows the theme switch without being redrawn.
        style_header={"backgroundColor": "var(--th)", "color": "var(--ink-2)", "fontWeight": 600, "fontSize": 12,
                      "border": "none", "fontFamily": FONT},
        style_filter={"backgroundColor": "var(--surface)", "color": "var(--ink)", "fontFamily": FONT},
        style_cell={"backgroundColor": "var(--surface)", "color": "var(--ink)", "fontFamily": FONT, "fontSize": 13,
                    "padding": "8px 12px", "border": "none", "borderTop": "1px solid var(--line-soft)",
                    "textAlign": "left", "whiteSpace": "nowrap"},
        style_cell_conditional=[{"if": {"column_id": f}, "textAlign": "right"} for f, _, k in columns if k not in text],
        **kw,
    ), className="table-box datatable")


def note(text, kind: str = "info") -> html.Div:
    return html.Div(text, className=f"callout {kind}", role="note")


def period_warning(problems: list[str], on_results: bool) -> html.Div | None:
    """The warning for periods that aren't out of sample (settings.period_problems): on the results pages, about the
    run on screen; in Settings, about the dates being edited."""
    if not problems:
        return None
    if on_results:
        tail = [" These results use the same or later data, so they look better than the strategies would do. ",
                dcc.Link("Change the dates in Settings", href="/settings"), "."]
        lead = "This run is not out of sample. "
    else:
        tail = [" A run with these dates works, but its results won't be out of sample."]
        lead = "Not out of sample. "
    return html.Div(html.P([html.Strong(lead), " ".join(problems), *tail]), className="callout warn", role="note",
                    **({"id": "period-warning"} if on_results else {}))


def progress(run) -> html.Div:
    elapsed = int(time.time() - run.started)
    return html.Div(className="page", children=[html.Section(className="card progress", children=[
        html.H2("Running the simulation"),
        html.P(f"{run.message} · {elapsed} s so far. A run takes a few minutes the first time each day (the long history and the feature store load), then about a minute."),
        html.Div(html.Div(className="bar-fill"), className="bar"),
    ])])


def error(run) -> html.Div:
    return html.Div(className="page", children=[html.Section(className="card", children=[
        html.H2("The run failed"), html.P(run.error or "Something went wrong."),
        html.P(["Change the settings and run again: ", dcc.Link("Settings", href="/settings")]),
    ])])
