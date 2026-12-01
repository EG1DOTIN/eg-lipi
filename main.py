#!/usr/bin/env python3
"""Portable cross-platform entry point for eg-lipi (unified wxPython UI)."""

from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"
VENV_DIR = PROJECT_ROOT / ".venv"
SYSTEM_DIST_PACKAGES = Path("/usr/lib/python3/dist-packages")


def _attach_local_venv() -> None:
    """Attach project-local .venv site-packages if present without hardcoding paths."""
    if getattr(sys, "frozen", False) or not VENV_DIR.is_dir():
        return
    ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
    for site_dir in (
        VENV_DIR / "lib" / ver / "site-packages",
        VENV_DIR / "Lib" / "site-packages",
    ):
        if site_dir.is_dir() and str(site_dir) not in sys.path:
            sys.path.append(str(site_dir))


_attach_local_venv()
if not getattr(sys, "frozen", False) and str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from eg_lipi import __version__  # noqa: E402
from eg_lipi.paths import enable_portable_mode  # noqa: E402


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _find_system_python() -> str | None:
    """Locate system Python on Linux if invoked from an isolated venv lacking wx."""
    for candidate in (shutil.which("python3"), "/usr/bin/python3"):
        if candidate and Path(candidate).is_file() and os.path.abspath(sys.executable) != os.path.abspath(candidate):
            return candidate
    return None


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "--version",
        "-V",
        action="store_true",
        help="Print eg-lipi version and exit",
    )
    parser.add_argument(
        "--portable",
        action="store_true",
        help="Store user data (recent history, language packs) inside ./data/",
    )
    known, remaining = parser.parse_known_args(raw_argv)

    if known.version:
        if sys.stdout is not None:
            print(f"eg-lipi {__version__}")
        return 0

    if known.portable:
        enable_portable_mode(True)

    if not getattr(sys, "frozen", False) and not _has_module("wx") and sys.platform.startswith("linux"):
        sys_py = _find_system_python()
        if sys_py:
            os.execv(sys_py, [sys_py, str(Path(__file__).resolve()), *raw_argv])

    try:
        from eg_lipi.ui_wx import main as wx_main
    except ImportError as exc:
        raise SystemExit(
            "wxPython is not installed.\n"
            "  Windows / macOS: pip install -r requirements.txt\n"
            "  Debian / Ubuntu: sudo apt install python3-wxgtk4.0"
        ) from exc
    return wx_main(remaining)


if __name__ == "__main__":
    raise SystemExit(main())
