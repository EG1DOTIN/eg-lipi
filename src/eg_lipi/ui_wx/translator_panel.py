"""wxPython panel for 100% offline text translation using installed language packs."""

from __future__ import annotations

import threading
import time
from typing import Callable

import wx

from eg_lipi.settings import clamp_font_size
from eg_lipi.translator import OfflineTranslatorManager, is_engine_available
from eg_lipi.ui_wx.pack_manager_panel import WxLanguagePackManagerPanel
from eg_lipi.ui_wx.styles import PRESERVE_THEME_NAME, ToastController


class WxOfflineTranslatorPanel(wx.Panel):
    """Offline translation workspace paired with WxLanguagePackManagerPanel."""

    def __init__(
        self,
        parent: wx.Window,
        copy_cb: Callable[[str], None],
        manager: OfflineTranslatorManager | None = None,
    ) -> None:
        super().__init__(parent)
        self._copy_cb = copy_cb
        self.manager = manager or OfflineTranslatorManager()
        self._lang_codes: list[str] = []
        self._translating = False

        root = wx.BoxSizer(wx.VERTICAL)

        self.engine_banner = wx.Panel(self, name=PRESERVE_THEME_NAME)
        self.engine_banner.SetBackgroundColour(wx.Colour(254, 243, 199))
        eb_sizer = wx.BoxSizer(wx.HORIZONTAL)
        eb_lbl = wx.StaticText(
            self.engine_banner,
            label="Offline translator engine (ctranslate2 + sentencepiece) not found in this build. "
            "Install dependencies or use the full portable release to enable offline translation.",
        )
        eb_lbl.SetForegroundColour(wx.Colour(146, 64, 14))
        eb_sizer.Add(eb_lbl, 1, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 8)
        self.engine_banner.SetSizer(eb_sizer)
        root.Add(self.engine_banner, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)

        top_bar = wx.BoxSizer(wx.HORIZONTAL)
        top_bar.Add(wx.StaticText(self, label="From:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        self.from_choice = wx.Choice(self)
        self.from_choice.Bind(wx.EVT_CHOICE, lambda _e: self._update_route_status())
        top_bar.Add(self.from_choice, 0, wx.RIGHT, 4)

        swap_btn = wx.Button(self, label="⇄", size=(36, -1))
        swap_btn.SetToolTip("Swap languages")
        swap_btn.Bind(wx.EVT_BUTTON, self._on_swap)
        top_bar.Add(swap_btn, 0, wx.RIGHT, 4)

        top_bar.Add(wx.StaticText(self, label="To:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        self.to_choice = wx.Choice(self)
        self.to_choice.Bind(wx.EVT_CHOICE, lambda _e: self._update_route_status())
        top_bar.Add(self.to_choice, 0, wx.RIGHT, 10)

        self.route_lbl = wx.StaticText(self, label="")
        top_bar.Add(self.route_lbl, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        self.translate_btn = wx.Button(self, label="Translate (Offline)")
        self.translate_btn.Bind(wx.EVT_BUTTON, self._on_translate)
        top_bar.Add(self.translate_btn, 0, wx.RIGHT, 8)

        self.copied_lbl = wx.StaticText(self, label="", name=PRESERVE_THEME_NAME)
        self.copied_lbl.SetForegroundColour(wx.Colour(74, 222, 128))
        self._toast = ToastController(self, self.copied_lbl)
        top_bar.Add(self.copied_lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        self.copy_btn = wx.Button(self, label="Copy Output")
        self.copy_btn.Bind(wx.EVT_BUTTON, self._on_copy_output)
        top_bar.Add(self.copy_btn, 0, wx.RIGHT, 6)

        clear_btn = wx.Button(self, label="Clear")
        clear_btn.Bind(wx.EVT_BUTTON, self._on_clear)
        top_bar.Add(clear_btn, 0)
        root.Add(top_bar, 0, wx.EXPAND | wx.ALL, 10)

        text_row = wx.BoxSizer(wx.HORIZONTAL)
        src_box = wx.StaticBoxSizer(wx.VERTICAL, self, "Source Text (Ctrl+Enter to translate)")
        self.src_ctrl = wx.TextCtrl(self, style=wx.TE_MULTILINE)
        self.src_ctrl.Bind(wx.EVT_KEY_DOWN, self._on_src_key_down)
        src_box.Add(self.src_ctrl, 1, wx.EXPAND | wx.ALL, 4)
        text_row.Add(src_box, 1, wx.EXPAND | wx.RIGHT, 8)

        dst_box = wx.StaticBoxSizer(wx.VERTICAL, self, "Translated Output (Offline)")
        self.dst_ctrl = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY)
        dst_box.Add(self.dst_ctrl, 1, wx.EXPAND | wx.ALL, 4)
        text_row.Add(dst_box, 1, wx.EXPAND)
        root.Add(text_row, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.pack_panel = WxLanguagePackManagerPanel(
            self, self.manager, self._sync_language_choices
        )
        root.Add(self.pack_panel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.SetSizer(root)
        self.refresh_state()

    def set_font_size(self, font_size: int) -> None:
        """Apply bounded font size to source and translated text areas."""
        size = clamp_font_size(font_size)
        for ctrl in (self.src_ctrl, self.dst_ctrl):
            f = ctrl.GetFont()
            f.SetPointSize(size)
            ctrl.SetFont(f)
        self.Layout()

    def refresh_state(self) -> None:
        self.engine_banner.Show(not is_engine_available())
        self.pack_panel.refresh()
        self.Layout()

    def _sync_language_choices(self) -> None:
        prev_from = self._selected_lang_code(self.from_choice)
        prev_to = self._selected_lang_code(self.to_choice)

        langs = self.manager.available_languages_map()
        self._lang_codes = list(langs.keys())
        self.from_choice.Clear()
        self.to_choice.Clear()
        for code, name in langs.items():
            label = f"{name} ({code})"
            self.from_choice.Append(label)
            self.to_choice.Append(label)

        if self._lang_codes:
            fi = self._lang_codes.index(prev_from) if prev_from in self._lang_codes else 0
            ti = (
                self._lang_codes.index(prev_to)
                if prev_to in self._lang_codes
                else (1 if len(self._lang_codes) > 1 else 0)
            )
            self.from_choice.SetSelection(fi)
            self.to_choice.SetSelection(ti)
        self._update_route_status()

    def _selected_lang_code(self, choice: wx.Choice) -> str | None:
        idx = choice.GetSelection()
        if 0 <= idx < len(self._lang_codes):
            return self._lang_codes[idx]
        return None

    def _update_route_status(self) -> None:
        from_code = self._selected_lang_code(self.from_choice)
        to_code = self._selected_lang_code(self.to_choice)
        if not from_code or not to_code:
            self.route_lbl.SetLabel("Download a language pack below")
            self.translate_btn.Enable(False)
            return
        if from_code == to_code:
            self.route_lbl.SetLabel("Select two different languages")
            self.translate_btn.Enable(False)
            return
        route = self.manager.find_translation_route(from_code, to_code)
        if route is None:
            self.route_lbl.SetLabel(f"No offline pack for {from_code} → {to_code}")
            self.translate_btn.Enable(False)
            return
        route_str = " → ".join([route[0].from_code] + [p.to_code for p in route])
        self.route_lbl.SetLabel(f"Offline ready ({route_str})")
        self.translate_btn.Enable(not self._translating and is_engine_available())

    def _on_src_key_down(self, event: wx.KeyEvent) -> None:
        if event.ControlDown() and event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.translate_btn.IsEnabled():
                self._on_translate(None)
            return
        event.Skip()

    def _on_swap(self, _event) -> None:
        fi = self.from_choice.GetSelection()
        ti = self.to_choice.GetSelection()
        if fi >= 0 and ti >= 0:
            self.from_choice.SetSelection(ti)
            self.to_choice.SetSelection(fi)
            dst_text = self.dst_ctrl.GetValue()
            if dst_text.strip():
                self.src_ctrl.ChangeValue(dst_text)
                self.dst_ctrl.ChangeValue("")
            self._update_route_status()

    def _on_clear(self, _event) -> None:
        self._toast.clear()
        self.src_ctrl.ChangeValue("")
        self.dst_ctrl.ChangeValue("")
        self._update_route_status()

    def _on_translate(self, _event) -> None:
        if self._translating:
            return
        from_code = self._selected_lang_code(self.from_choice)
        to_code = self._selected_lang_code(self.to_choice)
        if not from_code or not to_code:
            return
        text = self.src_ctrl.GetValue()
        if not text.strip():
            self.dst_ctrl.ChangeValue("")
            return

        self._translating = True
        self.translate_btn.Enable(False)
        self.route_lbl.SetLabel(f"Translating {from_code} → {to_code} offline...")

        started = time.perf_counter()

        def worker() -> None:
            out = ""
            err: str | None = None
            try:
                out = self.manager.translate(text, from_code, to_code)
            except Exception as exc:  # noqa: BLE001
                err = str(exc)
            elapsed = time.perf_counter() - started
            wx.CallAfter(self._finish_translate, out, err, elapsed)

        threading.Thread(target=worker, daemon=True).start()

    def _finish_translate(self, translated: str, error: str | None, elapsed: float = 0.0) -> None:
        if not self or self.IsBeingDeleted():
            return
        self._translating = False
        self._update_route_status()
        if error:
            wx.MessageBox(error, "Translation failed", wx.OK | wx.ICON_ERROR, self)
            return
        self.dst_ctrl.ChangeValue(translated)
        if elapsed > 0:
            self.route_lbl.SetLabel(f"{self.route_lbl.GetLabel()} • Done in {elapsed:.2f}s")

    def _on_copy_output(self, _event) -> None:
        text = self.dst_ctrl.GetValue()
        if text:
            self._copy_cb(text)
            self._toast.show("Copied ✓")
            self.Layout()

    def cleanup(self) -> None:
        self._toast.stop()
