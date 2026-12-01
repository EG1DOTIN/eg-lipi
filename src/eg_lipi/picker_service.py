"""Shared picker state and filtering logic for the eg-lipi UI."""

from __future__ import annotations

from eg_lipi.emoji_data import (
    CharCategory,
    CharEntry,
    RecentStore,
    filter_chars,
    load_emoji_dataset,
    load_special_chars_dataset,
)


class PickerService:
    """Holds emoji/symbol datasets, recent store, and category/search queries."""

    def __init__(self, recent_store: RecentStore | None = None) -> None:
        self.unicode_version, self.emoji_categories, self.emoji_by_char = load_emoji_dataset()
        _, self.special_categories, self.special_by_char = load_special_chars_dataset()
        self.recent = recent_store or RecentStore()

    def categories_for_mode(self, mode: str) -> list[CharCategory]:
        """Return category list for 'emoji' or 'symbol' mode."""
        return self.emoji_categories if mode == "emoji" else self.special_categories

    def lookup_for_mode(self, mode: str) -> dict[str, CharEntry]:
        """Return character lookup mapping for 'emoji' or 'symbol' mode."""
        return self.emoji_by_char if mode == "emoji" else self.special_by_char

    def category_tabs_for_mode(self, mode: str) -> list[tuple[str, str]]:
        """Return `(key, display_label)` tuples for category buttons."""
        tabs: list[tuple[str, str]] = [
            ("Recent", "🕒 Recent"),
            ("All", "🌐 All"),
        ]
        for cat in self.categories_for_mode(mode):
            tabs.append((cat.name, f"{cat.icon} {cat.short_name}"))
        return tabs

    def query_entries(
        self,
        mode: str,
        category: str,
        query: str = "",
        include_skin_tones: bool = False,
    ) -> list[CharEntry]:
        """Return filtered entries for the active mode, category, and search query."""
        categories = self.categories_for_mode(mode)
        all_entries = [entry for cat in categories for entry in cat.entries]
        skin_flag = mode == "emoji" and include_skin_tones

        if query.strip():
            return filter_chars(all_entries, query=query, include_skin_tones=skin_flag)

        if category == "Recent":
            lookup = self.lookup_for_mode(mode)
            return [lookup[ch] for ch in self.recent.items() if ch in lookup]

        if category == "All":
            return filter_chars(all_entries, include_skin_tones=skin_flag)

        for cat in categories:
            if cat.name == category:
                return filter_chars(cat.entries, include_skin_tones=skin_flag)
        return []
