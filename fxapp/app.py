"""The Dash app: one header, a page area, the active settings, the theme, and routing between pages."""
from dash import ALL, Dash, Input, Output, State, ctx, dcc, html, no_update

from . import charts, compute, prefs
from . import theme as T
from .components import error, header, progress
from .pages import (about, data, estimation, home, optimizer, portfolio, rebalancing, settings_page, strategy, studies,
                    trades, tuning)
from .paths import assets_dir

# Pages that show a finished run, and pages that only need the settings.
RUN_PAGES = {"/": home, "/portfolio": portfolio, "/trades": trades, "/optimizer": optimizer, "/rebalancing": rebalancing,
             "/strategy-trades": strategy, "/tuning": tuning, "/estimation": estimation}
SETTINGS_PAGES = {"/data": data, "/settings": settings_page, "/about": about}
TITLES = {"/": "Home", "/portfolio": "Portfolio", "/trades": "Trades", "/optimizer": "Optimizer", "/rebalancing": "Rebalancing",
          "/strategy-trades": "Strategy trades", "/tuning": "Tuning", "/estimation": "Estimation", "/data": "Data",
          "/studies": "Studies", "/settings": "Settings", "/about": "About"}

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


def render(path: str, active: dict | None):
    """The page for a path and the active settings. Returns (content, keep polling)."""
    path = path if path in TITLES else "/"
    run = compute.ensure(active)
    if path == "/studies":
        return studies.layout(), False
    if path in SETTINGS_PAGES:
        return SETTINGS_PAGES[path].layout(run, run.settings), path == "/about" and not run.done and run.status != "error"
    if run.status == "error":
        return error(run), False
    if not run.done:
        return progress(run), True
    return RUN_PAGES[path].layout(run), False


def layout():
    return html.Div([
        # "callback-nav": when a callback sends the app to a page (Settings' Run, Tuning's pick), go there without
        # reloading. The default reloads the page, which rebuilds this layout and puts the settings back to defaults.
        dcc.Location(id="url", refresh="callback-nav"),
        dcc.Store(id="active", data=compute.defaults()),
        dcc.Store(id="theme", data=prefs.theme()),
        dcc.Interval(id="poll", interval=1000, disabled=True),
        html.Div(id="header"),
        html.Main(id="page", className="main"),
    ], className="app")


def create_app() -> Dash:
    compute.market()  # load the candle files once, before the first page
    app = FXDash(__name__, title="FX Strategy Portfolio", update_title=None, assets_folder=str(assets_dir()),
                 suppress_callback_exceptions=True)
    app.layout = layout

    @app.callback(Output("page", "children"), Output("header", "children"), Output("poll", "disabled"),
                  Input("url", "pathname"), Input("active", "data"), Input("poll", "n_intervals"), State("theme", "data"))
    def route(path, active, _tick, mode):
        mode = T.use(mode)
        content, polling = render(path or "/", active)
        return content, header(path if path in TITLES else "/", mode), not polling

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

    for module in (strategy, tuning, studies, settings_page, optimizer, charts):
        module.register(app)
    compute.ensure(compute.defaults())  # start the default run straight away
    return app
