"""
Centralized path resolution supporting both source dev mode and
PyInstaller standalone Windows `.exe` bundles.
"""
from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_bundle_dir() -> Path:
    """Read-only bundled assets (`data/`, `frontend/dist/`)."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def get_app_dir() -> Path:
    """Writable user data directory (`presets/`, `downloads/`, `settings.json`)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


BUNDLE_DIR = get_bundle_dir()
APP_DIR = get_app_dir()
DATA_DIR = BUNDLE_DIR / "data"
FRONTEND_DIST = BUNDLE_DIR / "frontend" / "dist"
PRESETS_DIR = APP_DIR / "presets"
DOWNLOADS_DIR = APP_DIR / "downloads"
SETTINGS_FILE = APP_DIR / "settings.json"
