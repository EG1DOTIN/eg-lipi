"""Tests for rotating size-limited history, bounded settings, and app icons."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_DIR / "src"
sys.path.insert(0, str(SRC_DIR))

from eg_lipi.history_store import (  # noqa: E402
    HISTORY_LIMIT_MB_CHOICES,
    MAX_HISTORY_BYTES,
    MAX_HISTORY_LIMIT_MB,
    RotatingHistoryStore,
    normalize_history_limit_mb,
)
from eg_lipi.paths import APP_ICON_ICNS, APP_ICON_ICO, APP_ICON_PNG, ICONS_DIR  # noqa: E402
from eg_lipi.settings import (  # noqa: E402
    DEFAULT_FONT_SIZE,
    MAX_FONT_SIZE,
    MIN_FONT_SIZE,
    SettingsStore,
    clamp_font_size,
)


class TestRotatingHistoryStore(unittest.TestCase):
    def test_fifo_rotation_when_byte_cap_is_reached(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hist_path = Path(tmp) / "history.jsonl"
            store = RotatingHistoryStore(path=hist_path, max_bytes=320)

            for idx in range(12):
                store.record(f"item-{idx:02d}-" + ("x" * 24), kind="hindi")

            self.assertLessEqual(store.current_bytes(), 320)
            self.assertLessEqual(hist_path.stat().st_size, 320)
            retained = [e.text for e in store.entries()]
            # Newest entries are retained, oldest entries were rotated out.
            self.assertTrue(retained[0].startswith("item-11-"))
            self.assertFalse(any(t.startswith("item-00-") for t in retained))

            # Reload from disk preserves exact bounded entries.
            reloaded = RotatingHistoryStore(path=hist_path, max_bytes=320)
            self.assertEqual([e.text for e in reloaded.entries()], retained)

    def test_shrinking_limit_rotates_oldest_immediately(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hist_path = Path(tmp) / "history.jsonl"
            store = RotatingHistoryStore(path=hist_path, max_bytes=1000)
            for idx in range(10):
                store.record(f"msg-{idx}-" + ("a" * 50), kind="translator")
            before_count = store.count()
            self.assertGreater(before_count, 4)

            store.set_max_bytes(240)
            self.assertLess(store.count(), before_count)
            self.assertLessEqual(store.current_bytes(), 240)
            self.assertTrue(store.entries()[0].text.startswith("msg-9-"))

    def test_limit_mb_presets_and_corrupt_lines(self) -> None:
        self.assertEqual(HISTORY_LIMIT_MB_CHOICES, (1, 2, 5, 10, 20, 50))
        self.assertEqual(normalize_history_limit_mb(1), 1)
        self.assertEqual(normalize_history_limit_mb(50), 50)
        self.assertEqual(normalize_history_limit_mb(999), MAX_HISTORY_LIMIT_MB)
        self.assertEqual(normalize_history_limit_mb(-5), 1)
        self.assertEqual(MAX_HISTORY_BYTES, 50 * 1024 * 1024)

        with tempfile.TemporaryDirectory() as tmp:
            hist_path = Path(tmp) / "history.jsonl"
            hist_path.write_text("{bad json\n{\"x\":\"\",\"k\":\"emoji\"}\n", encoding="utf-8")
            store = RotatingHistoryStore(path=hist_path, limit_mb=1)
            self.assertEqual(store.count(), 0)
            store.record("😀", kind="emoji")
            self.assertEqual(store.count(), 1)
            store.clear()
            self.assertEqual(store.count(), 0)
            self.assertEqual(store.current_bytes(), 0)

    def test_dedup_kind_filtering_and_oversized_entry_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hist_path = Path(tmp) / "history.jsonl"
            store = RotatingHistoryStore(path=hist_path, max_bytes=260)

            store.record("नमस्ते", kind="hindi")
            store.record("नमस्ते", kind="hindi")  # immediate duplicate collapsed
            self.assertEqual(store.count(), 1)

            store.record("😀", kind="emoji")
            store.record("नमस्ते", kind="hindi")  # non-consecutive preserved
            self.assertEqual(store.count(), 3)
            self.assertEqual(len(store.entries(kind="hindi")), 2)
            self.assertEqual(len(store.entries(limit=1)), 1)

            # Single oversized entry is truncated so total bytes stay strictly <= max_bytes.
            store.record("Z" * 1000, kind="translator")
            self.assertLessEqual(store.current_bytes(), 260)
            self.assertLessEqual(hist_path.stat().st_size, 260)

            # JSON-escaped payloads (quotes/newlines) also stay strictly within max_bytes.
            store.record('"\n\\' * 200, kind="translator")
            self.assertLessEqual(store.current_bytes(), 260)
            self.assertLessEqual(hist_path.stat().st_size, 260)


class TestSettingsAndAppIcons(unittest.TestCase):
    def test_font_size_clamping_dark_theme_and_persistence(self) -> None:
        self.assertEqual(clamp_font_size(2), MIN_FONT_SIZE)
        self.assertEqual(clamp_font_size(200), MAX_FONT_SIZE)
        self.assertEqual(clamp_font_size("bad"), DEFAULT_FONT_SIZE)

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "settings.json"
            cfg_path.write_text("{corrupt", encoding="utf-8")
            store = SettingsStore(path=cfg_path)
            self.assertFalse(store.current.system_tray)
            self.assertTrue(store.current.dark_theme)
            self.assertEqual(store.current.font_size, DEFAULT_FONT_SIZE)

            updated = store.update(system_tray=True, font_size=99, history_limit_mb=120)
            self.assertTrue(updated.system_tray)
            self.assertEqual(updated.font_size, MAX_FONT_SIZE)
            self.assertEqual(updated.history_limit_mb, MAX_HISTORY_LIMIT_MB)
            self.assertTrue(updated.dark_theme)

            reloaded = SettingsStore(path=cfg_path)
            self.assertEqual(reloaded.current, updated)

    def test_app_icons_present(self) -> None:
        self.assertTrue(APP_ICON_PNG.is_file())
        self.assertTrue(APP_ICON_ICO.is_file())
        self.assertTrue(APP_ICON_ICNS.is_file())
        variants = list((ICONS_DIR / "variants").glob("*.svg"))
        self.assertEqual([v.name for v in variants], ["02-lipi-dual.svg"])
