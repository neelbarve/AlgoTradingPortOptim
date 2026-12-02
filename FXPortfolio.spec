# PyInstaller build of the FX Strategy Portfolio app.
#   python -m PyInstaller --noconfirm FXPortfolio.spec
# Output: dist/FXPortfolio/FXPortfolio.exe (keep the folder together; the exe needs _internal/ beside it).
# A currencydata_raw folder placed next to the exe replaces the bundled candle files, and a ratesdata folder
# there replaces the bundled policy rates.
import os

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

datas = [
    ("fxapp/assets", "fxapp/assets"),
    ("fxapp/studies", "fxapp/studies"),
    ("currencydata_raw", "currencydata_raw"),
    ("ratesdata", "ratesdata"),
]
datas += collect_data_files("dash") + collect_data_files("plotly")
for dist in ("dash", "flask", "werkzeug", "plotly", "pywebview"):
    datas += copy_metadata(dist)

a = Analysis(
    ["run_fxapp.py"],
    pathex=["."],
    datas=datas,
    hiddenimports=["fxsim.strategies.sma", "fxsim.strategies.macd", "fxsim.strategies.sma_macd", "fxsim.strategies.carry",
                   "fxsim.strategies.sharp_moves",
                   "webview.platforms.edgechromium", "webview.platforms.winforms"],
    # Nothing in the app imports these; excluded so an install that has them doesn't bundle them.
    excludes=["numba", "llvmlite", "streamlit", "statsmodels", "tkinter", "matplotlib", "IPython", "pytest", "PyQt5",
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
