"""Portable, cross-platform path resolution for assets, user data, and fonts."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
SRC_DIR = PACKAGE_DIR.parent
PROJECT_ROOT = SRC_DIR.parent
VENV_DIR = PROJECT_ROOT / ".venv"

_PORTABLE_MODE = False


def is_frozen() -> bool:
    """Return True when running from a frozen executable (e.g. PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def get_bundle_root() -> Path:
    """Return the read-only root containing bundled assets and VERSION."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return PROJECT_ROOT


def get_portable_root() -> Path:
    """Return the writable root directory used when portable mode is active."""
    if not is_frozen():
        return PROJECT_ROOT
    exe = Path(sys.executable).resolve()
    # On macOS .app bundles (EG-Lipi.app/Contents/MacOS/EG-Lipi), store data beside the .app.
    if (
        exe.parent.name == "MacOS"
        and exe.parent.parent.name == "Contents"
        and exe.parent.parent.parent.suffix == ".app"
    ):
        return exe.parent.parent.parent.parent
    return exe.parent


BUNDLE_ROOT = get_bundle_root()
ASSETS_DIR = BUNDLE_ROOT / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
APP_ICON_PNG = ICONS_DIR / "eg-lipi.png"
APP_ICON_ICO = ICONS_DIR / "eg-lipi.ico"
APP_ICON_ICNS = ICONS_DIR / "eg-lipi.icns"
EMOJI_DATA_FILE = ASSETS_DIR / "emoji_data.json"
SPECIAL_CHARS_FILE = ASSETS_DIR / "special_chars.json"
VERSION_FILE = BUNDLE_ROOT / "VERSION"


def enable_portable_mode(enabled: bool = True) -> None:
    """Store user data inside `<portable_root>/data/` instead of OS home directories."""
    global _PORTABLE_MODE
    _PORTABLE_MODE = enabled


def is_portable_mode() -> bool:
    """Return True if portable data storage is enabled via flag, env, or `.portable` marker."""
    return (
        _PORTABLE_MODE
        or os.environ.get("EG_LIPI_PORTABLE") == "1"
        or (get_portable_root() / ".portable").is_file()
    )


def get_app_data_dir(subdir: str = "") -> Path:
    """Return the writable data directory for recent items, cache, and language packs."""
    override = os.environ.get("EG_LIPI_DATA_DIR", "").strip()
    if override:
        base = Path(override).expanduser()
    elif is_portable_mode():
        base = get_portable_root() / "data"
    elif sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        base = root / "eg-lipi"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "eg-lipi"
    else:
        xdg_data = os.environ.get("XDG_DATA_HOME")
        root = Path(xdg_data) if xdg_data else (Path.home() / ".local" / "share")
        base = root / "eg-lipi"

    return base / subdir if subdir else base


def get_user_fonts_dir(platform: str | None = None) -> Path:
    """Return the per-user font installation directory for the given or current OS."""
    plat = platform or sys.platform
    if plat == "darwin":
        return Path.home() / "Library" / "Fonts"
    if plat == "win32":
        local_app = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return local_app / "Microsoft" / "Windows" / "Fonts"
    xdg_data = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data) if xdg_data else (Path.home() / ".local" / "share")
    return base / "fonts"


def get_user_fontconfig_file() -> Path:
    """Return the user fontconfig snippet path on Linux/Unix."""
    xdg_cfg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_cfg) if xdg_cfg else (Path.home() / ".config")
    return base / "fontconfig" / "conf.d" / "01-eg-lipi.conf"
