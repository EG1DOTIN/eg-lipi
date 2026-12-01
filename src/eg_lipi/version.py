"""Single-source-of-truth version loader for eg-lipi."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as pkg_version

from eg_lipi.paths import VERSION_FILE


def get_version() -> str:
    """Return the application version from the bundled VERSION file or package metadata."""
    if VERSION_FILE.is_file():
        text = VERSION_FILE.read_text(encoding="utf-8").strip()
        if text:
            return text
    try:
        return pkg_version("eg-lipi")
    except PackageNotFoundError as exc:
        raise RuntimeError(f"Version file not found at {VERSION_FILE}") from exc


__version__ = get_version()
