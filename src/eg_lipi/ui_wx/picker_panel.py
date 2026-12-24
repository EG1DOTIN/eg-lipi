"""wxPython virtualized emoji and special-character picker grid panel."""

from __future__ import annotations

import math
import sys
from typing import Callable

import wx

from eg_lipi.emoji_data import CharEntry, format_codepoints
from eg_lipi.picker_service import PickerService
from eg_lipi.settings import DEFAULT_FONT_SIZE, clamp_font_size
from eg_lipi.ui_wx.styles import DARK_BG, DARK_FG, PRESERVE_THEME_NAME

_HOVER_BG = wx.Colour(30, 58, 138)
_SELECT_BG = wx.Colour(29, 78, 216)
_SELECT_BORDER = wx.Colour(96, 165, 250)


class EmojiGridCanvas(wx.ScrolledWindow):
    """High-speed virtualized canvas drawing only visible emoji/symbol cells."""

    def __init__(
        self,
        parent: wx.Window,
        on_select: Callable[[CharEntry], None],
        on_activate: Callable[[CharEntry], None] | None = None,
    ) -> None:
        super().__init__(parent, style=wx.VSCROLL | wx.WANTS_CHARS)
        self._on_select = on_select
        self._on_activate = on_activate or on_select
        self._entries: list[CharEntry] = []
        self._selected_char: str | None = None
        self._selected_idx: int = -1
        self._hover_idx: int = -1
        self._font_size = DEFAULT_FONT_SIZE
        self._active_mode = "emoji"
        self._cell_size = 48
        self._cols = 1
        self._padding = 8
        self._cell_font = self._build_font()

        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetBackgroundColour(DARK_BG)
        self.SetScrollRate(0, self._cell_size)

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_SIZE, self._on_resize)
        self.Bind(wx.EVT_MOTION, self._on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_left_down)
        self.Bind(wx.EVT_KEY_DOWN, self._on_key_down)

    def _build_font(self) -> wx.Font:
        f = self.GetFont()
        f.SetPointSize(self._font_size + 2)
        if self._active_mode == "emoji":
            if sys.platform == "darwin":
                f.SetFaceName("Apple Color Emoji")
            elif sys.platform == "win32":
                f.SetFaceName("Segoe UI Emoji")
        return f

    def set_appearance(self, mode: str, font_size: int) -> None:
        self._active_mode = mode
        self._font_size = clamp_font_size(font_size)
        self._cell_size = max(40, self._font_size + 32)
        self._cell_font = self._build_font()
        self.SetScrollRate(0, self._cell_size)
        self._recalculate_virtual_size()
        self.Refresh(False)

    def set_entries(self, entries: list[CharEntry], selected_char: str | None = None) -> None:
        self._entries = entries
        self._selected_char = selected_char
        self._selected_idx = next(
            (i for i, e in enumerate(entries) if selected_char is not None and e.char == selected_char),
            -1,
        )
        self._hover_idx = -1
        self.SetToolTip(None)
        self.Scroll(0, 0)
        self._recalculate_virtual_size()
        self.Refresh(False)

    def set_selected_char(self, char: str | None) -> None:
        self._selected_char = char
        self._selected_idx = next(
            (i for i, e in enumerate(self._entries) if char is not None and e.char == char),
            -1,
        )
        self.Refresh(False)

    def _ensure_visible(self, idx: int) -> None:
        """Scroll vertically if needed so cell `idx` stays inside the visible viewport."""
        if not (0 <= idx < len(self._entries)) or self._cols <= 0:
            return
        row = idx // self._cols
        _, first_y = self.CalcUnscrolledPosition(0, 0)
        client_h = max(self._cell_size, self.GetClientSize().GetHeight())
        cell_top = self._padding + row * self._cell_size
        cell_bottom = cell_top + self._cell_size
        if cell_top < first_y:
            self.Scroll(0, max(0, (cell_top - self._padding) // self._cell_size))
        elif cell_bottom > first_y + client_h:
            target_y = cell_bottom - client_h + self._padding
            self.Scroll(0, max(0, math.ceil(target_y / self._cell_size)))

    def move_selection(self, key_code: int) -> bool:
        """Handle arrow, Home, End, and activation keys for keyboard grid navigation."""
        total = len(self._entries)
        if total == 0:
            return False

        if key_code in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_SPACE):
            idx = self._selected_idx if 0 <= self._selected_idx < total else 0
            self._selected_idx = idx
            self._selected_char = self._entries[idx].char
            self._on_activate(self._entries[idx])
            return True

        cur = self._selected_idx
        cols = max(1, self._cols)
        if key_code == wx.WXK_RIGHT:
            nxt = 0 if cur < 0 else min(total - 1, cur + 1)
        elif key_code == wx.WXK_LEFT:
            nxt = 0 if cur < 0 else max(0, cur - 1)
        elif key_code == wx.WXK_DOWN:
            nxt = 0 if cur < 0 else min(total - 1, cur + cols)
        elif key_code == wx.WXK_UP:
            nxt = 0 if cur < 0 else max(0, cur - cols)
        elif key_code == wx.WXK_HOME:
            nxt = 0
        elif key_code == wx.WXK_END:
            nxt = total - 1
        else:
            return False

        self._selected_idx = nxt
        entry = self._entries[nxt]
        self._selected_char = entry.char
        self._ensure_visible(nxt)
        self._on_select(entry)
        self.Refresh(False)
        return True

    def _on_key_down(self, event: wx.KeyEvent) -> None:
        if not self.move_selection(event.GetKeyCode()):
            event.Skip()

    def _recalculate_virtual_size(self) -> None:
        width = max(120, self.GetClientSize().GetWidth())
        usable = max(self._cell_size, width - 2 * self._padding)
        self._cols = max(1, usable // self._cell_size)
        rows = math.ceil(len(self._entries) / self._cols) if self._entries else 1
        self.SetVirtualSize((width, rows * self._cell_size + 2 * self._padding))

    def _index_at_point(self, pt: wx.Point) -> int:
        ux, uy = self.CalcUnscrolledPosition(pt.x, pt.y)
        col = (ux - self._padding) // self._cell_size
        row = (uy - self._padding) // self._cell_size
        if col < 0 or row < 0 or col >= self._cols:
            return -1
        idx = row * self._cols + col
        return idx if 0 <= idx < len(self._entries) else -1

    def _on_resize(self, event: wx.SizeEvent) -> None:
        self._recalculate_virtual_size()
        self.Refresh(False)
        event.Skip()

    def _cell_screen_rect(self, idx: int) -> wx.Rect | None:
        if not (0 <= idx < len(self._entries)) or self._cols <= 0:
            return None
        row, col = divmod(idx, self._cols)
        ux = self._padding + col * self._cell_size
        uy = self._padding + row * self._cell_size
        sx, sy = self.CalcScrolledPosition(ux, uy)
        return wx.Rect(sx, sy, self._cell_size, self._cell_size)

    def _refresh_cell(self, idx: int) -> None:
        rect = self._cell_screen_rect(idx)
        if rect is not None:
            self.RefreshRect(rect, False)

    def _on_motion(self, event: wx.MouseEvent) -> None:
        idx = self._index_at_point(event.GetPosition())
        if idx != self._hover_idx:
            old_idx = self._hover_idx
            self._hover_idx = idx
            if 0 <= idx < len(self._entries):
                ent = self._entries[idx]
                self.SetToolTip(f"{ent.name} ({ent.codepoints})")
            else:
                self.SetToolTip(None)
            self._refresh_cell(old_idx)
            self._refresh_cell(idx)

    def _on_leave(self, _event: wx.MouseEvent) -> None:
        if self._hover_idx != -1:
            old_idx = self._hover_idx
            self._hover_idx = -1
            self.SetToolTip(None)
            self._refresh_cell(old_idx)

    def _on_left_down(self, event: wx.MouseEvent) -> None:
        self.SetFocus()
        idx = self._index_at_point(event.GetPosition())
        if 0 <= idx < len(self._entries):
            self._selected_idx = idx
            self._on_activate(self._entries[idx])

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(DARK_BG))
        dc.Clear()

        if not self._entries:
            dc.SetTextForeground(wx.Colour(148, 163, 184))
            dc.DrawText("No items to display.", 24, 24)
            return

        self.DoPrepareDC(dc)
        _, y_start = self.CalcUnscrolledPosition(0, 0)
        client_h = self.GetClientSize().GetHeight()
        first_row = max(0, (y_start - self._padding) // self._cell_size)
        last_row = max(first_row, (y_start + client_h - self._padding) // self._cell_size + 1)

        start_idx = first_row * self._cols
        end_idx = min(len(self._entries), last_row * self._cols)

        dc.SetFont(self._cell_font)
        dc.SetTextForeground(DARK_FG)

        for idx in range(start_idx, end_idx):
            entry = self._entries[idx]
            row, col = divmod(idx, self._cols)
            x = self._padding + col * self._cell_size
            y = self._padding + row * self._cell_size
            cell_rect = wx.Rect(x + 2, y + 2, self._cell_size - 4, self._cell_size - 4)

            is_sel = self._selected_char == entry.char
            is_hov = self._hover_idx == idx
            if is_sel:
                dc.SetBrush(wx.Brush(_SELECT_BG))
                dc.SetPen(wx.Pen(_SELECT_BORDER, 1))
                dc.DrawRoundedRectangle(cell_rect, 6)
            elif is_hov:
                dc.SetBrush(wx.Brush(_HOVER_BG))
                dc.SetPen(wx.TRANSPARENT_PEN)
                dc.DrawRoundedRectangle(cell_rect, 6)

            tw, th = dc.GetTextExtent(entry.char)
            tx = x + max(0, (self._cell_size - tw) // 2)
            ty = y + max(0, (self._cell_size - th) // 2)
            dc.DrawText(entry.char, tx, ty)


class WxPickerPanel(wx.Panel):
    """Category bar, virtualized emoji/symbol grid, and bottom preview/copy bar."""

    def __init__(
        self,
        parent: wx.Window,
        service: PickerService,
        copy_cb: Callable[[str, bool], None],
        on_count_changed: Callable[[str, int], None],
    ) -> None:
        super().__init__(parent)
        self.service = service
        self._copy_cb = copy_cb
        self._on_count_changed = on_count_changed

        self._active_mode = "emoji"
        self._active_category = "All" if sys.platform.startswith("linux") else "Smileys & Emotion"
        self._search_query = ""
        self._include_skin_tones = False
        self._selected_entry: CharEntry | None = None
        self._rendered_entries: list[CharEntry] = []
        self._category_buttons: dict[str, wx.ToggleButton] = {}
        self._font_size = DEFAULT_FONT_SIZE

        self._toast_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda _e: self.copied_lbl.SetLabel(""), self._toast_timer)

        sizer = wx.BoxSizer(wx.VERTICAL)

        self.cat_scroll = wx.ScrolledWindow(self)
        self.cat_scroll.SetScrollRate(16, 0)
        self.cat_scroll.SetMinSize((-1, 44))
        self.cat_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.cat_scroll.SetSizer(self.cat_sizer)
        sizer.Add(self.cat_scroll, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 6)
        sizer.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.TOP, 4)

        self.grid_canvas = EmojiGridCanvas(
            self,
            on_select=lambda entry: self._select_entry(entry, auto_copy=False),
            on_activate=self._on_item_clicked,
        )
        sizer.Add(self.grid_canvas, 1, wx.EXPAND | wx.ALL, 6)
        sizer.Add(wx.StaticLine(self), 0, wx.EXPAND)

        bottom = wx.BoxSizer(wx.HORIZONTAL)
        self._bottom_sizer = bottom
        self.preview_char_lbl = wx.StaticText(self, label="😀")
        pf = self.preview_char_lbl.GetFont()
        pf.SetPointSize(24)
        self.preview_char_lbl.SetFont(pf)
        bottom.Add(self.preview_char_lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

        meta_col = wx.BoxSizer(wx.VERTICAL)
        self.preview_name_lbl = wx.StaticText(
            self, label="Click any emoji or symbol to select and copy"
        )
        nf = self.preview_name_lbl.GetFont()
        nf.SetWeight(wx.FONTWEIGHT_BOLD)
        self.preview_name_lbl.SetFont(nf)
        self.preview_meta_lbl = wx.StaticText(self, label="")
        meta_col.Add(self.preview_name_lbl, 0)
        meta_col.Add(self.preview_meta_lbl, 0)
        bottom.Add(meta_col, 1, wx.ALIGN_CENTER_VERTICAL)

        self.copied_lbl = wx.StaticText(self, label="", name=PRESERVE_THEME_NAME)
        self.copied_lbl.SetForegroundColour(wx.Colour(74, 222, 128))
        bottom.Add(self.copied_lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

        self.autocopy_check = wx.CheckBox(self, label="Auto-copy")
        self.autocopy_check.SetValue(True)
        bottom.Add(self.autocopy_check, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        self.copy_btn = wx.Button(self, label="Copy")
        self.copy_btn.Enable(False)
        self.copy_btn.Bind(wx.EVT_BUTTON, lambda _e: self.copy_selected())
        bottom.Add(self.copy_btn, 0, wx.ALIGN_CENTER_VERTICAL)

        sizer.Add(bottom, 0, wx.EXPAND | wx.ALL, 10)
        self.SetSizer(sizer)

    def set_font_size(self, font_size: int) -> None:
        """Apply bounded font size to grid cells and preview character instantly."""
        self._font_size = clamp_font_size(font_size)
        pf = self.preview_char_lbl.GetFont()
        pf.SetPointSize(self._font_size + 10)
        self.preview_char_lbl.SetFont(pf)
        self.grid_canvas.set_appearance(self._active_mode, self._font_size)
        self.Layout()

    def configure_mode(self, mode: str, query: str, include_skin_tones: bool) -> None:
        self._active_mode = mode
        self._search_query = query
        self._include_skin_tones = include_skin_tones
        self._active_category = "All" if sys.platform.startswith("linux") else (
            "Smileys & Emotion" if mode == "emoji" else "Math & Logic"
        )
        self.grid_canvas.set_appearance(self._active_mode, self._font_size)
        self._rebuild_category_buttons()
        self.refresh_grid()

    def set_filter(self, query: str, include_skin_tones: bool) -> None:
        self._search_query = query
        self._include_skin_tones = include_skin_tones
        self.refresh_grid()

    def _rebuild_category_buttons(self) -> None:
        self.cat_scroll.Freeze()
        try:
            self.cat_sizer.Clear(delete_windows=True)
            self._category_buttons.clear()
            for key, label in self.service.category_tabs_for_mode(self._active_mode):
                btn = wx.ToggleButton(self.cat_scroll, label=label.replace("&", "&&"))
                btn.SetValue(key == self._active_category)
                btn.Bind(wx.EVT_TOGGLEBUTTON, lambda _e, k=key: self.set_category(k))
                self.cat_sizer.Add(btn, 0, wx.RIGHT | wx.TOP | wx.BOTTOM, 4)
                self._category_buttons[key] = btn
        finally:
            self.cat_scroll.Layout()
            self.cat_scroll.FitInside()
            self.cat_scroll.Thaw()

    def set_category(self, category_key: str) -> None:
        self._active_category = category_key
        for k, btn in self._category_buttons.items():
            btn.SetValue(k == category_key)
        self.refresh_grid()

    def refresh_grid(self) -> None:
        entries = self.service.query_entries(
            mode=self._active_mode,
            category=self._active_category,
            query=self._search_query,
            include_skin_tones=self._include_skin_tones,
        )
        self._rendered_entries = entries
        scope = "Search" if self._search_query.strip() else self._active_category
        self._on_count_changed(scope, len(entries))
        selected = self._selected_entry.char if self._selected_entry else None
        self.grid_canvas.set_entries(entries, selected)

    def _select_entry(self, entry: CharEntry, *, auto_copy: bool) -> None:
        self._selected_entry = entry
        self.grid_canvas.set_selected_char(entry.char)
        self.preview_char_lbl.SetLabel(entry.char)
        self.preview_name_lbl.SetLabel(entry.name.title())
        self.preview_meta_lbl.SetLabel(f"{entry.category}  •  {format_codepoints(entry.char)}")
        if not self.copy_btn.IsEnabled():
            self.copy_btn.Enable(True)
        self._bottom_sizer.Layout()
        if auto_copy:
            self.copy_selected()

    def _on_item_clicked(self, entry: CharEntry) -> None:
        self._select_entry(entry, auto_copy=self.autocopy_check.GetValue())

    def copy_selected(self) -> None:
        if self._selected_entry is None:
            return
        self._copy_cb(self._selected_entry.char, True)
        self.copied_lbl.SetLabel(f"Copied {self._selected_entry.char}")
        self._toast_timer.StartOnce(1800)

    def cleanup(self) -> None:
        self._toast_timer.Stop()
