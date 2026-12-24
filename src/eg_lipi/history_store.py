"""Size-limited, rotating history store (1 MB to 50 MB max) in a dedicated module."""

from __future__ import annotations

import json
import logging
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from eg_lipi.paths import get_app_data_dir

_LOGGER = logging.getLogger(__name__)

HISTORY_LIMIT_MB_CHOICES: tuple[int, ...] = (1, 2, 5, 10, 20, 50)
MIN_HISTORY_LIMIT_MB = 1
MAX_HISTORY_LIMIT_MB = 50
DEFAULT_HISTORY_LIMIT_MB = 5
BYTES_PER_MB = 1024 * 1024
MAX_HISTORY_BYTES = MAX_HISTORY_LIMIT_MB * BYTES_PER_MB


def normalize_history_limit_mb(limit_mb: int) -> int:
    """Validate and clamp a history size limit in MB to allowed presets (max 50 MB)."""
    try:
        numeric = int(limit_mb)
    except (TypeError, ValueError):
        return DEFAULT_HISTORY_LIMIT_MB
    numeric = max(MIN_HISTORY_LIMIT_MB, min(MAX_HISTORY_LIMIT_MB, numeric))
    return min(HISTORY_LIMIT_MB_CHOICES, key=lambda choice: (abs(choice - numeric), choice))


def get_history_file_path() -> Path:
    """Return the portable path for persisting rotating copy/usage history."""
    return get_app_data_dir() / "history.jsonl"


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    """Single item recorded in the rotating history log."""

    text: str
    kind: str
    timestamp: str


class RotatingHistoryStore:
    """FIFO rotating history log bounded strictly by serialized UTF-8 byte size."""

    def __init__(
        self,
        path: Path | None = None,
        limit_mb: int = DEFAULT_HISTORY_LIMIT_MB,
        max_bytes: int | None = None,
    ) -> None:
        self._explicit_path = path
        if max_bytes is not None:
            self._max_bytes = max(1, min(MAX_HISTORY_BYTES, int(max_bytes)))
        else:
            self._max_bytes = normalize_history_limit_mb(limit_mb) * BYTES_PER_MB
        self._records: deque[tuple[HistoryEntry, bytes]] = deque()
        self._total_bytes = 0
        self.load()

    @property
    def path(self) -> Path:
        return self._explicit_path or get_history_file_path()

    @property
    def max_bytes(self) -> int:
        return self._max_bytes

    def current_bytes(self) -> int:
        """Return the current serialized size of all retained history entries in bytes."""
        return self._total_bytes

    def count(self) -> int:
        """Return the number of retained history entries."""
        return len(self._records)

    def _serialize_line(self, entry: HistoryEntry) -> bytes:
        payload = json.dumps(
            {"t": entry.timestamp, "k": entry.kind, "x": entry.text},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return (payload + "\n").encode("utf-8")

    def _rotate_to_budget(self) -> bool:
        """Evict oldest entries from the front until total size fits within max_bytes."""
        evicted = False
        while self._records and self._total_bytes > self._max_bytes:
            _oldest, raw = self._records.popleft()
            self._total_bytes -= len(raw)
            evicted = True
        return evicted

    def load(self) -> list[HistoryEntry]:
        """Load history lines from disk, skipping malformed lines and enforcing size cap."""
        self._records.clear()
        self._total_bytes = 0
        try:
            raw_lines = self.path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []

        for line in raw_lines:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            text = obj.get("x")
            if not isinstance(text, str) or not text:
                continue
            kind = str(obj.get("k") or "general")
            ts = str(obj.get("t") or "")
            entry = HistoryEntry(text=text, kind=kind, timestamp=ts)
            raw = self._serialize_line(entry)
            if len(raw) > self._max_bytes:
                continue
            self._records.append((entry, raw))
            self._total_bytes += len(raw)

        before = len(self._records)
        self._rotate_to_budget()
        if len(self._records) != before:
            self._save()
        return self.entries()

    def _save(self) -> None:
        target = self.path
        tmp = target.with_name(f".{target.name}.part")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_bytes(b"".join(raw for _entry, raw in self._records))
            tmp.replace(target)
        except OSError as exc:
            _LOGGER.warning("Failed to save history store at %s: %s", target, exc)
            tmp.unlink(missing_ok=True)

    def _append_line(self, raw: bytes) -> None:
        """Append a single serialized record in O(1), falling back to full rewrite on error."""
        target = self.path
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("ab") as fh:
                fh.write(raw)
        except OSError as exc:
            _LOGGER.warning("Failed to append history entry at %s: %s", target, exc)
            self._save()

    def _fit_oversized_entry(self, text: str, kind: str, ts: str) -> tuple[HistoryEntry, bytes] | None:
        """Binary-search the longest text prefix whose JSONL record fits within max_bytes."""
        lo, hi = 1, len(text)
        best: tuple[HistoryEntry, bytes] | None = None
        while lo <= hi:
            mid = (lo + hi) // 2
            candidate = HistoryEntry(text=text[:mid], kind=kind, timestamp=ts)
            raw = self._serialize_line(candidate)
            if len(raw) <= self._max_bytes:
                best = (candidate, raw)
                lo = mid + 1
            else:
                hi = mid - 1
        return best

    def record(self, text: str, kind: str = "general") -> list[HistoryEntry]:
        """Record an entry, evict oldest items when full, and persist efficiently."""
        if not text:
            return self.entries()

        needs_rewrite = False
        # Collapse immediate duplicate to avoid wasting space on repeated clicks.
        if self._records and self._records[-1][0].text == text and self._records[-1][0].kind == kind:
            _prev, raw = self._records.pop()
            self._total_bytes -= len(raw)
            needs_rewrite = True

        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        entry = HistoryEntry(text=text, kind=kind, timestamp=ts)
        raw = self._serialize_line(entry)

        # If a single giant payload exceeds the entire budget, trim accurately to fit JSON encoding.
        if len(raw) > self._max_bytes:
            fitted = self._fit_oversized_entry(text, kind, ts)
            if fitted is None:
                return self.entries()
            entry, raw = fitted

        self._records.append((entry, raw))
        self._total_bytes += len(raw)
        if self._rotate_to_budget() or needs_rewrite or not self.path.is_file():
            self._save()
        else:
            self._append_line(raw)
        return self.entries()

    def set_limit_mb(self, limit_mb: int) -> None:
        """Update the size cap in MB (max 50 MB) and immediately rotate out older items."""
        self.set_max_bytes(normalize_history_limit_mb(limit_mb) * BYTES_PER_MB)

    def set_max_bytes(self, max_bytes: int) -> None:
        """Update the exact byte cap (up to MAX_HISTORY_BYTES) and rotate if needed."""
        self._max_bytes = max(1, min(MAX_HISTORY_BYTES, int(max_bytes)))
        before = len(self._records)
        self._rotate_to_budget()
        if len(self._records) != before:
            self._save()

    def entries(self, kind: str | None = None, limit: int | None = None) -> list[HistoryEntry]:
        """Return retained entries ordered newest-first, optionally filtered by kind."""
        items = [entry for entry, _raw in reversed(self._records) if kind is None or entry.kind == kind]
        return items[:limit] if limit is not None else items

    def clear(self) -> None:
        """Remove all history entries from memory and disk."""
        self._records.clear()
        self._total_bytes = 0
        self._save()
