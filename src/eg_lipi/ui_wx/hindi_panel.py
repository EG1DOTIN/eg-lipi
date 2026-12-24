"""wxPython panel for Offline Hindi Typing with Word Suggestions and Akshar Board."""

from __future__ import annotations

from typing import Callable

import wx

from eg_lipi.hindi_guide import (
    AKSHAR_TYPING_HINTS,
    HINDI_TYPING_GUIDE,
)
from eg_lipi.settings import DEFAULT_FONT_SIZE, clamp_font_size
from eg_lipi.transliterator import (
    HINDI_AKSHAR_BOARD,
    extract_word_at_caret,
    suggest_hindi_words,
    transliterate_to_hindi,
)
from eg_lipi.ui_wx.styles import PRESERVE_THEME_NAME, ToastController, apply_dark_theme

_MAX_SUGGESTIONS = 8


class WxHindiTypingPanel(wx.Panel):
    """Offline English-to-Hindi phonetic typing with word suggestions and Akshar board."""

    def __init__(self, parent: wx.Window, copy_cb: Callable[[str], None]) -> None:
        super().__init__(parent)
        self._copy_cb = copy_cb
        self._word_overrides: dict[str, str] = {}
        self._akshar_buttons: list[wx.Button] = []
        self._suggestion_buttons: list[wx.Button] = []
        self._current_token = ""
        self._current_candidates: list[str] = []
        self._font_size = DEFAULT_FONT_SIZE
        self._output_edited_manually = False

        root = wx.BoxSizer(wx.VERTICAL)

        ctrl = wx.BoxSizer(wx.HORIZONTAL)
        self.danda_check = wx.CheckBox(self, label="Period (.) → ।")
        self.danda_check.SetValue(True)
        self.danda_check.Bind(wx.EVT_CHECKBOX, lambda _e: self._update_output())
        ctrl.Add(self.danda_check, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

        self.digits_check = wx.CheckBox(self, label="Digits (0-9 → ०-९)")
        self.digits_check.SetValue(False)
        self.digits_check.Bind(wx.EVT_CHECKBOX, lambda _e: self._update_output())
        ctrl.Add(self.digits_check, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

        self.board_toggle = wx.ToggleButton(self, label="अ Hide Akshar Board")
        self.board_toggle.SetValue(True)
        self.board_toggle.Bind(wx.EVT_TOGGLEBUTTON, self._on_toggle_board)
        ctrl.Add(self.board_toggle, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        help_btn = wx.Button(self, label="? Typing Help")
        help_btn.SetToolTip("Open Roman-to-Hindi typing cheat sheet")
        help_btn.Bind(wx.EVT_BUTTON, self._on_open_help)
        ctrl.Add(help_btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

        ctrl.AddStretchSpacer(1)

        self.copied_lbl = wx.StaticText(self, label="", name=PRESERVE_THEME_NAME)
        self.copied_lbl.SetForegroundColour(wx.Colour(74, 222, 128))
        self._toast = ToastController(self, self.copied_lbl)
        ctrl.Add(self.copied_lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        self.copy_btn = wx.Button(self, label="Copy Hindi")
        self.copy_btn.Bind(wx.EVT_BUTTON, self._on_copy)
        ctrl.Add(self.copy_btn, 0, wx.RIGHT, 6)

        clear_btn = wx.Button(self, label="Clear")
        clear_btn.Bind(wx.EVT_BUTTON, self._on_clear)
        ctrl.Add(clear_btn, 0)
        root.Add(ctrl, 0, wx.EXPAND | wx.ALL, 10)

        self._sug_box = wx.StaticBoxSizer(
            wx.HORIZONTAL,
            self,
            f"Word Suggestions (click or Alt+1..{_MAX_SUGGESTIONS} to replace current word)",
        )
        self.sug_panel = wx.Panel(self)
        self.sug_sizer = wx.WrapSizer(wx.HORIZONTAL)
        for idx in range(_MAX_SUGGESTIONS):
            btn = wx.Button(self.sug_panel, label="")
            btn.Bind(wx.EVT_BUTTON, lambda _e, i=idx: self._on_suggestion_clicked(i))
            btn.Hide()
            self.sug_sizer.Add(btn, 0, wx.ALL, 2)
            self._suggestion_buttons.append(btn)
        self.sug_panel.SetSizer(self.sug_sizer)
        self._sug_box.Add(self.sug_panel, 1, wx.EXPAND | wx.ALL, 2)
        root.Add(self._sug_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE | wx.SP_3DSASH)
        self.splitter.SetMinimumPaneSize(110)
        self.splitter.SetSashGravity(0.75)

        self._text_pane = wx.Panel(self.splitter)
        text_row = wx.BoxSizer(wx.HORIZONTAL)
        in_box = wx.StaticBoxSizer(wx.VERTICAL, self._text_pane, "Type in English (Romanized Hindi)")
        self.input_ctrl = wx.TextCtrl(self._text_pane, style=wx.TE_MULTILINE)
        self.input_ctrl.SetHint("Type Hinglish here (e.g. namaste)...")
        self.input_ctrl.Bind(wx.EVT_TEXT, lambda _e: self._update_output())
        self.input_ctrl.Bind(wx.EVT_KEY_DOWN, self._on_input_key_down)
        self.input_ctrl.Bind(wx.EVT_KEY_UP, self._on_caret_moved)
        self.input_ctrl.Bind(wx.EVT_LEFT_UP, self._on_caret_moved)
        in_box.Add(self.input_ctrl, 1, wx.EXPAND | wx.ALL, 4)
        text_row.Add(in_box, 1, wx.EXPAND | wx.RIGHT, 8)

        out_box = wx.StaticBoxSizer(wx.VERTICAL, self._text_pane, "Hindi Output (Editable — 100% Offline)")
        self.output_ctrl = wx.TextCtrl(self._text_pane, style=wx.TE_MULTILINE)
        font = self.output_ctrl.GetFont()
        font.SetPointSize(14)
        self.output_ctrl.SetFont(font)
        out_box.Add(self.output_ctrl, 1, wx.EXPAND | wx.ALL, 4)
        text_row.Add(out_box, 1, wx.EXPAND)
        self._text_pane.SetSizer(text_row)

        self._board_pane = wx.Panel(self.splitter)
        board_sizer = wx.BoxSizer(wx.VERTICAL)
        board_box = wx.StaticBoxSizer(
            wx.VERTICAL,
            self._board_pane,
            "Hindi Akshar Board (drag divider above to resize)",
        )
        self.board_notebook = wx.Notebook(self._board_pane)
        akshar_font = self.GetFont()
        akshar_font.SetPointSize(13)

        for group_name, chars in HINDI_AKSHAR_BOARD:
            page = wx.ScrolledWindow(self.board_notebook)
            page.SetScrollRate(0, 12)
            wrap = wx.WrapSizer(wx.HORIZONTAL)
            for ch in chars:
                btn = wx.Button(page, label=ch, size=(42, 34))
                btn.SetFont(akshar_font)
                hint = AKSHAR_TYPING_HINTS.get(ch)
                btn.SetToolTip(f"Insert '{ch}' — type: {hint}" if hint else f"Insert '{ch}'")
                btn.Bind(wx.EVT_BUTTON, lambda _e, c=ch: self._insert_akshar(c))
                wrap.Add(btn, 0, wx.ALL, 2)
                self._akshar_buttons.append(btn)
            page.SetSizer(wrap)
            self.board_notebook.AddPage(page, group_name.replace("&", "&&"))

        # Add built-in Roman-to-Hindi quick typing guide right inside the Akshar Board.
        guide_page = self._build_guide_scroller(self.board_notebook, font_size=10)
        self.board_notebook.AddPage(guide_page, "Typing Guide (?)")

        self.board_notebook.SetMinSize((-1, 100))
        board_box.Add(self.board_notebook, 1, wx.EXPAND | wx.ALL, 4)
        board_sizer.Add(board_box, 1, wx.EXPAND)
        self._board_pane.SetSizer(board_sizer)

        self.splitter.SplitHorizontally(self._text_pane, self._board_pane, -170)
        root.Add(self.splitter, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.SetSizer(root)
        self._refresh_suggestions("")

    def _active_caret_word(self) -> str:
        raw = self.input_ctrl.GetValue()
        return extract_word_at_caret(raw, self.input_ctrl.GetInsertionPoint())

    def _on_caret_moved(self, event: wx.Event) -> None:
        event.Skip()
        if self and not self.IsBeingDeleted():
            token = self._active_caret_word()
            if token != self._current_token:
                self._refresh_suggestions(token)

    def _update_output(self) -> None:
        if self._output_edited_manually:
            self._output_edited_manually = False
            self._toast.show("Akshar edit replaced", duration_ms=2200)
        raw = self.input_ctrl.GetValue()
        converted = transliterate_to_hindi(
            raw,
            convert_digits=self.digits_check.GetValue(),
            danda_period=self.danda_check.GetValue(),
            word_overrides=self._word_overrides,
        )
        self.output_ctrl.ChangeValue(converted)
        self._refresh_suggestions(self._active_caret_word())

    def _on_suggestion_clicked(self, idx: int) -> None:
        if 0 <= idx < len(self._current_candidates) and self._current_token:
            caret = self.input_ctrl.GetInsertionPoint()
            self._apply_suggestion(self._current_token, self._current_candidates[idx])
            self.input_ctrl.SetFocus()
            self.input_ctrl.SetInsertionPoint(min(caret, len(self.input_ctrl.GetValue())))

    def _refresh_suggestions(self, token: str) -> None:
        self._current_token = token
        candidates = suggest_hindi_words(token, limit=_MAX_SUGGESTIONS) if token else []
        self._current_candidates = candidates
        box_title = (
            f"Word Suggestions for '{token}' (click or Alt+1..{_MAX_SUGGESTIONS})"
            if token
            else f"Word Suggestions (click or Alt+1..{_MAX_SUGGESTIONS} to replace current word)"
        )
        self._sug_box.GetStaticBox().SetLabel(box_title)
        self.sug_panel.Freeze()
        try:
            sug_font = self.GetFont()
            sug_font.SetPointSize(max(10, self._font_size - 2))
            for idx, btn in enumerate(self._suggestion_buttons):
                if idx < len(candidates):
                    cand = candidates[idx]
                    btn.SetLabel(f"{idx + 1}. {cand}")
                    btn.SetFont(sug_font)
                    btn.SetToolTip(f"Replace '{token}' with '{cand}' (Alt+{idx + 1})")
                    btn.Show(True)
                else:
                    btn.Hide()
        finally:
            self.sug_panel.Layout()
            self.sug_panel.Thaw()
            self.Layout()

    def _on_input_key_down(self, event: wx.KeyEvent) -> None:
        """Accept ranked suggestion 1..8 cleanly via Alt+1..Alt+8 while typing."""
        if event.AltDown() and not event.ControlDown():
            code = event.GetKeyCode()
            if ord("1") <= code <= ord(str(_MAX_SUGGESTIONS)):
                idx = code - ord("1")
                if 0 <= idx < len(self._current_candidates) and self._current_token:
                    self._apply_suggestion(self._current_token, self._current_candidates[idx])
                    return
        event.Skip()

    def _build_guide_scroller(self, parent: wx.Window, *, font_size: int = 11) -> wx.ScrolledWindow:
        """Build a clean, aligned two-column Roman-to-Hindi guide with crisp native Hindi glyphs."""
        scroller = wx.ScrolledWindow(parent, style=wx.VSCROLL | wx.HSCROLL)
        scroller.SetScrollRate(0, 16)
        outer = wx.BoxSizer(wx.VERTICAL)

        hdr_font = self.GetFont()
        hdr_font.SetPointSize(font_size + 1)
        hdr_font.SetWeight(wx.FONTWEIGHT_BOLD)
        body_font = self.GetFont()
        body_font.SetPointSize(font_size)
        key_font = self.GetFont()
        key_font.SetPointSize(font_size)
        key_font.SetWeight(wx.FONTWEIGHT_BOLD)

        for section_title, items in HINDI_TYPING_GUIDE:
            hdr = wx.StaticText(scroller, label=section_title)
            hdr.SetFont(hdr_font)
            outer.Add(hdr, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)

            grid = wx.FlexGridSizer(cols=2, vgap=5, hgap=24)
            grid.AddGrowableCol(1, 1)
            for key, example in items:
                k_lbl = wx.StaticText(scroller, label=f"• {key}")
                k_lbl.SetFont(key_font)
                e_lbl = wx.StaticText(scroller, label=example)
                e_lbl.SetFont(body_font)
                grid.Add(k_lbl, 0, wx.ALIGN_CENTER_VERTICAL)
                grid.Add(e_lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.EXPAND)
            outer.Add(grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 14)

            outer.Add(wx.StaticLine(scroller), 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)

        scroller.SetSizer(outer)
        scroller.FitInside()
        return scroller

    def _on_open_help(self, _event) -> None:
        display_rect = wx.Display(wx.Display.GetFromWindow(self)).GetClientArea()
        width = min(860, max(680, display_rect.GetWidth() - 120))
        height = min(720, max(540, display_rect.GetHeight() - 100))
        dlg_style = wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX
        with wx.Dialog(
            self,
            title="Hindi Typing Guide (100% Offline)",
            size=(width, height),
            style=dlg_style,
        ) as dlg:
            dlg.SetMinSize((620, 440))
            sizer = wx.BoxSizer(wx.VERTICAL)
            scroller = self._build_guide_scroller(dlg, font_size=11)
            sizer.Add(scroller, 1, wx.EXPAND | wx.ALL, 8)
            close_btn = wx.Button(dlg, wx.ID_CLOSE, label="Close")
            close_btn.Bind(wx.EVT_BUTTON, lambda _e: dlg.EndModal(wx.ID_CLOSE))
            sizer.Add(close_btn, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 12)
            dlg.SetSizer(sizer)
            apply_dark_theme(dlg)
            scroller.Scroll(0, 0)
            dlg.CentreOnParent()
            dlg.ShowModal()

    def _apply_suggestion(self, roman_word: str, hindi_word: str) -> None:
        if not roman_word:
            return
        self._word_overrides[roman_word.lower()] = hindi_word
        self._update_output()

    def _insert_akshar(self, char: str) -> None:
        pos = self.output_ctrl.GetInsertionPoint()
        cur = self.output_ctrl.GetValue()
        self.output_ctrl.ChangeValue(cur[:pos] + char + cur[pos:])
        self.output_ctrl.SetInsertionPoint(pos + len(char))
        self._output_edited_manually = True
        self.output_ctrl.SetFocus()

    def _on_toggle_board(self, _event) -> None:
        show = self.board_toggle.GetValue()
        if show and not self.splitter.IsSplit():
            self._board_pane.Show(True)
            self.splitter.SplitHorizontally(self._text_pane, self._board_pane, -170)
        elif not show and self.splitter.IsSplit():
            self.splitter.Unsplit(self._board_pane)
        self.board_toggle.SetLabel("अ Hide Akshar Board" if show else "अ Show Akshar Board")
        self.Layout()

    def set_font_size(self, font_size: int) -> None:
        """Apply bounded font size to Roman input, Hindi output, suggestions, and Akshar buttons."""
        size = clamp_font_size(font_size)
        self._font_size = size
        for ctrl in (self.input_ctrl, self.output_ctrl):
            f = ctrl.GetFont()
            f.SetPointSize(size)
            ctrl.SetFont(f)
        btn_font = self.GetFont()
        btn_font.SetPointSize(max(10, size - 2))
        for btn in (*self._akshar_buttons, *self._suggestion_buttons):
            btn.SetFont(btn_font)
        self.Layout()

    def get_output_text(self) -> str:
        return self.output_ctrl.GetValue()

    def _on_copy(self, _event) -> None:
        out = self.get_output_text()
        if out:
            self._copy_cb(out)
            self._toast.show("Copied ✓")
            self.Layout()

    def _on_clear(self, _event) -> None:
        self._word_overrides.clear()
        self._output_edited_manually = False
        self._toast.clear()
        self.input_ctrl.SetValue("")
        self.output_ctrl.ChangeValue("")
        self._refresh_suggestions("")

    def cleanup(self) -> None:
        self._toast.stop()
