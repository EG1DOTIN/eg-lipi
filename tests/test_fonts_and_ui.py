"""Tests for launcher routing, font management, and unified wxPython UI."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_DIR / "src"
sys.path.insert(0, str(PROJECT_DIR))
sys.path.insert(0, str(SRC_DIR))

import main as launcher  # noqa: E402
from eg_lipi import __version__  # noqa: E402
from eg_lipi.font_manager import (  # noqa: E402
    detect_emoji_fonts,
    install_user_emoji_font,
    is_emoji_font_match,
    parse_fc_list_output,
)
from eg_lipi.history_store import RotatingHistoryStore  # noqa: E402
from eg_lipi.paths import get_user_fonts_dir  # noqa: E402
from eg_lipi.settings import MAX_FONT_SIZE, MIN_FONT_SIZE, SettingsStore  # noqa: E402

HAS_WX = importlib.util.find_spec("wx") is not None
HAS_DISPLAY = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


class TestBackendSelectionAndFonts(unittest.TestCase):
    def test_linux_reexec_when_wx_missing_in_venv(self) -> None:
        with (
            mock.patch.object(sys, "platform", "linux"),
            mock.patch.object(launcher, "_has_module", return_value=False),
            mock.patch.object(launcher, "_find_system_python", return_value="/usr/bin/python3"),
            mock.patch("os.execv", side_effect=RuntimeError("reexec")) as mock_execv,
        ):
            with self.assertRaisesRegex(RuntimeError, "reexec"):
                launcher.main(["--portable"])
            mock_execv.assert_called_once()
            self.assertEqual(mock_execv.call_args.args[0], "/usr/bin/python3")

    def test_user_fonts_dir_per_platform(self) -> None:
        self.assertTrue(get_user_fonts_dir("darwin").as_posix().endswith("Library/Fonts"))
        self.assertTrue(
            get_user_fonts_dir("win32").as_posix().endswith("Microsoft/Windows/Fonts")
        )
        self.assertTrue(get_user_fonts_dir("linux").as_posix().endswith("fonts"))

    def test_parse_fc_list_output_and_invalid_font_files(self) -> None:
        sample = (
            "invalid line without pipe\n"
            "DejaVu Sans|/fonts/DejaVuSans.ttf\n"
            "Noto Color Emoji,Emoji|/fonts/NotoColorEmoji.ttf\n"
            "Twemoji|/user/fonts/Twemoji.ttf\n"
            "Noto Color Emoji|/fonts/NotoColorEmoji.ttf\n"
        )
        parsed = parse_fc_list_output(sample)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].family, "Noto Color Emoji")
        self.assertEqual(parsed[1].family, "Twemoji")
        self.assertFalse(is_emoji_font_match("DejaVu Sans", "/fonts/DejaVuSans.ttf"))

        with self.assertRaises(FileNotFoundError):
            install_user_emoji_font(local_file=Path("/nonexistent/font.ttf"))

        with tempfile.TemporaryDirectory() as tmp:
            bad_ext = Path(tmp) / "not_a_font.exe"
            bad_ext.write_bytes(b"MZ")
            with self.assertRaises(ValueError):
                install_user_emoji_font(local_file=bad_ext, fonts_dir=Path(tmp) / "fonts")

    def test_detect_and_install_user_font(self) -> None:
        self.assertFalse(detect_emoji_fonts(simulate_missing=True).installed)
        self.assertTrue(detect_emoji_fonts(simulate_missing=False).installed)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_ttf = tmp_path / "FakeEmoji.ttf"
            fake_ttf.write_bytes(b"TTF-DATA")
            fonts_dir = tmp_path / "fonts"
            fc_file = tmp_path / "fontconfig" / "01-eg-lipi.conf"

            with (
                mock.patch("eg_lipi.font_installer.get_user_fontconfig_file", return_value=fc_file),
                mock.patch("eg_lipi.font_installer.refresh_font_cache") as mock_cache,
            ):
                dest = install_user_emoji_font(local_file=fake_ttf, fonts_dir=fonts_dir)
                self.assertEqual(dest, fonts_dir.resolve() / "FakeEmoji.ttf")
                self.assertTrue(dest.exists())
                if sys.platform.startswith("linux"):
                    self.assertTrue(fc_file.exists())
                mock_cache.assert_called_once_with(fonts_dir.resolve())


@unittest.skipUnless(HAS_WX and HAS_DISPLAY, "wxPython or GUI display unavailable")
class TestWxWindow(unittest.TestCase):
    def test_wx_window_modes_hindi_pahaad_akshar_tray_history_and_about(self) -> None:
        import wx
        from eg_lipi.ui_wx import WxEmojiPickerFrame
        from eg_lipi.ui_wx.history_dialog import WxHistoryDialog

        app = wx.App(False)
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(os.environ, {"EG_LIPI_DATA_DIR": tmp}),
        ):
            settings = SettingsStore(Path(tmp) / "settings.json")
            history = RotatingHistoryStore(Path(tmp) / "history.jsonl", limit_mb=1)
            frame = WxEmojiPickerFrame(
                simulate_no_font=True,
                settings_store=settings,
                history_store=history,
            )
            try:
                self.assertIn("File", frame._menus)
                self.assertIn("Settings", frame._menus)
                self.assertTrue(frame.font_banner.IsShown())
                self.assertEqual(frame.set_font_size(99), MAX_FONT_SIZE)
                self.assertEqual(frame.set_font_size(2), MIN_FONT_SIZE)

                # Verify EmojiGridCanvas keyboard navigation + Enter copy
                self.assertTrue(frame.picker_panel.grid_canvas.move_selection(wx.WXK_RIGHT))
                first_selected = frame.picker_panel._selected_entry
                self.assertIsNotNone(first_selected)
                self.assertTrue(frame.picker_panel.grid_canvas.move_selection(wx.WXK_RETURN))
                self.assertIn("Copied", frame.picker_panel.copied_lbl.GetLabel())

                frame._set_mode("symbol")
                self.assertIn("Math & Logic", frame.picker_panel._category_buttons)
                self.assertGreater(len(frame.picker_panel._rendered_entries), 0)

                frame._set_mode("hindi")
                self.assertFalse(hasattr(frame.hindi_panel, "_sug_placeholder"))
                self.assertEqual(
                    frame.hindi_panel.input_ctrl.GetHint(),
                    "Type Hinglish here (e.g. namaste)...",
                )
                pooled_ids = [btn.GetId() for btn in frame.hindi_panel._suggestion_buttons]
                self.assertEqual(len(pooled_ids), 8)
                self.assertEqual(frame.hindi_panel.board_notebook.GetPageCount(), 5)
                frame.hindi_panel.input_ctrl.SetValue("main doctor hoon")
                frame.hindi_panel.input_ctrl.SetInsertionPoint(8)
                frame.hindi_panel._refresh_suggestions(frame.hindi_panel._active_caret_word())
                self.assertEqual(frame.hindi_panel._current_token, "doctor")
                self.assertIn("doctor", frame.hindi_panel._sug_box.GetStaticBox().GetLabel())
                self.assertEqual(frame.hindi_panel._current_candidates[0], "डॉक्टर")

                frame.hindi_panel.input_ctrl.SetValue("pahaad")
                frame.hindi_panel.input_ctrl.SetInsertionPoint(len("pahaad"))
                frame.hindi_panel._update_output()
                self.assertEqual(frame.hindi_panel.get_output_text(), "पहाड़")
                self.assertEqual(
                    [btn.GetId() for btn in frame.hindi_panel._suggestion_buttons],
                    pooled_ids,
                )
                self.assertTrue(frame.hindi_panel.splitter.IsSplit())
                frame.hindi_panel._insert_akshar("।")
                self.assertIn("।", frame.hindi_panel.get_output_text())
                frame.hindi_panel._update_output()
                self.assertIn("Akshar", frame.hindi_panel.copied_lbl.GetLabel())
                frame.set_font_size(20)
                self.assertEqual(frame.hindi_panel._font_size, 20)
                frame.hindi_panel._on_copy(None)
                self.assertEqual(frame.hindi_panel.copied_lbl.GetLabel(), "Copied ✓")

                frame._set_mode("translate")
                self.assertTrue(frame.translator_panel.IsShown())
                # Verify language selection survives refresh_state() across tab switches.
                with mock.patch.object(
                    frame.translator_panel.manager,
                    "available_languages_map",
                    return_value={"en": "English", "hi": "Hindi", "es": "Spanish"},
                ):
                    frame.translator_panel._sync_language_choices()
                    frame.translator_panel.from_choice.SetSelection(2)
                    frame.translator_panel.to_choice.SetSelection(1)
                    frame.translator_panel._sync_language_choices()
                    self.assertEqual(frame.translator_panel.from_choice.GetSelection(), 2)
                    self.assertEqual(frame.translator_panel.to_choice.GetSelection(), 1)
                frame.translator_panel.dst_ctrl.ChangeValue("नमस्ते")
                frame.translator_panel._on_copy_output(None)
                self.assertEqual(frame.translator_panel.copied_lbl.GetLabel(), "Copied ✓")

                # Verify font dialog background callbacks tolerate destroyed dialog safely.
                from eg_lipi.ui_wx.font_dialog import WxFontInstallerDialog

                fdlg = WxFontInstallerDialog(frame, frame._font_status, lambda _s: None)
                fdlg.Destroy()
                with mock.patch("wx.MessageBox", side_effect=AssertionError("Unexpected modal dialog")):
                    fdlg._update_progress("late update")
                    fdlg._finish_task(None)

                # Verify CLI flag handling directly on ui_wx entry point
                from eg_lipi.ui_wx.main_window import main as wx_main

                self.assertEqual(wx_main(["--version"]), 0)

                # Verify rotating history & dialog preserve original entry kind
                self.assertEqual(history.count(), 3)
                history.clear()
                history.record("नमस्ते", kind="hindi")
                history.record("😀", kind="emoji")
                captured_kinds: list[tuple[str, str]] = []
                with WxHistoryDialog(
                    frame,
                    history,
                    lambda txt, kind: captured_kinds.append((txt, kind)),
                ) as hdlg:
                    self.assertEqual(hdlg.listbox.GetCount(), 2)
                    hdlg.filter_ctrl.SetValue("नमस्ते")
                    hdlg._populate()
                    self.assertEqual(hdlg.listbox.GetCount(), 1)
                    hdlg.listbox.SetSelection(0)
                    hdlg._on_copy_selected(None)
                    self.assertEqual(captured_kinds, [("नमस्ते", "hindi")])
                    hdlg._on_clear(None)
                    self.assertEqual(history.count(), 0)
                    self.assertEqual(hdlg.listbox.GetCount(), 0)

                # Verify system tray hides window on close when tray is available,
                # and refuses to hide (no trap) when no tray is available (e.g. headless xvfb).
                frame.Show()
                frame.tray_menu_item.Check(True)
                frame._on_toggle_system_tray(None)
                self.assertTrue(settings.current.system_tray)
                self.assertIsNotNone(frame._tray_icon)

                with mock.patch.object(frame._tray_icon, "is_available", return_value=True):
                    close_evt = wx.CloseEvent(wx.wxEVT_CLOSE_WINDOW)
                    close_evt.SetCanVeto(True)
                    frame._on_close(close_evt)
                    self.assertTrue(close_evt.GetVeto())
                    self.assertFalse(frame.IsShown())

                frame._toggle_window_visibility()
                self.assertTrue(frame.IsShown())

                # When no tray is available (e.g. headless xvfb), close must NOT veto.
                with mock.patch.object(frame._tray_icon, "is_available", return_value=False):
                    no_tray_evt = wx.CloseEvent(wx.wxEVT_CLOSE_WINDOW)
                    no_tray_evt.SetCanVeto(True)
                    frame._on_close(no_tray_evt)
                    self.assertFalse(no_tray_evt.GetVeto())
                    self.assertTrue(frame.IsShown())

                frame.tray_menu_item.Check(False)
                frame._on_toggle_system_tray(None)

                about_info = frame.build_about_info()
                if hasattr(about_info, "GetVersion"):
                    self.assertEqual(about_info.GetVersion(), __version__)
                    self.assertEqual(about_info.GetWebSiteURL(), "https://eg1.in")
                    self.assertTrue(about_info.HasIcon())
                    self.assertTrue(about_info.GetIcon().IsOk())
                else:
                    self.assertEqual(about_info["version"], __version__)
                    self.assertEqual(about_info["website"], "https://eg1.in")
            finally:
                frame._force_exit = True
                frame.Destroy()
                app.Destroy()
