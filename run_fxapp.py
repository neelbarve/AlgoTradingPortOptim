"""Start the FX Strategy Portfolio app: a local Dash server shown in its own window.

    python run_fxapp.py                         # opens the app window
    python run_fxapp.py --no-window --port 8071 # server only, for checks over HTTP

The built app (dist/FXPortfolio/FXPortfolio.exe) takes the same options.
"""
import argparse
import os
import socket
import sys
import threading
import time
import urllib.request


def _quiet_streams():
    """A windowed build has no console; give logging somewhere harmless to write."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w"))


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(url: str, timeout: float = 60.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2):
                return True
        except Exception:
            time.sleep(0.25)
    return False


def main() -> None:
    _quiet_streams()
    parser = argparse.ArgumentParser(description="FX Strategy Portfolio")
    parser.add_argument("--no-window", action="store_true", help="run the server only; open the printed address in a browser")
    parser.add_argument("--port", type=int, default=0, help="port to serve on (default: a free one)")
    args = parser.parse_args()

    from fxapp import prefs
    from fxapp.app import create_app
    from fxapp.paths import assets_dir
    from fxapp.theme import PAGE

    app = create_app()
    port = args.port or _free_port()
    url = f"http://127.0.0.1:{port}/"
    serve = lambda: app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)  # noqa: E731
    if args.no_window:
        print(f"FX Strategy Portfolio at {url}", flush=True)
        serve()
        return
    threading.Thread(target=serve, daemon=True).start()
    _wait(url)
    try:
        import webview

        webview.settings["ALLOW_DOWNLOADS"] = True  # the tables' Download CSV buttons; Windows asks where to save
        # The window shows its background while the page loads: the saved theme's, so a dark start doesn't flash white.
        webview.create_window("FX Strategy Portfolio", url, width=1440, height=920, min_size=(900, 640),
                              background_color=PAGE[prefs.theme()])
        webview.start(icon=str(assets_dir() / "favicon.ico"))  # the logo in the title bar and taskbar, from source too
    except Exception:  # no native window available: fall back to the browser and keep serving
        import webbrowser

        webbrowser.open(url)
        while True:
            time.sleep(3600)


if __name__ == "__main__":
    main()
