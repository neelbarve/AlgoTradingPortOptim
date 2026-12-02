"""Where the app finds its files, both from source and inside the built executable."""
import sys
from pathlib import Path

from fxsim.config import DATA_DIR
from fxsim.rates import RATES_FILE

FROZEN = getattr(sys, "frozen", False)
# Read-only files shipped with the app: inside the bundle when built, the project root from source.
RESOURCES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent


def assets_dir() -> Path:
    return RESOURCES / "fxapp" / "assets"


def studies_dir() -> Path:
    return RESOURCES / "fxapp" / "studies"


def data_dir() -> Path:
    """The candle files: a `currencydata_raw` folder next to the app wins, else the bundled copy."""
    if FROZEN:
        beside = APP_DIR / "currencydata_raw"
        return beside if beside.is_dir() else RESOURCES / "currencydata_raw"
    return DATA_DIR


def rates_file() -> Path:
    """The policy rates: a `ratesdata` folder next to the app wins, else the bundled copy."""
    if FROZEN:
        beside = APP_DIR / "ratesdata" / RATES_FILE.name
        return beside if beside.is_file() else RESOURCES / "ratesdata" / RATES_FILE.name
    return RATES_FILE
