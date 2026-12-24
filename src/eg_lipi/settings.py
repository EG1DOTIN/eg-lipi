"""Persisted user preferences (system tray, bounded font size, rotating history limit)."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

from eg_lipi.history_store import DEFAULT_HISTORY_LIMIT_MB, normalize_history_limit_mb
from eg_lipi.paths import get_app_data_dir

_LOGGER = logging.getLogger(__name__)

MIN_FONT_SIZE = 10
MAX_FONT_SIZE = 28
DEFAULT_FONT_SIZE = 16


def clamp_font_size(size: int) -> int:
    """Clamp UI/content font size strictly within [MIN_FONT_SIZE, MAX_FONT_SIZE]."""
    try:
        numeric = int(size)
    except (TypeError, ValueError):
        return DEFAULT_FONT_SIZE
    return max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, numeric))


def get_settings_file_path() -> Path:
    """Return the portable path for persisting user settings."""
    return get_app_data_dir() / "settings.json"


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Immutable snapshot of eg-lipi preferences (always dark theme)."""

    system_tray: bool = False
    font_size: int = DEFAULT_FONT_SIZE
    history_limit_mb: int = DEFAULT_HISTORY_LIMIT_MB
    dark_theme: bool = True

    def with_updates(
        self,
        *,
        system_tray: bool | None = None,
        font_size: int | None = None,
        history_limit_mb: int | None = None,
    ) -> AppSettings:
        """Return a validated copy with updated preference fields."""
        return AppSettings(
            system_tray=self.system_tray if system_tray is None else bool(system_tray),
            font_size=self.font_size if font_size is None else clamp_font_size(font_size),
            history_limit_mb=(
                self.history_limit_mb
                if history_limit_mb is None
                else normalize_history_limit_mb(history_limit_mb)
            ),
            dark_theme=True,
        )


class SettingsStore:
    """Loads and saves validated AppSettings to disk safely."""

    def __init__(self, path: Path | None = None) -> None:
        self._explicit_path = path
        self._settings = AppSettings()
        self.load()

    @property
    def path(self) -> Path:
        return self._explicit_path or get_settings_file_path()

    @property
    def current(self) -> AppSettings:
        return self._settings

    def load(self) -> AppSettings:
        """Load settings from disk, falling back to safe defaults on corrupt JSON."""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self._settings = AppSettings()
            return self._settings

        if not isinstance(raw, dict):
            self._settings = AppSettings()
            return self._settings

        self._settings = AppSettings(
            system_tray=bool(raw.get("system_tray", False)),
            font_size=clamp_font_size(raw.get("font_size", DEFAULT_FONT_SIZE)),
            history_limit_mb=normalize_history_limit_mb(
                raw.get("history_limit_mb", DEFAULT_HISTORY_LIMIT_MB)
            ),
            dark_theme=True,
        )
        return self._settings

    def save(self, settings: AppSettings | None = None) -> AppSettings:
        """Persist validated settings atomically via a temporary `.part` file."""
        if settings is not None:
            self._settings = settings.with_updates()
        target = self.path
        tmp = target.with_name(f".{target.name}.part")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(
                json.dumps(asdict(self._settings), indent=2),
                encoding="utf-8",
            )
            tmp.replace(target)
        except OSError as exc:
            _LOGGER.warning("Failed to save settings at %s: %s", target, exc)
            tmp.unlink(missing_ok=True)
        return self._settings

    def update(
        self,
        *,
        system_tray: bool | None = None,
        font_size: int | None = None,
        history_limit_mb: int | None = None,
    ) -> AppSettings:
        """Apply validated updates and save immediately."""
        updated = self._settings.with_updates(
            system_tray=system_tray,
            font_size=font_size,
            history_limit_mb=history_limit_mb,
        )
        return self.save(updated)
