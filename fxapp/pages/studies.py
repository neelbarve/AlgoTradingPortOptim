"""Studies: the markdown write-ups in the app's studies folder."""
from dash import ALL, Input, Output, ctx, dcc, html, no_update

from ..components import page
from ..paths import studies_dir


def studies() -> list[dict]:
    """Every studies/*.md file: its title (first heading), a one-line summary (first paragraph) and its text."""
    out = []
    for f in sorted(studies_dir().glob("*.md")):
        text = f.read_text(encoding="utf-8")
        lines = [ln.strip() for ln in text.splitlines()]
        title = next((ln.lstrip("# ") for ln in lines if ln.startswith("# ")), f.stem)
        blurb = next((ln for ln in lines if ln and not ln.startswith(("#", "|", "-", ">", "!"))), "")
        out.append({"name": f.stem, "title": title, "blurb": blurb[:160] + ("…" if len(blurb) > 160 else ""), "text": text})
    return out


def layout(_run=None):
    items = studies()
    if not items:
        return page("Studies", f"No studies yet: add markdown files to {studies_dir()}.")
    cards = [html.Button([html.Span(x["title"], className="study-title"), html.Span(x["blurb"], className="study-blurb"),
                          html.Span(f"studies/{x['name']}.md", className="study-file")],
                         id={"type": "study", "name": x["name"]}, n_clicks=0, className="study-card" + (" active" if i == 0 else ""))
             for i, x in enumerate(items)]
    return page(
        "Studies",
        "Write-ups of the research behind the project. Each study is a markdown file in the app's studies folder; adding a file "
        "adds a study here.",
        html.Div(className="studies", children=[
            html.Nav(cards, className="study-list", **{"aria-label": "Studies"}),
            html.Article(dcc.Markdown(items[0]["text"], className="markdown", link_target="_blank"), id="study-body",
                         className="card study-body"),
        ]),
    )


def register(app):
    @app.callback(Output("study-body", "children"), Output({"type": "study", "name": ALL}, "className"),
                  Input({"type": "study", "name": ALL}, "n_clicks"), prevent_initial_call=True)
    def show(_clicks):
        if not ctx.triggered_id:
            return no_update, no_update
        name = ctx.triggered_id["name"]
        items = studies()
        text = next((x["text"] for x in items if x["name"] == name), "")
        classes = ["study-card active" if x["name"] == name else "study-card" for x in items]
        return dcc.Markdown(text, className="markdown", link_target="_blank"), classes
