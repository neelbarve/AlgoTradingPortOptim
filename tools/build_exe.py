"""Build the standalone app, dist/FXPortfolio/FXPortfolio.exe, in a clean environment.

    python tools/build_exe.py           # from anywhere; takes about 10-15 minutes the first time
    python tools/build_exe.py --fresh   # throw away the build environment and make it again

It makes a virtual environment in .venv-build/ (git-ignored) with only requirements-build.txt in it, the app's own
packages plus PyInstaller, and runs FXPortfolio.spec from there. Building from your everyday Python instead would let
PyInstaller follow optional imports into whatever else is installed (PyTorch, Jupyter and so on): a slower build and a
bigger app. Later builds reuse the environment, so they skip the install.

Put the data in currencydata_raw/ first: the hourly pair files and the 5m, extra and macro folders are bundled (see
FXPortfolio.spec). Without them the exe still builds, and reads a currencydata_raw folder placed next to it.

Needs Python 3.10 or newer on Windows. Nothing here goes online except pip.
"""
import shutil
import subprocess
import sys
import time
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".venv-build"
PY = ENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
EXE = ROOT / "dist" / "FXPortfolio" / ("FXPortfolio.exe" if sys.platform == "win32" else "FXPortfolio")


def run(*args: str) -> None:
    print("\n>", " ".join(args), flush=True)
    subprocess.run(args, cwd=ROOT, check=True)


def main() -> None:
    if sys.version_info < (3, 10):
        sys.exit("Needs Python 3.10 or newer.")
    if "--fresh" in sys.argv and ENV.exists():
        shutil.rmtree(ENV)
    if not PY.exists():
        print(f"Making the build environment in {ENV.name}/")
        venv.create(ENV, with_pip=True)
    run(str(PY), "-m", "pip", "install", "--upgrade", "--quiet", "pip")
    run(str(PY), "-m", "pip", "install", "--quiet", "-r", "requirements-build.txt")

    data = ROOT / "currencydata_raw"
    missing = [d for d in ("5m", "extra", "macro") if not (data / d).is_dir()]
    if not any(data.glob("*_1h_*.csv")):
        print("\nNote: no hourly candle files in currencydata_raw/; the exe will need that folder next to it.")
    elif missing:
        print(f"\nNote: currencydata_raw/ has no {', '.join(missing)} folder; the pages that use it will say so.")

    start = time.time()
    run(str(PY), "-m", "PyInstaller", "--noconfirm", "--clean", "FXPortfolio.spec")
    if not EXE.exists():
        sys.exit("The build finished without making the exe; see PyInstaller's messages above.")
    size = sum(f.stat().st_size for f in EXE.parent.rglob("*") if f.is_file()) / 1e9
    print(f"\nBuilt {EXE.relative_to(ROOT)} in {(time.time() - start) / 60:.0f} min; the folder is {size:.1f} GB.")
    print("Keep the folder together: the exe needs the _internal folder beside it.")


if __name__ == "__main__":
    main()
