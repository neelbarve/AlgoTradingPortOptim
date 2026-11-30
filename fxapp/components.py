"""Building blocks every page uses: the header, page frame, tiles, cards and tables."""
import time

from dash import dash_table, dcc, html

from .theme import FONT, GRAPH_CONFIG, INK, INK2, SURFACE

PAGES = [
    ("/", "Home"), ("/portfolio", "Portfolio"), ("/trades", "Trades"), ("/optimizer", "Optimizer"),
    ("/rebalancing", "Rebalancing"), ("/strategy-trades", "Strategy trades"), ("/tuning", "Tuning"),
    ("/estimation", "Estimation"), ("/data", "Data"), ("/studies", "Studies"),
]
MENUS = [("/settings", "Settings"), ("/about", "About")]


def header(path: str) -> html.Header:
    nav = [dcc.Link(label, href=href, className="tab active" if href == path else "tab") for href, label in PAGES]
    menus = [dcc.Link(label, href=href, className="menu active" if href == path else "menu") for href, label in MENUS]
    return html.Header(className="header", children=html.Div(className="header-inner", children=[
        html.Div(className="brand-row", children=[
            dcc.Link(href="/", className="brand", children=[
                html.Span("FX Strategy Portfolio", className="brand-name"),
                html.Span("Simulated trading on hourly currency data · times in UTC · results in USD", className="brand-sub"),
            ]),
            html.Nav(menus, className="menus", **{"aria-label": "Menus"}),
        ]),
        html.Nav(nav, className="tabs", **{"aria-label": "Pages"}),
    ]))


def page(title: str, intro=None, *children) -> html.Div:
    head = [html.H1(title)]
    if intro:
        head.append(html.P(intro, className="intro"))
    return html.Div(className="page", children=[html.Div(head, className="page-head"), *children])


def tiles(items, min_width: int = 170) -> html.Div:
    """items: (label, value) or (label, value, note)."""
    out = []
    for it in items:
        body = [html.Span(it[0], className="tile-label"), html.Span(it[1], className="tile-value")]
        if len(it) > 2 and it[2]:
            body.append(html.Span(it[2], className="tile-note"))
        out.append(html.Div(body, className="tile"))
    return html.Div(out, className="tiles", style={"gridTemplateColumns": f"repeat(auto-fit, minmax({min_width}px, 1fr))"})


def card(title=None, *children, note=None, extra=None) -> html.Section:
    head = []
    if title or extra:
        head = [html.Div([html.H2(title) if title else None, html.Span(extra, className="card-extra") if extra else None],
                         className="card-head")]
    body = [*head, *children]
    if note:
        body.append(html.P(note, className="note"))
    return html.Section(body, className="card")


def grid(*children, min_width: int = 480) -> html.Div:
    return html.Div(children, className="grid", style={"gridTemplateColumns": f"repeat(auto-fit, minmax(min({min_width}px, 100%), 1fr))"})


def graph(fig) -> dcc.Graph:
    return dcc.Graph(figure=fig, config=GRAPH_CONFIG, className="graph")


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
    """A sortable, filterable, paged table. columns: (field, header, kind) with kind text|num."""
    kw = {"id": id} if id else {}
    return html.Div(dash_table.DataTable(
        data=df.to_dict("records"),
        columns=[{"id": f, "name": h, "type": "numeric" if k == "num" else "text"} for f, h, k in columns],
        page_size=page_size, sort_action="native", filter_action="native", page_action="native",
        style_as_list_view=True,
        style_table={"overflowX": "auto"},
        style_header={"backgroundColor": "#f3f3f0", "color": INK2, "fontWeight": 600, "fontSize": 12,
                      "border": "none", "fontFamily": FONT},
        style_filter={"backgroundColor": SURFACE, "fontFamily": FONT},
        style_cell={"backgroundColor": SURFACE, "color": INK, "fontFamily": FONT, "fontSize": 13,
                    "padding": "8px 12px", "border": "none", "borderTop": "1px solid rgba(11,11,11,0.08)",
                    "textAlign": "left", "whiteSpace": "nowrap"},
        style_cell_conditional=[{"if": {"column_id": f}, "textAlign": "right"} for f, _, k in columns if k == "num"],
        **kw,
    ), className="table-box datatable")


def note(text, kind: str = "info") -> html.Div:
    return html.Div(text, className=f"callout {kind}", role="note")


def progress(run) -> html.Div:
    elapsed = int(time.time() - run.started)
    return html.Div(className="page", children=[html.Section(className="card progress", children=[
        html.H2("Running the simulation"),
        html.P(f"{run.message} · {elapsed} s so far. A full run takes about half a minute."),
        html.Div(html.Div(className="bar-fill"), className="bar"),
    ])])


def error(run) -> html.Div:
    first = (run.error or "").split("\n\n")[0]
    return html.Div(className="page", children=[html.Section(className="card", children=[
        html.H2("The run failed"), html.P(first),
        html.Details([html.Summary("Details"), html.Pre(run.error, className="trace")]),
        html.P(["Change the settings and run again: ", dcc.Link("Settings", href="/settings")]),
    ])])
