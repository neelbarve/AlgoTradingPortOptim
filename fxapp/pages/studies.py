"""Studies: the markdown write-ups in the app's studies folder (with charts where a study marks them: study_charts)."""
from dash import ALL, Input, Output, State, ctx, dcc, html, no_update

from .. import study_charts
from .. import theme as T
from ..components import page
from ..paths import studies_dir
from . import news

# The order of the list; a study not named here comes after these, by file name.
ORDER = ("sharp-moves", "seasonality", "strategy-pair-rankings", "what-moves-fx", "news")


def studies() -> list[dict]:
    """Every studies/*.md file: its title (first heading), a one-line summary (first paragraph) and its text."""
    out = []
    files = sorted(studies_dir().glob("*.md"), key=lambda f: (ORDER.index(f.stem) if f.stem in ORDER else len(ORDER), f.stem))
    for f in files:
        text = f.read_text(encoding="utf-8")
        lines = [ln.strip() for ln in text.splitlines()]
        title = next((ln.lstrip("# ") for ln in lines if ln.startswith("# ")), f.stem)
        blurb = next((ln for ln in lines if ln and not ln.startswith(("#", "|", "-", ">", "!"))), "")
        out.append({"name": f.stem, "title": title, "blurb": blurb[:160] + ("…" if len(blurb) > 160 else ""), "text": text})
    return out


def content(name: str, text: str):
    """A study's body: its markdown, with charts when it marks any, or with the live news view for the News study."""
    if name == "news":
        return [dcc.Markdown(text, className="markdown", link_target="_blank"), news.body()]
    if study_charts.has_charts(text):
        return study_charts.body(name, text)
    return dcc.Markdown(text, className="markdown", link_target="_blank")


def layout(_run=None):
    study_charts.warm()  # build the charts in the background while the reader is on the first study
    items = studies()
    if not items:
        return page("Studies", "No studies yet.")
    cards = [html.Button([html.Span(x["title"], className="study-title"), html.Span(x["blurb"], className="study-blurb")],
                         id={"type": "study", "name": x["name"]}, n_clicks=0, className="study-card" + (" active" if i == 0 else ""))
             for i, x in enumerate(items)]
    return page(
        "Studies",
        "Write-ups of the research behind the project.",
        html.Div(className="studies", children=[
            html.Nav(cards, className="study-list", **{"aria-label": "Studies"}),
            html.Article(content(items[0]["name"], items[0]["text"]), id="study-body",
                         className="card study-body"),
        ]),
    )


def register(app):
    @app.callback(Output("study-body", "children"), Output({"type": "study", "name": ALL}, "className"),
                  Input({"type": "study", "name": ALL}, "n_clicks"), State("theme", "data"), prevent_initial_call=True)
    def show(_clicks, mode):
        if not ctx.triggered_id:
            return no_update, no_update
        T.use(mode)  # charts are built in the theme on screen
        name = ctx.triggered_id["name"]
        items = studies()
        text = next((x["text"] for x in items if x["name"] == name), "")
        classes = ["study-card active" if x["name"] == name else "study-card" for x in items]
        return content(name, text), classes
