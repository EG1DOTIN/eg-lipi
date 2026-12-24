"""wxPython dialog for viewing, filtering, copying, and clearing rotating history."""

from __future__ import annotations

from typing import Callable

import wx

from eg_lipi.history_store import BYTES_PER_MB, HistoryEntry, RotatingHistoryStore
from eg_lipi.ui_wx.styles import apply_dark_theme


class WxHistoryDialog(wx.Dialog):
    """Modal viewer for the size-limited rotating copy history."""

    def __init__(
        self,
        parent: wx.Window,
        store: RotatingHistoryStore,
        copy_cb: Callable[[str, str], None],
    ) -> None:
        super().__init__(
            parent,
            title="Rotating Copy History",
            size=(700, 480),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX,
        )
        self.SetMinSize((520, 360))
        self.store = store
        self._copy_cb = copy_cb
        self._visible_entries: list[HistoryEntry] = []

        root = wx.BoxSizer(wx.VERTICAL)

        top = wx.BoxSizer(wx.HORIZONTAL)
        self.usage_lbl = wx.StaticText(self, label="")
        top.Add(self.usage_lbl, 1, wx.ALIGN_CENTER_VERTICAL)

        clear_btn = wx.Button(self, label="Clear History")
        clear_btn.Bind(wx.EVT_BUTTON, self._on_clear)
        top.Add(clear_btn, 0, wx.RIGHT, 6)

        self.copy_btn = wx.Button(self, label="Copy Selected")
        self.copy_btn.Enable(False)
        self.copy_btn.Bind(wx.EVT_BUTTON, self._on_copy_selected)
        top.Add(self.copy_btn, 0)
        root.Add(top, 0, wx.EXPAND | wx.ALL, 10)

        self.filter_ctrl = wx.SearchCtrl(self)
        self.filter_ctrl.SetDescriptiveText("Filter history...")
        self.filter_ctrl.Bind(wx.EVT_TEXT, lambda _e: self._populate())
        root.Add(self.filter_ctrl, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.listbox = wx.ListBox(self, style=wx.LB_SINGLE)
        self.listbox.Bind(wx.EVT_LISTBOX, lambda _e: self.copy_btn.Enable(self.listbox.GetSelection() != wx.NOT_FOUND))
        self.listbox.Bind(wx.EVT_LISTBOX_DCLICK, self._on_copy_selected)
        root.Add(self.listbox, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        close_btn = wx.Button(self, wx.ID_CLOSE, label="Close")
        close_btn.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE))
        root.Add(close_btn, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 10)

        self.SetSizer(root)
        apply_dark_theme(self)
        self._populate()

    def _populate(self) -> None:
        query = self.filter_ctrl.GetValue().strip().lower()
        all_items = self.store.entries(limit=500)
        self._visible_entries = [
            e for e in all_items if not query or query in e.text.lower() or query in e.kind.lower()
        ]
        used_mb = self.store.current_bytes() / BYTES_PER_MB
        cap_mb = self.store.max_bytes / BYTES_PER_MB
        self.usage_lbl.SetLabel(
            f"Used: {used_mb:.2f} MB / {cap_mb:.0f} MB  •  {self.store.count()} items"
        )
        self.listbox.Clear()
        for entry in self._visible_entries:
            preview = entry.text.replace("\n", " ")
            self.listbox.Append(f"[{entry.kind}] {preview}  ({entry.timestamp})")
        self.copy_btn.Enable(False)

    def _on_copy_selected(self, _event) -> None:
        idx = self.listbox.GetSelection()
        if 0 <= idx < len(self._visible_entries):
            entry = self._visible_entries[idx]
            self._copy_cb(entry.text, entry.kind)
            self._populate()

    def _on_clear(self, _event) -> None:
        self.store.clear()
        self._populate()
