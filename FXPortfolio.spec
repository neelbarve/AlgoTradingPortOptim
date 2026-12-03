# PyInstaller build of the FX Strategy Portfolio app.
#   python tools/build_exe.py      # builds in a clean environment with only requirements-build.txt (recommended)
#   python -m PyInstaller --noconfirm FXPortfolio.spec      # builds with whatever the current Python has installed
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
# present. Left out: 1m_histdata if present (raw downloads for tools/fetch_histdata.py), unused/, the research cache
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
    # The app needs numpy, pandas, scipy, plotly, dash (Flask), pywebview, arch and statsmodels (arch's GARCH and the
    # pairs scan's cointegration test), and the standard library. Optional imports inside pandas, scipy and plotly
    # reach for the packages below when they are installed; the app uses none of them, so they are left out. The
    # clean environment tools/build_exe.py makes doesn't have them anyway; this list guards a build without it.
    excludes=[
        # GUI toolkits, notebooks and test tools
        "tkinter", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "ipykernel", "jupyter", "jupyter_client",
        "jupyter_core", "notebook", "nbformat", "nbconvert", "pytest", "streamlit",
        # plotting, imaging and documents (the app draws with plotly only)
        "matplotlib", "seaborn", "PIL", "cv2", "bokeh", "altair", "openpyxl", "xlsxwriter", "xlrd", "docx", "pptx",
        "reportlab", "fitz", "pypdf", "lxml", "bs4",
        # numerical and data extras pandas and scipy can use
        "numba", "llvmlite", "numexpr", "pyarrow", "xarray", "dask", "tables", "h5py", "sympy", "cvxpy", "networkx",
        "sqlalchemy",
        # machine learning
        "torch", "torchvision", "torchaudio", "tensorflow", "keras", "jax", "jaxlib", "onnxruntime", "sklearn",
        "xgboost", "lightgbm", "catboost", "transformers", "tokenizers", "spacy", "pymc", "pytensor", "shap",
        # cloud, web and data-download clients (the news engine uses the standard library)
        "botocore", "boto3", "s3transfer", "requests_toolbelt", "aiohttp", "fastapi", "uvicorn", "openai",
        "yfinance", "histdata", "qiskit",
    ],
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
