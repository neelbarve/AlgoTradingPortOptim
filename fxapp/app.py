"""The Dash app: one header, a page area, the active settings, and routing between pages."""
from dash import Dash, Input, Output, dcc, html

from . import compute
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


def create_app() -> Dash:
    compute.market()  # load the candle files once, before the first page
    app = Dash(__name__, title="FX Strategy Portfolio", update_title=None, assets_folder=str(assets_dir()),
               suppress_callback_exceptions=True)
    app.layout = html.Div([
        dcc.Location(id="url"),
        dcc.Store(id="active", data=compute.defaults()),
        dcc.Interval(id="poll", interval=1000, disabled=True),
        html.Div(id="header"),
        html.Main(id="page", className="main"),
    ], className="app")

    @app.callback(Output("page", "children"), Output("header", "children"), Output("poll", "disabled"),
                  Input("url", "pathname"), Input("active", "data"), Input("poll", "n_intervals"))
    def route(path, active, _tick):
        content, polling = render(path or "/", active)
        return content, header(path if path in TITLES else "/"), not polling

    for module in (strategy, tuning, studies, settings_page):
        module.register(app)
    compute.ensure(compute.defaults())  # start the default run straight away
    return app
