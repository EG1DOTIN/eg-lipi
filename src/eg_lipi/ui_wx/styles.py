"""wxPython dark-theme styling helpers for eg-lipi."""

from __future__ import annotations

import wx

DARK_BG = wx.Colour(15, 23, 42)
DARK_SURFACE = wx.Colour(30, 41, 59)
DARK_INPUT = wx.Colour(11, 17, 32)
DARK_FG = wx.Colour(248, 250, 252)
DARK_MUTED = wx.Colour(203, 213, 225)
PRESERVE_THEME_NAME = "eg_preserve_theme"


def apply_dark_theme(widget: wx.Window) -> None:
    """Recursively apply the dark slate palette while preserving custom banners/badges."""
    if widget.GetName() == PRESERVE_THEME_NAME:
        return

    if isinstance(widget, (wx.TextCtrl, wx.SearchCtrl, wx.ListBox)):
        widget.SetBackgroundColour(DARK_INPUT)
        widget.SetForegroundColour(DARK_FG)
    elif isinstance(widget, (wx.Panel, wx.Dialog, wx.Frame, wx.ScrolledWindow, wx.Notebook)):
        widget.SetBackgroundColour(DARK_BG)
        widget.SetForegroundColour(DARK_FG)
    elif isinstance(widget, wx.StaticText):
        widget.SetForegroundColour(DARK_FG)

    for child in widget.GetChildren():
        apply_dark_theme(child)


class ToastController:
    """Reusable auto-clearing status toast bound to a wx.StaticText label."""

    def __init__(self, owner: wx.Window, label: wx.StaticText) -> None:
        self._label = label
        self._timer = wx.Timer(owner)
        owner.Bind(wx.EVT_TIMER, self._on_timer, self._timer)

    def _on_timer(self, _event: wx.TimerEvent) -> None:
        if self._label and not self._label.IsBeingDeleted():
            self._label.SetLabel("")

    def show(self, message: str, duration_ms: int = 1800) -> None:
        self._label.SetLabel(message)
        self._timer.StartOnce(duration_ms)

    def clear(self) -> None:
        self._timer.Stop()
        self._label.SetLabel("")

    def stop(self) -> None:
        self._timer.Stop()
