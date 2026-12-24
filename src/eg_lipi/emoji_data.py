"""Dataset loader, search helpers, and recent history for emojis and special characters."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from eg_lipi.paths import (
    EMOJI_DATA_FILE,
    SPECIAL_CHARS_FILE,
    get_app_data_dir,
)

MAX_RECENT = 40

CATEGORY_META: dict[str, tuple[str, str]] = {
    "Smileys & Emotion": ("😀", "Smileys"),
    "People & Body": ("👋", "People"),
    "Animals & Nature": ("🐻", "Animals"),
    "Food & Drink": ("🍔", "Food"),
    "Travel & Places": ("✈️", "Travel"),
    "Activities": ("⚽", "Activities"),
    "Objects": ("💡", "Objects"),
    "Symbols": ("❤️", "Symbols"),
    "Flags": ("🏁", "Flags"),
    "Math & Logic": ("∑", "Math"),
    "Arrows": ("→", "Arrows"),
    "Currency & Units": ("€", "Currency"),
    "Punctuation": ("§", "Punctuation"),
    "Shapes & UI": ("★", "Shapes"),
    "Box & Blocks": ("┌", "Box"),
}


def get_recent_file_path() -> Path:
    """Return the portable path for persisting recently copied items."""
    return get_app_data_dir() / "recent.json"


@dataclass(frozen=True, slots=True)
class CharEntry:
    """Single Unicode emoji or special/mathematical character entry."""

    char: str
    name: str
    category: str
    subgroup: str
    kind: str = "emoji"
    is_skin_tone: bool = False

    @property
    def codepoints(self) -> str:
        """Return space-separated U+XXXX codepoint notation."""
        return format_codepoints(self.char)


EmojiEntry = CharEntry


@dataclass(frozen=True, slots=True)
class CharCategory:
    """Named category containing character entries."""

    name: str
    icon: str
    short_name: str
    kind: str
    entries: tuple[CharEntry, ...]

    @property
    def emojis(self) -> tuple[CharEntry, ...]:
        """Backwards-compatible alias for entries."""
        return self.entries


EmojiCategory = CharCategory


def format_codepoints(text: str) -> str:
    """Format a string into Unicode codepoint labels (e.g. 'U+1F600')."""
    return " ".join(f"U+{ord(ch):04X}" for ch in text)


def load_char_dataset(
    data_path: Path,
    kind: str = "emoji",
) -> tuple[str, list[CharCategory], dict[str, CharEntry]]:
    """Load categorized character entries from a JSON dataset file."""
    with data_path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)

    version = str(raw.get("version", ""))
    categories: list[CharCategory] = []
    by_char: dict[str, CharEntry] = {}

    for cat_obj in raw.get("categories", []):
        cat_name = cat_obj["name"]
        default_icon, default_short = CATEGORY_META.get(cat_name, ("❔", cat_name))
        icon = cat_obj.get("icon", default_icon)
        short_name = cat_obj.get("short_name", default_short)

        entries: list[CharEntry] = []
        for item in cat_obj.get("emojis", []):
            entry = CharEntry(
                char=item["c"],
                name=item["n"],
                category=cat_name,
                subgroup=item.get("s", ""),
                kind=kind,
                is_skin_tone=bool(item.get("t", 0)),
            )
            entries.append(entry)
            by_char.setdefault(entry.char, entry)

        categories.append(
            CharCategory(
                name=cat_name,
                icon=icon,
                short_name=short_name,
                kind=kind,
                entries=tuple(entries),
            )
        )

    return version, categories, by_char


def load_emoji_dataset(
    data_path: Path | None = None,
) -> tuple[str, list[CharCategory], dict[str, CharEntry]]:
    """Load categorized emoji entries from assets/emoji_data.json."""
    return load_char_dataset(data_path or EMOJI_DATA_FILE, kind="emoji")


def load_special_chars_dataset(
    data_path: Path | None = None,
) -> tuple[str, list[CharCategory], dict[str, CharEntry]]:
    """Load categorized special & mathematical characters from assets/special_chars.json."""
    return load_char_dataset(data_path or SPECIAL_CHARS_FILE, kind="symbol")


SearchIndexEntry = tuple[CharEntry, str, str]


def build_search_index(entries: Iterable[CharEntry]) -> tuple[SearchIndexEntry, ...]:
    """Precompute lowercase search haystacks and codepoints for fast filtering."""
    return tuple(
        (
            entry,
            f"{entry.name} {entry.subgroup.replace('-', ' ')} {entry.category}".lower(),
            entry.codepoints.lower(),
        )
        for entry in entries
    )


def filter_indexed_chars(
    index: Iterable[SearchIndexEntry],
    query: str = "",
    include_skin_tones: bool = False,
) -> list[CharEntry]:
    """Filter pre-indexed character entries by search query and skin-tone preference."""
    tokens = [tok for tok in query.strip().lower().split() if tok]
    results: list[CharEntry] = []

    for entry, haystack, codepoints in index:
        if entry.is_skin_tone and not include_skin_tones:
            continue
        if not tokens:
            results.append(entry)
            continue
        if all(tok in haystack or tok in entry.char or tok in codepoints for tok in tokens):
            results.append(entry)

    return results


def filter_chars(
    entries: Iterable[CharEntry],
    query: str = "",
    include_skin_tones: bool = False,
) -> list[CharEntry]:
    """Filter character entries by search query and skin-tone preference."""
    return filter_indexed_chars(
        build_search_index(entries),
        query=query,
        include_skin_tones=include_skin_tones,
    )


filter_emojis = filter_chars


class RecentStore:
    """Persists recently copied characters in the user's portable data directory."""

    def __init__(self, path: Path | None = None, limit: int = MAX_RECENT) -> None:
        self._explicit_path = path
        self.limit = limit
        self._chars: list[str] = []
        self.load()

    @property
    def path(self) -> Path:
        return self._explicit_path or get_recent_file_path()

    def load(self) -> list[str]:
        """Load recent characters from disk, safely ignoring corrupt data."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._chars = [str(item) for item in data if isinstance(item, str) and item][: self.limit]
            else:
                self._chars = []
        except (OSError, json.JSONDecodeError):
            self._chars = []
        return list(self._chars)

    def add(self, char: str) -> list[str]:
        """Record a character as most recently used and persist to disk."""
        if not char:
            return list(self._chars)
        updated = [char] + [c for c in self._chars if c != char]
        self._chars = updated[: self.limit]
        self._save()
        return list(self._chars)

    def items(self) -> list[str]:
        """Return recently copied characters, newest first."""
        return list(self._chars)

    def _save(self) -> None:
        target = self.path
        tmp = target.with_name(f".{target.name}.part")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(
                json.dumps(self._chars, ensure_ascii=False),
                encoding="utf-8",
            )
            tmp.replace(target)
        except OSError:
            tmp.unlink(missing_ok=True)
