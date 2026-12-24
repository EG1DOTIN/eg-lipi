"""wxPython system tray icon and multi-size app icon loaders."""

from __future__ import annotations

import sys
from typing import Callable

import wx

try:
    import wx.adv
except ImportError:  # pragma: no cover
    wx_adv = None  # type: ignore[assignment]
else:
    wx_adv = wx.adv

from eg_lipi.paths import APP_ICON_ICO, APP_ICON_PNG


def _scaled_png_icon(size: int) -> wx.Icon | None:
    if not APP_ICON_PNG.is_file():
        return None
    img = wx.Image(str(APP_ICON_PNG), wx.BITMAP_TYPE_PNG)
    if not img.IsOk():
        return None
    if img.GetWidth() != size or img.GetHeight() != size:
        img = img.Scale(size, size, wx.IMAGE_QUALITY_HIGH)
    icon = wx.Icon()
    icon.CopyFromBitmap(wx.Bitmap(img))
    return icon


def load_wx_app_icon(size: int = 48) -> wx.Icon | None:
    """Load the bundled application icon for the current OS."""
    if sys.platform == "win32" and APP_ICON_ICO.is_file():
        return wx.Icon(str(APP_ICON_ICO), wx.BITMAP_TYPE_ICO)
    return _scaled_png_icon(size)


def load_wx_icon_bundle() -> wx.IconBundle:
    """Build a multi-resolution IconBundle so window titlebars render crisply."""
    bundle = wx.IconBundle()
    if sys.platform == "win32" and APP_ICON_ICO.is_file():
        bundle.AddIcon(str(APP_ICON_ICO), wx.BITMAP_TYPE_ICO)
        return bundle
    for size in (16, 24, 32, 48, 64, 128):
        icon = _scaled_png_icon(size)
        if icon is not None and icon.IsOk():
            bundle.AddIcon(icon)
    return bundle


if wx_adv is not None:

    class WxTrayIcon(wx_adv.TaskBarIcon):
        """System tray icon keeping eg-lipi resident until right-click Exit."""

        def __init__(
            self,
            on_toggle_window: Callable[[], None],
            on_exit: Callable[[], None],
        ) -> None:
            super().__init__()
            self._on_toggle_window = on_toggle_window
            self._on_exit = on_exit
            self._id_toggle = wx.NewIdRef()
            self._id_exit = wx.NewIdRef()
            icon = load_wx_app_icon(32)
            if icon is not None:
                self.SetIcon(icon, "eg-lipi — Click to Show/Hide, Right-click to Exit")
            self.Bind(wx_adv.EVT_TASKBAR_LEFT_DOWN, lambda _e: self._on_toggle_window())
            self.Bind(wx.EVT_MENU, lambda _e: self._on_toggle_window(), id=self._id_toggle)
            self.Bind(wx.EVT_MENU, lambda _e: self._on_exit(), id=self._id_exit)

        def is_available(self) -> bool:
            """Return True when the OS environment provides a usable system tray."""
            checker = getattr(self, "IsAvailable", None)
            if callable(checker):
                try:
                    return bool(checker())
                except Exception:  # noqa: BLE001
                    return False
            return True

        def CreatePopupMenu(self) -> wx.Menu:  # noqa: N802
            menu = wx.Menu()
            menu.Append(self._id_toggle, "Show / Hide eg-lipi")
            menu.AppendSeparator()
            menu.Append(self._id_exit, "Exit eg-lipi")
            return menu
else:

    class WxTrayIcon:  # type: ignore[no-redef]
        """Fallback no-op tray controller when wx.adv is unavailable."""

        def __init__(self, *_args, **_kwargs) -> None:
            pass

        def is_available(self) -> bool:
            return False

        def RemoveIcon(self) -> None:  # noqa: N802
            pass

        def Destroy(self) -> None:  # noqa: N802
            pass
