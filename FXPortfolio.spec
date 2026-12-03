# PyInstaller build of the FX Strategy Portfolio app.
#   python -m PyInstaller --noconfirm FXPortfolio.spec
# Output: dist/FXPortfolio/FXPortfolio.exe (keep the folder together; the exe needs _internal/ beside it).
# A currencydata_raw folder placed next to the exe replaces the bundled candle files, and a ratesdata folder
# there replaces the bundled policy rates.
import os

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

from pathlib import Path

datas = [
    ("fxapp/assets", "fxapp/assets"),
    ("fxapp/studies", "fxapp/studies"),
    ("ratesdata", "ratesdata"),
]
# Only the data the app reads: the hourly candles (PAIR_1h_*.csv), and the 5-minute, extra and macro folders when
# present. Left out: 1m_histdata (raw downloads for tools/fetch_histdata.py), unused/, the research cache
# 1h_from_5m.pkl and hourly files that aren't pairs (the app never reads them).
_DATA = Path("currencydata_raw")
datas += [(str(f), "currencydata_raw") for f in sorted(_DATA.glob("[A-Z][A-Z][A-Z][A-Z][A-Z][A-Z]_1h_*.csv"))]
datas += [(str(_DATA / d), f"currencydata_raw/{d}") for d in ("5m", "extra", "macro") if (_DATA / d).is_dir()]
datas += collect_data_files("dash") + collect_data_files("plotly")
for dist in ("dash", "flask", "werkzeug", "plotly", "pywebview"):
    datas += copy_metadata(dist)

a = Analysis(
    ["run_fxapp.py"],
    pathex=["."],
    datas=datas,
    hiddenimports=["fxsim.strategies.sma", "fxsim.strategies.macd", "fxsim.strategies.sma_macd", "fxsim.strategies.carry",
                   "fxsim.strategies.sharp_moves", "fxsim.strategies.research", "fxsim.strategies.day_open",
                   "webview.platforms.edgechromium", "webview.platforms.winforms"],
    # Nothing in the app imports these; excluded so an install that has them doesn't bundle them.
    # statsmodels is needed: arch (the GARCH book) and the pairs scan's cointegration test import it.
    excludes=["numba", "llvmlite", "streamlit", "tkinter", "matplotlib", "IPython", "pytest", "PyQt5",
              "PyQt6", "PySide2", "PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="FXPortfolio", console=False, upx=False,
          icon="fxapp/assets/favicon.ico")  # the logo (tools/make_logo.py); the window takes the exe's icon
coll = COLLECT(exe, a.binaries, a.datas, name="FXPortfolio", upx=False)

# PyInstaller writes the exe to build/FXPortfolio/ first and copies it into dist/ with its _internal folder. The copy
# left in build/ has no _internal beside it, so opening it fails with "python314.dll not found". Remove it, so the
# only FXPortfolio.exe is the one that runs: dist/FXPortfolio/FXPortfolio.exe. (The next build writes it again.)
if os.path.exists(exe.name):
    os.remove(exe.name)
