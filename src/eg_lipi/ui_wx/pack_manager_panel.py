"""wxPython sub-panel for on-demand offline language pack downloads and verification."""

from __future__ import annotations

import threading
from typing import Callable

import wx

from eg_lipi.translator import (
    AvailablePackage,
    InstalledPackage,
    OfflineTranslatorManager,
    is_engine_available,
)


class WxLanguagePackManagerPanel(wx.Panel):
    """Manages fetching, downloading, verifying, and removing offline language packs."""

    def __init__(
        self,
        parent: wx.Window,
        manager: OfflineTranslatorManager,
        on_packs_changed: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.manager = manager
        self._on_packs_changed = on_packs_changed
        self._available: list[AvailablePackage] = []
        self._filtered_available: list[AvailablePackage] = []
        self._installed: list[InstalledPackage] = []
        self._busy = False

        packs_box = wx.StaticBoxSizer(
            wx.VERTICAL, self, "Language Packs (Online ONLY for Download • Works 100% Offline)"
        )

        dl_row = wx.BoxSizer(wx.HORIZONTAL)
        self.fetch_btn = wx.Button(self, label="Fetch Language List (Online)")
        self.fetch_btn.Bind(wx.EVT_BUTTON, self._on_fetch_index)
        dl_row.Add(self.fetch_btn, 0, wx.RIGHT, 6)

        self.filter_ctrl = wx.SearchCtrl(self)
        self.filter_ctrl.SetDescriptiveText("Filter pairs (e.g. Hindi)...")
        self.filter_ctrl.Bind(wx.EVT_TEXT, lambda _e: self._populate_available_choice())
        dl_row.Add(self.filter_ctrl, 0, wx.RIGHT, 6)

        self.avail_choice = wx.Choice(self)
        dl_row.Add(self.avail_choice, 1, wx.RIGHT, 6)

        self.download_btn = wx.Button(self, label="Download & Verify")
        self.download_btn.Bind(wx.EVT_BUTTON, self._on_download_pack)
        dl_row.Add(self.download_btn, 0)
        packs_box.Add(dl_row, 0, wx.EXPAND | wx.ALL, 4)

        inst_row = wx.BoxSizer(wx.HORIZONTAL)
        inst_row.Add(wx.StaticText(self, label="Installed:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.installed_choice = wx.Choice(self)
        inst_row.Add(self.installed_choice, 1, wx.RIGHT, 6)

        self.verify_btn = wx.Button(self, label="Verify Offline")
        self.verify_btn.Bind(wx.EVT_BUTTON, self._on_verify_pack)
        inst_row.Add(self.verify_btn, 0, wx.RIGHT, 6)

        self.remove_btn = wx.Button(self, label="Remove")
        self.remove_btn.Bind(wx.EVT_BUTTON, self._on_remove_pack)
        inst_row.Add(self.remove_btn, 0)
        packs_box.Add(inst_row, 0, wx.EXPAND | wx.ALL, 4)

        self.progress_lbl = wx.StaticText(self, label="")
        self.progress_bar = wx.Gauge(self, range=100)
        self.progress_lbl.Hide()
        self.progress_bar.Hide()
        packs_box.Add(self.progress_lbl, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 4)
        packs_box.Add(self.progress_bar, 0, wx.EXPAND | wx.ALL, 4)

        self.SetSizer(packs_box)

    def refresh(self) -> None:
        self._available = self.manager.load_cached_index()
        self._populate_available_choice()
        self._refresh_installed()

    def _populate_available_choice(self) -> None:
        query = self.filter_ctrl.GetValue().strip().lower()
        self.avail_choice.Clear()
        self._filtered_available = [
            p
            for p in self._available
            if not query or query in p.label.lower() or query in p.from_code or query in p.to_code
        ]
        if not self._filtered_available:
            msg = (
                "Click 'Fetch Language List (Online)' to browse 100+ packs"
                if not self._available
                else "No language pairs match filter"
            )
            self.avail_choice.Append(msg)
            self.avail_choice.SetSelection(0)
            self.download_btn.Enable(False)
            return

        for pkg in self._filtered_available:
            self.avail_choice.Append(f"{pkg.label} (v{pkg.package_version})")
        self.avail_choice.SetSelection(0)
        self.download_btn.Enable(not self._busy and is_engine_available())

    def _refresh_installed(self) -> None:
        self._installed = self.manager.list_installed_packages()
        self.installed_choice.Clear()
        if self._installed:
            for pkg in self._installed:
                self.installed_choice.Append(f"{pkg.label} (v{pkg.package_version})")
            self.installed_choice.SetSelection(0)
        else:
            self.installed_choice.Append("(No offline language packs downloaded yet)")
            self.installed_choice.SetSelection(0)

        has_inst = bool(self._installed)
        self.verify_btn.Enable(has_inst and not self._busy and is_engine_available())
        self.remove_btn.Enable(has_inst and not self._busy)
        self._on_packs_changed()

    def _set_busy(self, busy: bool, text: str = "") -> None:
        self._busy = busy
        self.fetch_btn.Enable(not busy)
        self.download_btn.Enable(not busy and bool(self._filtered_available) and is_engine_available())
        self.verify_btn.Enable(not busy and bool(self._installed) and is_engine_available())
        self.remove_btn.Enable(not busy and bool(self._installed))
        if busy:
            self.progress_lbl.SetLabel(text[:80])
            self.progress_lbl.Show()
            self.progress_bar.Show()
            self.progress_bar.Pulse()
        else:
            self.progress_lbl.Hide()
            self.progress_bar.Hide()
        self.Layout()
        if self.GetParent():
            self.GetParent().Layout()

    def _run_bg(self, fn, init_msg: str, on_done) -> None:
        if self._busy:
            return
        self._set_busy(True, init_msg)

        def progress_cb(msg: str) -> None:
            def _update(m: str = msg) -> None:
                if self and not self.IsBeingDeleted() and self._busy:
                    self.progress_lbl.SetLabel(m[:80])

            wx.CallAfter(_update)

        def worker() -> None:
            result = None
            error: str | None = None
            try:
                result = fn(progress_cb)
            except Exception as exc:  # noqa: BLE001
                error = str(exc)
            wx.CallAfter(self._finish_bg, result, error, on_done)

        threading.Thread(target=worker, daemon=True).start()

    def _finish_bg(self, result, error: str | None, on_done) -> None:
        if not self or self.IsBeingDeleted():
            return
        self._set_busy(False)
        on_done(result, error)

    def _on_fetch_index(self, _event) -> None:
        def task(cb):
            cb("Fetching available language pairs...")
            return self.manager.fetch_available_packages()

        def done(packages, error):
            if error:
                wx.MessageBox(error, "Failed to fetch language index", wx.OK | wx.ICON_ERROR, self)
                return
            self._available = packages or []
            self._populate_available_choice()

        self._run_bg(task, "Fetching language list...", done)

    def _on_download_pack(self, _event) -> None:
        idx = self.avail_choice.GetSelection()
        if not (0 <= idx < len(self._filtered_available)):
            return
        pkg = self._filtered_available[idx]

        def done(_installed, error):
            self._refresh_installed()
            if error:
                wx.MessageBox(error, "Download or verification failed", wx.OK | wx.ICON_ERROR, self)

        self._run_bg(
            lambda cb: self.manager.download_and_install(pkg, progress_cb=cb),
            f"Downloading {pkg.label}...",
            done,
        )

    def _on_verify_pack(self, _event) -> None:
        idx = self.installed_choice.GetSelection()
        if not (0 <= idx < len(self._installed)):
            return
        pkg = self._installed[idx]

        def done(sample, error):
            if error:
                wx.MessageBox(error, "Offline verification failed", wx.OK | wx.ICON_ERROR, self)
                return
            wx.MessageBox(
                f"Offline test ('Hello') → {sample}",
                f"Verified: {pkg.label}",
                wx.OK | wx.ICON_INFORMATION,
                self,
            )

        self._run_bg(
            lambda cb: (cb(f"Testing {pkg.label} offline..."), self.manager.verify_package(pkg))[1],
            f"Verifying {pkg.label}...",
            done,
        )

    def _on_remove_pack(self, _event) -> None:
        idx = self.installed_choice.GetSelection()
        if not (0 <= idx < len(self._installed)):
            return
        self.manager.uninstall_package(self._installed[idx])
        self._refresh_installed()
