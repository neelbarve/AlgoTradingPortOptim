"""What the app remembers between launches: the color theme.

Kept in the user's app-data folder (%APPDATA%\\FXPortfolio\\prefs.json on Windows), so it survives
rebuilds and never lands in the project folder.
"""
import json
import os
from pathlib import Path

FILE = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "FXPortfolio" / "prefs.json"
THEMES = ("light", "dark")


def load() -> dict:
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def theme() -> str:
    """The saved theme; light until the reader picks one."""
    saved = load().get("theme")
    return saved if saved in THEMES else "light"


def save(**values) -> None:
    try:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps({**load(), **values}, indent=2), encoding="utf-8")
    except OSError:
        pass  # a read-only profile: the choice still holds for this session
