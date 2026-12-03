"""News: the news engine's live log (fxnews), redrawn every minute: the top 10 words, how they spread across the
sites, which currencies are in the news, and the latest headlines."""
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html

from fxnews import engine as news

from .. import theme as T
from ..components import card, graph, grid, page, simple_table, tiles

WINDOWS = [(1, "Last hour"), (6, "Last 6 hours"), (24, "Last day"), (168, "Last week")]


def view(hours: float):
    eng = news.engine()
    con = eng.con
    rows = news.items(con, hours)
    top = news.top_keywords(con, hours, 10)
    if not rows:
        return html.P("Nothing collected in this window yet. The engine reads the feeds every 5 minutes.", className="note")
    words = [w for w, _ in top]
    kfig = go.Figure(go.Bar(x=[c for _, c in top][::-1], y=words[::-1], orientation="h", marker=dict(color=T.BLUE),
                            hovertemplate="%{y}: in %{x} articles<extra></extra>"))
    T.style(kfig, height=360, legend=False, hover="closest")

    by = news.keywords_by_source(con, words, hours)
    sources = sorted(by, key=lambda s: -sum(by[s].values()))
    counts = {s: sum(1 for r in rows if (r[0] if not r[0].startswith("GDELT") else "GDELT (worldwide)") == s) for s in sources}
    z = [[100 * by[s][w] / counts[s] if counts[s] else 0 for w in words] for s in sources]
    hfig = go.Figure(go.Heatmap(z=z, x=words, y=[f"{s} ({counts[s]})" for s in sources], colorscale="Blues",
                                hovertemplate="%{y}: '%{x}' in %{z:.0f}% of its articles<extra></extra>",
                                colorbar=dict(ticksuffix="%")))
    T.style(hfig, height=60 + 34 * len(sources), legend=False, hover="closest")
    hfig.update_yaxes(autorange="reversed")

    m = news.mentions(con, hours)
    order = [c for c in ("USD", "EUR", "JPY", "GBP", "CNY", "CHF", "AUD", "CAD", "HKD", "SGD")]
    mfig = go.Figure(go.Bar(x=order, y=[m.get(c, 0) for c in order],
                            marker=dict(color=[T.ccy_color(c) if c in T.CCY_ORDER else T.MUTED for c in order]),
                            hovertemplate="%{x}: %{y} articles<extra></extra>"))
    T.style(mfig, height=280, legend=False, hover="closest")

    latest = simple_table(["Published (UTC)", "Site", "Headline"],
                          [[p[:16], s, html.A(t, href=link, target="_blank", rel="noopener") if link else t]
                           for s, t, _, p, link in rows[:15]], right=[])
    last = {k: f"{v[0]:%H:%M} UTC" for k, v in eng.last.items()}
    return html.Div([
        tiles([("Articles", f"{len(rows):,}", f"from {len(sources)} sites"),
               ("Top word", words[0] if words else "–", f"in {top[0][1]} articles" if top else ""),
               ("Most mentioned currency", m.most_common(1)[0][0] if m else "–", f"{m.most_common(1)[0][1]} articles" if m else ""),
               ("Last read", last.get("rss", "starting"), f"GDELT {last.get('gdelt', 'starting')}")], min_width=180),
        grid(card("Top 10 words", graph(kfig), note="Each word counted once per article; common words left out."),
             card("Currencies in the news", graph(mfig), note="Articles naming each currency or its central bank."),
             min_width=420),
        card("Where the top words are used", graph(hfig),
             note="The share of each site's articles that use each word (its article count in brackets)."),
        card("Latest headlines", latest),
    ])


def layout(run):
    return page(
        "News",
        "A separate engine reads eight news feeds (FXStreet, Investing.com, MarketWatch, Google News, BBC, the Fed, the "
        "ECB and the Bank of England) every 5 minutes and GDELT's worldwide index every 15, and keeps every article. "
        "This page redraws each minute. Daily currency mentions and GDELT's tone feed the signal model once enough "
        "days have been logged.",
        html.Div(className="controls", children=[
            html.Label(["Window", dcc.Dropdown(id="news-hours", clearable=False, value=24,
                                               options=[{"label": l, "value": v} for v, l in WINDOWS])], className="control")]),
        dcc.Interval(id="news-poll", interval=60_000),
        html.Div(id="news-out"),
    )


def register(app):
    @app.callback(Output("news-out", "children"), Input("news-poll", "n_intervals"), Input("news-hours", "value"),
                  State("theme", "data"))
    def show(_, hours, mode):
        T.use(mode)
        return view(float(hours))
