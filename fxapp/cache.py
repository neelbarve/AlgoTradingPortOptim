"""What never changes between launches, kept on disk: the loaded candle and rates data, and the study charts
(drawn from fixed data, with no settings). Runs are not kept: changed settings are always run again.

Kept in the user's app-data folder (%APPDATA%\\FXPortfolio\\cache on Windows), never in the project. Each entry's
name is a hash of what it was made from: its own key, the program's code and the data files (names, sizes and
modification times). Changing any of them gives a new name, so an old entry is never read by mistake; the oldest
entries are deleted once there are more than KEEP.
"""
import hashlib
import pickle
import sys
from functools import lru_cache
from pathlib import Path

from . import prefs
from .paths import data_dir, rates_file, studies_dir

DIR = prefs.FILE.parent / "cache"
KEEP = {"market": 2, "chart": 100, "history": 1, "research": 2}   # entries of each kind; the data is about 25 MB, a study chart well under 1 MB
ROOT = Path(__file__).resolve().parents[1]


def _stat(paths) -> list:
    out = []
    for p in sorted(paths):
        try:
            st = p.stat()
            out.append((p.name, st.st_size, int(st.st_mtime)))
        except OSError:
            pass
    return out


@lru_cache(maxsize=1)
def _code() -> str:
    """The program's code: its source files, or the executable itself in the packaged app."""
    if getattr(sys, "frozen", False):
        return repr(_stat([Path(sys.executable)]))
    h = hashlib.sha256()
    for f in sorted([*ROOT.joinpath("fxsim").rglob("*.py"), *ROOT.joinpath("fxapp").rglob("*.py")]):
        h.update(f.read_bytes())
    return h.hexdigest()


def _data(kind: str) -> str:
    """The candle files and the rates file, and for study charts the studies' data too (names, sizes, times)."""
    files = [p for p in [*data_dir().glob("*"), *data_dir().glob("5m/*")] if p.is_file()] + [rates_file()]
    if kind == "chart":
        files += [p for p in studies_dir().rglob("*") if p.is_file()]
    return repr(_stat(files))


def _path(kind: str, key: str) -> Path:
    return DIR / f"{kind}-{hashlib.sha256(f'{kind}|{key}|{_code()}|{_data(kind)}'.encode()).hexdigest()[:24]}.pkl"


def load(kind: str, key: str):
    """The saved value, or None if there is none (or it cannot be read)."""
    try:
        with _path(kind, key).open("rb") as f:
            return pickle.load(f)
    except Exception:  # missing, half-written or from another version: make it again
        return None


def save(kind: str, key: str, value) -> None:
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        path = _path(kind, key)
        tmp = path.with_suffix(".tmp")
        with tmp.open("wb") as f:
            pickle.dump(value, f, protocol=pickle.HIGHEST_PROTOCOL)
        tmp.replace(path)   # whole or not at all: a crash mid-write leaves no broken entry
        old = sorted(DIR.glob(f"{kind}-*.pkl"), key=lambda p: p.stat().st_mtime)[:-KEEP.get(kind, 20)]
        for p in old:
            p.unlink(missing_ok=True)
    except Exception:  # a full or read-only disk: the app still works, it just recomputes next time
        pass
