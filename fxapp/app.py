"""The Dash app: one header, a page area, the active settings, the theme, and routing between pages."""
from dash import ALL, Dash, Input, Output, State, ctx, dcc, html, no_update

from . import charts, compute, prefs
from . import settings as S
from . import theme as T
from .components import MENUS, PAGES, error, flow_nav, header, period_warning, progress
from .pages import (about, architecture, data, estimation, garch, home, improvements, news, optimizer, pairs, portfolio, rebalancing,
                    settings_page, signals, strategies_page, strategy, stress, studies, trades, tuning)
from .paths import assets_dir

# Pages that show a finished run, and pages that only need the settings.
RUN_PAGES = {"/": home, "/portfolio": portfolio, "/trades": trades, "/optimizer": optimizer, "/rebalancing": rebalancing,
             "/strategy-trades": strategy, "/tuning": tuning, "/estimation": estimation, "/stress": stress, "/garch": garch,
             "/improvements": improvements}
SETTINGS_PAGES = {"/data": data, "/settings": settings_page, "/strategies": strategies_page, "/about": about}
# Pages that don't wait for the run: they build or read their own data.
OWN_PAGES = {"/signals": signals, "/pairs": pairs, "/news": news, "/architecture": architecture}
# Pages a chart click can open on the trades it picked (?signals=...).
QUERY_PAGES = {"/trades", "/optimizer"}
TITLES = dict(PAGES + MENUS)

# Runs in the window: the page's CSS follows <html data-theme>, and the switch's buttons say which is on.
APPLY_THEME = """
function (mode) {
    mode = mode === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", mode);
    document.querySelectorAll("[data-theme-choice]").forEach(function (b) {
        b.setAttribute("aria-pressed", b.getAttribute("data-theme-choice") === mode ? "true" : "false");
    });
}
"""


class FXDash(Dash):
    def interpolate_index(self, **kwargs):
        """Stamp the saved theme on <html>, so the first paint is already in it."""
        return super().interpolate_index(**kwargs).replace("<html>", f'<html lang="en" data-theme="{prefs.theme()}">', 1)


def render(path: str, active: dict | None, query: str = ""):
    """The page for a path, the active settings and the URL's query. Returns (content, keep polling)."""
    path = path if path in TITLES else "/"
    run = compute.ensure(active)
    if path == "/studies":
        return studies.layout(), False
    if path in OWN_PAGES:
        return OWN_PAGES[path].layout(run), False
    if path in SETTINGS_PAGES:
        return SETTINGS_PAGES[path].layout(run, run.settings), path == "/about" and not run.done and run.status != "error"
    if run.status == "error":
        return error(run), False
    if not run.done:
        return progress(run), True
    content = RUN_PAGES[path].layout(run, query) if path in QUERY_PAGES else RUN_PAGES[path].layout(run)
    warning = period_warning(S.period_problems(run.settings), on_results=True)
    if warning is not None and isinstance(getattr(content, "children", None), list):
        content.children.insert(1, warning)  # under the page's title
    return content, False


def layout():
    return html.Div([
        # "callback-nav": when a callback sends the app to a page (Settings' Run, Tuning's pick), go there without
        # reloading. The default reloads the page, which rebuilds this layout and puts the settings back to defaults.
        dcc.Location(id="url", refresh="callback-nav"),
        dcc.Store(id="active", data=compute.defaults()),
        dcc.Store(id="theme", data=prefs.theme()),
        dcc.Store(id="chart-pick"),  # a click on a trade marker (assets/chart-picks.js; fxapp/charts.py)
        dcc.Interval(id="poll", interval=1000, disabled=True),
        dcc.Store(id="run-state"),
        html.Div(id="header"),
        html.Main(id="page", className="main"),
    ], className="app")


def create_app() -> Dash:
    compute.market()  # load the candle files once, before the first page
    from fxnews import engine as news_engine
    news_engine.engine()  # the news engine polls in the background from now on
    app = FXDash(__name__, title="FX Strategy Portfolio", update_title=None, assets_folder=str(assets_dir()),
                 suppress_callback_exceptions=True)
    app.layout = layout

    @app.callback(Output("page", "children"), Output("header", "children"), Output("poll", "disabled"),
                  Input("url", "pathname"), Input("url", "search"), Input("active", "data"), Input("run-state", "data"),
                  State("theme", "data"))
    def route(path, query, active, _state, mode):
        mode = T.use(mode)
        path = path if path in TITLES else "/"
        content, polling = render(path, active, query or "")
        steps = flow_nav(path)
        if steps is not None and not polling and isinstance(getattr(content, "children", None), list):
            content.children.append(steps)
        return content, header(path, mode), not polling

    # The 1 s tick only runs this cheap check. Ticking route directly broke the page: a finished page takes
    # longer than 1 s to draw, so each tick replaced the last one's answer and the page (and tab clicks) never landed.
    @app.callback(Output("run-state", "data"), Output("poll", "disabled", allow_duplicate=True),
                  Input("poll", "n_intervals"), State("active", "data"), State("run-state", "data"),
                  prevent_initial_call=True)
    def watch(tick, active, last):
        run = compute.ensure(active)
        finished = run.done or run.status == "error"
        state = f"{id(run)}:{run.status}" if finished else tick  # a new tick each second keeps the progress page live
        return (no_update if state == last else state), finished

    @app.callback(Output("theme", "data"), Input("theme-light", "n_clicks"), Input("theme-dark", "n_clicks"),
                  State("theme", "data"), prevent_initial_call=True)
    def choose_theme(light_clicks, dark_clicks, current):
        # The header is redrawn on every page change, and Dash calls this for the redrawn buttons
        # despite prevent_initial_call. Only a real click (n_clicks set) picks a theme.
        if not {"theme-light": light_clicks, "theme-dark": dark_clicks}.get(ctx.triggered_id):
            return no_update
        mode = ctx.triggered_id.removeprefix("theme-")
        if mode == current:
            return no_update
        prefs.save(theme=mode)
        return mode

    @app.callback(Output({"type": "fx-graph", "index": ALL}, "figure"), Input("theme", "data"),
                  State({"type": "fx-graph", "index": ALL}, "figure"), prevent_initial_call=True)
    def recolor_graphs(mode, figures):
        """The charts on screen, swapped to the new theme in place (no page redraw, so nothing resets)."""
        return [T.recolor(f, mode) for f in figures]

    app.clientside_callback(APPLY_THEME, Input("theme", "data"))

    for module in (strategy, tuning, studies, settings_page, optimizer, charts, trades, home, rebalancing, stress, garch,
                   improvements, signals, pairs, news, strategies_page):
        module.register(app)
    compute.ensure(compute.defaults())  # start the default run straight away
    return app
