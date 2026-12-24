"""wxPython modal dialog for emoji font status and installation."""

from __future__ import annotations

import threading
from pathlib import Path

import wx

from eg_lipi.font_manager import (
    FontStatus,
    detect_emoji_fonts,
    detect_package_manager,
    install_system_emoji_font,
    install_user_emoji_font,
)
from eg_lipi.ui_wx.styles import apply_dark_theme


class WxFontInstallerDialog(wx.Dialog):
    """Modal dialog showing emoji font status and installation options."""

    def __init__(
        self,
        parent: wx.Window,
        font_status: FontStatus,
        on_status_changed,
    ) -> None:
        super().__init__(
            parent,
            title="Emoji Font Setup",
            size=(720, 480),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX,
        )
        self.SetMinSize((620, 400))
        self._font_status = font_status
        self._on_status_changed = on_status_changed
        self._pkg_info = detect_package_manager()
        self._busy = False
        self._closed = False
        self.Bind(wx.EVT_CLOSE, self._on_dialog_close)

        root = wx.BoxSizer(wx.VERTICAL)

        self.status_lbl = wx.StaticText(self, label="")
        root.Add(self.status_lbl, 0, wx.EXPAND | wx.ALL, 12)

        list_box = wx.StaticBoxSizer(wx.VERTICAL, self, "Detected Emoji Fonts")
        self.fonts_ctrl = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL)
        list_box.Add(self.fonts_ctrl, 1, wx.EXPAND | wx.ALL, 4)
        root.Add(list_box, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)

        self.user_btn = wx.Button(
            self, label="Download && Install Noto Color Emoji (Current User — No Password)"
        )
        self.user_btn.Bind(wx.EVT_BUTTON, self._on_install_user)
        root.Add(self.user_btn, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        row = wx.BoxSizer(wx.HORIZONTAL)
        if self._pkg_info:
            self.sys_btn = wx.Button(
                self,
                label=f"System Install ({self._pkg_info.name})",
            )
            self.sys_btn.SetToolTip(
                f"Install {self._pkg_info.package_name} system-wide via {self._pkg_info.name}"
            )
            self.sys_btn.Enable(self._pkg_info.has_pkexec)
            self.sys_btn.Bind(wx.EVT_BUTTON, self._on_install_system)
            row.Add(self.sys_btn, 1, wx.RIGHT, 6)
        else:
            self.sys_btn = None

        self.local_btn = wx.Button(self, label="Install Local Font...")
        self.local_btn.Bind(wx.EVT_BUTTON, self._on_install_local)
        row.Add(self.local_btn, 0, wx.RIGHT, 6)

        self.refresh_btn = wx.Button(self, label="Refresh")
        self.refresh_btn.Bind(wx.EVT_BUTTON, self._on_refresh)
        row.Add(self.refresh_btn, 0)
        root.Add(row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.progress_lbl = wx.StaticText(self, label="")
        self.progress_bar = wx.Gauge(self, range=100)
        self.progress_lbl.Hide()
        self.progress_bar.Hide()
        root.Add(self.progress_lbl, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        root.Add(self.progress_bar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        close_row = wx.BoxSizer(wx.HORIZONTAL)
        close_row.AddStretchSpacer(1)
        close_btn = wx.Button(self, wx.ID_CLOSE, label="Close")
        close_btn.Bind(wx.EVT_BUTTON, lambda _e: self._close_dialog())
        close_row.Add(close_btn, 0)
        root.Add(close_row, 0, wx.EXPAND | wx.ALL, 10)

        self.SetSizer(root)
        apply_dark_theme(self)
        self._render_status(font_status)

    def _render_status(self, status: FontStatus) -> None:
        self._font_status = status
        if status.installed:
            active = status.active_family or status.fonts[0].family
            self.status_lbl.SetLabel(f"Status: Emoji font installed (active: {active})")
            lines = [f"• {f.family}  —  {f.file_path}" for f in status.fonts]
        else:
            self.status_lbl.SetLabel(
                "Status: No emoji font detected. Install Noto Color Emoji below."
            )
            lines = ["(No emoji font files found)"]
        self.fonts_ctrl.SetValue("\n".join(lines))

    def _set_busy(self, busy: bool, msg: str = "") -> None:
        self._busy = busy
        self.user_btn.Enable(not busy)
        self.local_btn.Enable(not busy)
        self.refresh_btn.Enable(not busy)
        if self.sys_btn is not None and self._pkg_info and self._pkg_info.has_pkexec:
            self.sys_btn.Enable(not busy)
        if busy:
            self.progress_lbl.SetLabel(msg[:80])
            self.progress_lbl.Show()
            self.progress_bar.Show()
            self.progress_bar.Pulse()
        else:
            self.progress_lbl.Hide()
            self.progress_bar.Hide()
        self.Layout()

    def _run_bg(self, fn, init_msg: str) -> None:
        if self._busy:
            return
        self._set_busy(True, init_msg)

        def cb(msg: str) -> None:
            wx.CallAfter(lambda m=msg: self._update_progress(m))

        def worker() -> None:
            err = None
            try:
                fn(cb)
            except Exception as exc:  # noqa: BLE001
                err = str(exc)
            wx.CallAfter(self._finish_task, err)

        threading.Thread(target=worker, daemon=True).start()

    def _on_dialog_close(self, event: wx.CloseEvent) -> None:
        self._closed = True
        event.Skip()

    def _close_dialog(self) -> None:
        self._closed = True
        self.EndModal(wx.ID_CLOSE)

    def Destroy(self) -> bool:  # noqa: N802
        self._closed = True
        return super().Destroy()

    def _is_alive(self) -> bool:
        if self._closed:
            return False
        try:
            return bool(self) and not self.IsBeingDeleted()
        except RuntimeError:
            return False

    def _update_progress(self, msg: str) -> None:
        if not self._is_alive():
            return
        if self._busy:
            self.progress_lbl.SetLabel(msg[:80])
            self.progress_bar.Pulse()

    def _finish_task(self, error_msg: str | None) -> None:
        if not self._is_alive():
            return
        self._set_busy(False)
        status = detect_emoji_fonts()
        self._render_status(status)
        if self._on_status_changed is not None:
            self._on_status_changed(status)
        if error_msg:
            wx.MessageBox(error_msg, "Font installation failed", wx.OK | wx.ICON_ERROR, self)
        elif status.installed:
            wx.MessageBox(
                "Emoji font installed and cache refreshed.",
                "Emoji font installed",
                wx.OK | wx.ICON_INFORMATION,
                self,
            )

    def _on_install_user(self, _event) -> None:
        self._run_bg(
            lambda cb: install_user_emoji_font(progress_cb=cb),
            "Downloading NotoColorEmoji.ttf...",
        )

    def _on_install_system(self, _event) -> None:
        if not self._pkg_info:
            return
        pkg_info = self._pkg_info
        self._run_bg(
            lambda cb: install_system_emoji_font(pkg_info, progress_cb=cb),
            f"Installing {pkg_info.package_name}...",
        )

    def _on_install_local(self, _event) -> None:
        with wx.FileDialog(
            self,
            "Select Emoji Font File",
            wildcard="Font files (*.ttf;*.otf;*.ttc)|*.ttf;*.otf;*.ttc",
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        ) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                path = Path(dlg.GetPath())
                self._run_bg(
                    lambda cb: install_user_emoji_font(local_file=path, progress_cb=cb),
                    f"Installing {path.name}...",
                )

    def _on_refresh(self, _event) -> None:
        status = detect_emoji_fonts()
        self._render_status(status)
        self._on_status_changed(status)
