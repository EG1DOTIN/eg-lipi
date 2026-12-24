"""Main wxPython frame with top branding header, menu strip, and lazy workspaces."""

from __future__ import annotations

import argparse
import sys

import wx

try:
    import wx.adv
except ImportError:  # pragma: no cover
    wx_adv = None  # type: ignore[assignment]
else:
    wx_adv = wx.adv

from eg_lipi import __version__
from eg_lipi.font_manager import FontStatus, detect_emoji_fonts
from eg_lipi.history_store import HISTORY_LIMIT_MB_CHOICES, RotatingHistoryStore
from eg_lipi.paths import APP_ICON_PNG, enable_portable_mode, is_portable_mode
from eg_lipi.picker_service import PickerService
from eg_lipi.settings import (
    DEFAULT_FONT_SIZE,
    MAX_FONT_SIZE,
    MIN_FONT_SIZE,
    SettingsStore,
    clamp_font_size,
)
from eg_lipi.ui_wx.font_dialog import WxFontInstallerDialog
from eg_lipi.ui_wx.hindi_panel import WxHindiTypingPanel
from eg_lipi.ui_wx.history_dialog import WxHistoryDialog
from eg_lipi.ui_wx.picker_panel import WxPickerPanel
from eg_lipi.ui_wx.styles import (
    DARK_BG,
    DARK_FG,
    DARK_SURFACE,
    PRESERVE_THEME_NAME,
    apply_dark_theme,
)
from eg_lipi.ui_wx.translator_panel import WxOfflineTranslatorPanel
from eg_lipi.ui_wx.tray import WxTrayIcon, load_wx_app_icon, load_wx_icon_bundle

_MENU_STRIP_BG = wx.Colour(22, 32, 50)


class WxEmojiPickerFrame(wx.Frame):
    """Main wxPython window with top branding header, menu strip, and 4 modes."""

    def __init__(
        self,
        simulate_no_font: bool = False,
        settings_store: SettingsStore | None = None,
        history_store: RotatingHistoryStore | None = None,
    ) -> None:
        super().__init__(None, title="eg-lipi", size=(980, 680))
        self.SetMinSize((680, 500))
        self.SetBackgroundColour(DARK_BG)

        self.settings_store = settings_store or SettingsStore()
        self.history_store = history_store or RotatingHistoryStore(
            limit_mb=self.settings_store.current.history_limit_mb
        )
        self.service = PickerService()
        self._font_status = detect_emoji_fonts(simulate_missing=simulate_no_font)
        self._active_mode = "emoji"
        self._mode_buttons: dict[str, wx.ToggleButton] = {}
        self._font_menu_items: dict[int, wx.MenuItem] = {}
        self._menus: dict[str, wx.Menu] = {}
        self._tray_icon: WxTrayIcon | None = None
        self._force_exit = False
        self._hindi_panel: WxHindiTypingPanel | None = None
        self._translator_panel: WxOfflineTranslatorPanel | None = None

        bundle = load_wx_icon_bundle()
        if not bundle.IsEmpty():
            self.SetIcons(bundle)

        self.Bind(wx.EVT_CLOSE, self._on_close)
        self._build_menus()
        self._build_ui()
        apply_dark_theme(self.root_panel)
        self._apply_font_status(self._font_status)
        self.set_font_size(self.settings_store.current.font_size, persist=False)
        self.picker_panel.configure_mode("emoji", "", False)
        self._sync_tray_icon()
        self.Centre()

    @property
    def hindi_panel(self) -> WxHindiTypingPanel:
        """Lazily create the Hindi typing panel on first use for fast startup."""
        if self._hindi_panel is None:
            panel = WxHindiTypingPanel(
                self.workspace, lambda txt: self._copy_to_clipboard(txt, False)
            )
            apply_dark_theme(panel)
            panel.set_font_size(self.settings_store.current.font_size)
            panel.Hide()
            self._ws_sizer.Add(panel, 1, wx.EXPAND)
            self._hindi_panel = panel
        return self._hindi_panel

    @property
    def translator_panel(self) -> WxOfflineTranslatorPanel:
        """Lazily create the Translator panel on first use for fast startup."""
        if self._translator_panel is None:
            panel = WxOfflineTranslatorPanel(
                self.workspace, lambda txt: self._copy_to_clipboard(txt, False)
            )
            apply_dark_theme(panel)
            panel.set_font_size(self.settings_store.current.font_size)
            panel.Hide()
            self._ws_sizer.Add(panel, 1, wx.EXPAND)
            self._translator_panel = panel
        return self._translator_panel

    def _build_menus(self) -> None:
        file_menu = wx.Menu()
        copy_item = file_menu.Append(wx.ID_COPY, "Copy Selected\tCtrl+C")
        find_item = file_menu.Append(wx.ID_FIND, "Search\tCtrl+F")
        hist_item = file_menu.Append(wx.ID_ANY, "Copy History...")
        file_menu.AppendSeparator()
        quit_item = file_menu.Append(wx.ID_EXIT, "Quit\tCtrl+Q")

        mode_menu = wx.Menu()
        m_emoji = mode_menu.Append(wx.ID_ANY, "😀 Emojis\tCtrl+1")
        m_sym = mode_menu.Append(wx.ID_ANY, "∑ Math && Special\tCtrl+2")
        m_hindi = mode_menu.Append(wx.ID_ANY, "अ Hindi Typing\tCtrl+3")
        m_trans = mode_menu.Append(wx.ID_ANY, "🔄 Translator\tCtrl+4")

        font_menu = wx.Menu()
        f_setup = font_menu.Append(wx.ID_ANY, "Emoji Font Setup...")

        settings_menu = wx.Menu()
        self.tray_menu_item = settings_menu.AppendCheckItem(
            wx.ID_ANY, "System Tray (Stay running on close)"
        )
        self.tray_menu_item.Check(self.settings_store.current.system_tray)
        self.Bind(wx.EVT_MENU, self._on_toggle_system_tray, self.tray_menu_item)

        font_size_menu = wx.Menu()
        fs_inc = font_size_menu.Append(wx.ID_ANY, "Increase Font Size\tCtrl++")
        fs_dec = font_size_menu.Append(wx.ID_ANY, "Decrease Font Size\tCtrl+-")
        fs_rst = font_size_menu.Append(wx.ID_ANY, f"Reset Font Size ({DEFAULT_FONT_SIZE}px)\tCtrl+0")
        font_size_menu.AppendSeparator()
        self.Bind(
            wx.EVT_MENU,
            lambda _e: self.set_font_size(self.settings_store.current.font_size + 2),
            fs_inc,
        )
        self.Bind(
            wx.EVT_MENU,
            lambda _e: self.set_font_size(self.settings_store.current.font_size - 2),
            fs_dec,
        )
        self.Bind(
            wx.EVT_MENU,
            lambda _e: self.set_font_size(DEFAULT_FONT_SIZE),
            fs_rst,
        )
        self._font_menu_items.clear()
        for preset in (10, 12, 14, 16, 18, 20, 24, 28):
            label = f"{preset} px (Default)" if preset == DEFAULT_FONT_SIZE else f"{preset} px"
            if preset == MAX_FONT_SIZE:
                label = f"{preset} px (Max)"
            item = font_size_menu.AppendRadioItem(wx.ID_ANY, label)
            item.Check(self.settings_store.current.font_size == preset)
            self._font_menu_items[preset] = item
            self.Bind(wx.EVT_MENU, lambda _e, s=preset: self.set_font_size(s), item)
        settings_menu.AppendSubMenu(
            font_size_menu, f"Font Size ({MIN_FONT_SIZE}–{MAX_FONT_SIZE}px)"
        )

        hist_limit_menu = wx.Menu()
        for mb in HISTORY_LIMIT_MB_CHOICES:
            label = f"{mb} MB (Max)" if mb == 50 else f"{mb} MB"
            h_item = hist_limit_menu.AppendRadioItem(wx.ID_ANY, label)
            h_item.Check(self.settings_store.current.history_limit_mb == mb)
            self.Bind(wx.EVT_MENU, lambda _e, m=mb: self._on_set_history_limit(m), h_item)
        settings_menu.AppendSubMenu(hist_limit_menu, "Rotating History Limit")

        settings_menu.AppendSeparator()
        view_hist = settings_menu.Append(wx.ID_ANY, "View / Clear Copy History...")
        self.Bind(wx.EVT_MENU, self._on_open_history, view_hist)

        help_menu = wx.Menu()
        h_about = help_menu.Append(wx.ID_ABOUT, "About eg-lipi")

        self._menus = {
            "File": file_menu,
            "Mode": mode_menu,
            "Font": font_menu,
            "Settings": settings_menu,
            "Help": help_menu,
        }

        self.Bind(wx.EVT_MENU, self._on_menu_copy, copy_item)
        self.Bind(wx.EVT_MENU, lambda _e: self.search_ctrl.SetFocus(), find_item)
        self.Bind(wx.EVT_MENU, self._on_open_history, hist_item)
        self.Bind(wx.EVT_MENU, lambda _e: self.Close(), quit_item)
        self.Bind(wx.EVT_MENU, lambda _e: self._set_mode("emoji"), m_emoji)
        self.Bind(wx.EVT_MENU, lambda _e: self._set_mode("symbol"), m_sym)
        self.Bind(wx.EVT_MENU, lambda _e: self._set_mode("hindi"), m_hindi)
        self.Bind(wx.EVT_MENU, lambda _e: self._set_mode("translate"), m_trans)
        self.Bind(wx.EVT_MENU, self._on_open_font_dialog, f_setup)
        self.Bind(wx.EVT_MENU, self._on_about, h_about)

        accel = wx.AcceleratorTable(
            [
                (wx.ACCEL_CTRL, ord("F"), find_item.GetId()),
                (wx.ACCEL_CTRL, ord("Q"), quit_item.GetId()),
                (wx.ACCEL_CTRL, ord("1"), m_emoji.GetId()),
                (wx.ACCEL_CTRL, ord("2"), m_sym.GetId()),
                (wx.ACCEL_CTRL, ord("3"), m_hindi.GetId()),
                (wx.ACCEL_CTRL, ord("4"), m_trans.GetId()),
                (wx.ACCEL_CTRL, ord("="), fs_inc.GetId()),
                (wx.ACCEL_CTRL | wx.ACCEL_SHIFT, ord("="), fs_inc.GetId()),
                (wx.ACCEL_CTRL, ord("+"), fs_inc.GetId()),
                (wx.ACCEL_CTRL, wx.WXK_NUMPAD_ADD, fs_inc.GetId()),
                (wx.ACCEL_CTRL, ord("-"), fs_dec.GetId()),
                (wx.ACCEL_CTRL, wx.WXK_NUMPAD_SUBTRACT, fs_dec.GetId()),
                (wx.ACCEL_CTRL, ord("0"), fs_rst.GetId()),
            ]
        )
        self.SetAcceleratorTable(accel)

    def _build_ui(self) -> None:
        self.root_panel = wx.Panel(self)
        self.root_panel.SetBackgroundColour(DARK_BG)
        root = wx.BoxSizer(wx.VERTICAL)

        # Top Header Branding Banner (above menus)
        header = wx.Panel(self.root_panel, name=PRESERVE_THEME_NAME)
        self._header_panel = header
        header.SetBackgroundColour(DARK_SURFACE)
        header.SetMinSize((-1, 68))
        h_sizer = wx.BoxSizer(wx.HORIZONTAL)

        logo_widget: wx.Window | None = None
        if APP_ICON_PNG.is_file():
            img = wx.Image(str(APP_ICON_PNG), wx.BITMAP_TYPE_PNG)
            if img.IsOk():
                img = img.Scale(44, 44, wx.IMAGE_QUALITY_HIGH)
                logo_widget = wx.StaticBitmap(header, bitmap=wx.Bitmap(img))
        if logo_widget is None:
            logo_lbl = wx.StaticText(header, label="😀")
            lf = logo_lbl.GetFont()
            lf.SetPointSize(24)
            logo_lbl.SetFont(lf)
            logo_widget = logo_lbl
        h_sizer.Add(logo_widget, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT, 14)

        brand_stack = wx.BoxSizer(wx.VERTICAL)
        title_lbl = wx.StaticText(header, label="eg-lipi")
        tf = title_lbl.GetFont()
        tf.SetPointSize(16)
        tf.SetWeight(wx.FONTWEIGHT_BOLD)
        title_lbl.SetFont(tf)
        title_lbl.SetForegroundColour(wx.Colour(255, 255, 255))
        brand_stack.Add(title_lbl, 0, wx.BOTTOM, 2)

        sub_lbl = wx.StaticText(
            header,
            label=(
                f"v{__version__} • Emojis, Math && Special Characters, "
                f"Offline Hindi Typing && Translator • Unicode {self.service.unicode_version}"
            ),
        )
        sub_lbl.SetForegroundColour(wx.Colour(203, 213, 225))
        brand_stack.Add(sub_lbl, 0)
        h_sizer.Add(brand_stack, 1, wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM, 8)

        self.font_btn = wx.Button(header, label="Emoji Font")
        self.font_btn.Bind(wx.EVT_BUTTON, self._on_open_font_dialog)
        h_sizer.Add(self.font_btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 14)

        header.SetSizer(h_sizer)
        root.Add(header, 0, wx.EXPAND)

        # Compact Menu Strip directly below Branding Header
        menu_strip = wx.Panel(self.root_panel, name=PRESERVE_THEME_NAME)
        menu_strip.SetBackgroundColour(_MENU_STRIP_BG)
        ms_sizer = wx.BoxSizer(wx.HORIZONTAL)
        for name, menu in self._menus.items():
            btn = wx.Button(menu_strip, label=f"  {name}  ", style=wx.BORDER_NONE)
            btn.SetMinSize((64, 28))
            btn.SetBackgroundColour(_MENU_STRIP_BG)
            btn.SetForegroundColour(DARK_FG)
            btn.Bind(
                wx.EVT_BUTTON,
                lambda _e, b=btn, m=menu: b.PopupMenu(m, 0, b.GetSize().GetHeight()),
            )
            ms_sizer.Add(btn, 0, wx.LEFT | wx.RIGHT | wx.TOP | wx.BOTTOM, 4)
        menu_strip.SetSizer(ms_sizer)
        root.Add(menu_strip, 0, wx.EXPAND)
        root.Add(wx.StaticLine(self.root_panel), 0, wx.EXPAND)

        self.font_banner = wx.Panel(self.root_panel, name=PRESERVE_THEME_NAME)
        self.font_banner.SetBackgroundColour(wx.Colour(254, 243, 199))
        fb_sizer = wx.BoxSizer(wx.HORIZONTAL)
        fb_lbl = wx.StaticText(
            self.font_banner,
            label="No emoji font detected on your system. Emojis may appear as boxes or monochrome.",
        )
        fb_lbl.SetForegroundColour(wx.Colour(146, 64, 14))
        fb_sizer.Add(fb_lbl, 1, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 8)
        fb_btn = wx.Button(self.font_banner, label="Install Emoji Font")
        fb_btn.Bind(wx.EVT_BUTTON, self._on_open_font_dialog)
        fb_sizer.Add(fb_btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        self.font_banner.SetSizer(fb_sizer)
        root.Add(self.font_banner, 0, wx.EXPAND)

        toolbar = wx.BoxSizer(wx.HORIZONTAL)
        for key, label in (
            ("emoji", "😀 Emojis"),
            ("symbol", "∑ Math && Special"),
            ("hindi", "अ Hindi Typing"),
            ("translate", "🔄 Translator"),
        ):
            btn = wx.ToggleButton(self.root_panel, label=label)
            btn.SetValue(key == self._active_mode)
            btn.Bind(wx.EVT_TOGGLEBUTTON, lambda _e, k=key: self._set_mode(k))
            toolbar.Add(btn, 0, wx.RIGHT, 4)
            self._mode_buttons[key] = btn

        self.search_ctrl = wx.SearchCtrl(self.root_panel)
        self.search_ctrl.SetDescriptiveText("Search (Ctrl+F)...")
        self.search_ctrl.Bind(wx.EVT_TEXT, lambda _e: self._on_filter_changed())
        toolbar.Add(self.search_ctrl, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT, 8)

        self.skin_check = wx.CheckBox(self.root_panel, label="Skin tones")
        self.skin_check.Bind(wx.EVT_CHECKBOX, lambda _e: self._on_filter_changed())
        toolbar.Add(self.skin_check, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        self.count_lbl = wx.StaticText(self.root_panel, label="")
        toolbar.Add(self.count_lbl, 0, wx.ALIGN_CENTER_VERTICAL)

        root.Add(toolbar, 0, wx.EXPAND | wx.ALL, 8)
        root.Add(wx.StaticLine(self.root_panel), 0, wx.EXPAND)

        self.workspace = wx.Panel(self.root_panel)
        self._ws_sizer = wx.BoxSizer(wx.VERTICAL)
        self.picker_panel = WxPickerPanel(
            self.workspace,
            self.service,
            self._copy_to_clipboard,
            lambda scope, count: self.count_lbl.SetLabel(f"{scope}: {count}"),
        )
        self._ws_sizer.Add(self.picker_panel, 1, wx.EXPAND)
        self.workspace.SetSizer(self._ws_sizer)

        root.Add(self.workspace, 1, wx.EXPAND)
        self.root_panel.SetSizer(root)

    def _apply_font_status(self, status: FontStatus) -> None:
        self._font_status = status
        if status.installed:
            self.font_banner.Hide()
            self.font_btn.SetLabel(f"Font: {status.active_family or 'Installed'}")
        else:
            self.font_banner.Show()
            self.font_btn.SetLabel("Install Font!")
        self.root_panel.Layout()

    def _on_filter_changed(self) -> None:
        self.picker_panel.set_filter(self.search_ctrl.GetValue(), self.skin_check.GetValue())

    def _on_menu_copy(self, _event) -> None:
        """Route Ctrl+C / Copy menu cleanly to the focused text box or active workspace."""
        focus = wx.Window.FindFocus()
        if isinstance(focus, wx.TextEntry) and focus.CanCopy():
            focus.Copy()
            return
        if self._active_mode == "hindi" and self._hindi_panel is not None:
            self._hindi_panel._on_copy(None)
            return
        if self._active_mode == "translate" and self._translator_panel is not None:
            self._translator_panel._on_copy_output(None)
            return
        self.picker_panel.copy_selected()

    def _copy_to_clipboard(
        self,
        text: str,
        record_recent: bool = True,
        kind: str | None = None,
    ) -> None:
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.SetData(wx.TextDataObject(text))
                wx.TheClipboard.Flush()
            finally:
                wx.TheClipboard.Close()
        if record_recent:
            self.service.recent.add(text, mode=kind or self._active_mode)
        self.history_store.record(text, kind=kind or self._active_mode)

    def _on_toggle_system_tray(self, _event) -> None:
        enabled = self.tray_menu_item.IsChecked()
        self.settings_store.update(system_tray=enabled)
        self._sync_tray_icon()

    def _sync_tray_icon(self) -> None:
        enabled = self.settings_store.current.system_tray
        if enabled and self._tray_icon is None:
            self._tray_icon = WxTrayIcon(
                on_toggle_window=self._toggle_window_visibility,
                on_exit=self._exit_app,
            )
        elif not enabled and self._tray_icon is not None:
            self._tray_icon.RemoveIcon()
            self._tray_icon.Destroy()
            self._tray_icon = None

    def set_font_size(self, size: int, *, persist: bool = True) -> int:
        """Apply and optionally persist bounded font size (MIN_FONT_SIZE..MAX_FONT_SIZE)."""
        clamped = clamp_font_size(size)
        if persist:
            self.settings_store.update(font_size=clamped)
        self.picker_panel.set_font_size(clamped)
        if self._hindi_panel is not None:
            self._hindi_panel.set_font_size(clamped)
        if self._translator_panel is not None:
            self._translator_panel.set_font_size(clamped)
        item = self._font_menu_items.get(clamped)
        if item is not None:
            item.Check(True)
        return clamped

    def _on_set_history_limit(self, limit_mb: int) -> None:
        updated = self.settings_store.update(history_limit_mb=limit_mb)
        self.history_store.set_limit_mb(updated.history_limit_mb)

    def _on_open_history(self, _event) -> None:
        with WxHistoryDialog(
            self,
            self.history_store,
            lambda txt, kind: self._copy_to_clipboard(txt, False, kind=kind),
        ) as dlg:
            dlg.ShowModal()

    def _toggle_window_visibility(self) -> None:
        if self.IsShown():
            self.Hide()
        else:
            self.Show()
            self.Raise()

    def _exit_app(self) -> None:
        self._force_exit = True
        self.Close()

    def _set_mode(self, mode_key: str) -> None:
        self._active_mode = mode_key
        for k, btn in self._mode_buttons.items():
            btn.SetValue(k == mode_key)

        is_picker = mode_key in ("emoji", "symbol")
        self.search_ctrl.Show(is_picker)
        self.count_lbl.Show(is_picker)
        self.skin_check.Show(mode_key == "emoji")

        self.picker_panel.Show(is_picker)
        if mode_key == "hindi":
            self.hindi_panel.Show(True)
        elif self._hindi_panel is not None:
            self._hindi_panel.Hide()

        if mode_key == "translate":
            self.translator_panel.Show(True)
            self.translator_panel.refresh_state()
        elif self._translator_panel is not None:
            self._translator_panel.Hide()

        if is_picker:
            self.picker_panel.configure_mode(
                mode_key, self.search_ctrl.GetValue(), self.skin_check.GetValue()
            )

        self.workspace.Layout()
        self.root_panel.Layout()

    def _on_open_font_dialog(self, _event) -> None:
        with WxFontInstallerDialog(self, self._font_status, self._apply_font_status) as dlg:
            dlg.ShowModal()

    def build_about_info(self) -> object:
        """Build structured About metadata including icon, version, storage mode, and license."""
        storage_mode = "Portable (./data)" if is_portable_mode() else "Standard OS"
        description = (
            "Portable cross-platform desktop utility for Unicode Emojis, "
            "Math & Special Characters, Offline Hindi Typing (with Akshar Board), "
            "and 100% Offline Neural Translation.\n\n"
            f"Unicode: {self.service.unicode_version}\n"
            f"Toolkit: wxPython {wx.version()}\n"
            f"Storage: {storage_mode}"
        )
        if wx_adv is None:
            return {
                "name": "eg-lipi",
                "version": __version__,
                "description": description,
                "copyright": "Copyright 2026 eg-lipi Authors",
                "license": "Apache License 2.0",
                "website": "https://eg1.in",
            }
        info = wx_adv.AboutDialogInfo()
        icon = load_wx_app_icon(64)
        if icon is not None and icon.IsOk():
            info.SetIcon(icon)
        info.SetName("eg-lipi")
        info.SetVersion(__version__)
        info.SetDescription(description)
        info.SetWebSite("https://eg1.in", "https://eg1.in")
        info.SetCopyright("Copyright 2026 eg-lipi Authors")
        info.SetLicense(
            "Licensed under the Apache License, Version 2.0.\n"
            "See LICENSE and NOTICE distributed with eg-lipi for full terms and attributions."
        )
        return info

    def _on_about(self, _event) -> None:
        info = self.build_about_info()
        if wx_adv is not None and isinstance(info, wx_adv.AboutDialogInfo):
            wx_adv.AboutBox(info, self)
            return
        wx.MessageBox(
            f"eg-lipi v{__version__}\n\n{info['description']}\n\n{info['copyright']} • {info['license']}",
            "About eg-lipi",
            wx.OK | wx.ICON_INFORMATION,
            self,
        )

    def _on_close(self, event: wx.CloseEvent) -> None:
        tray_ready = self._tray_icon is not None and self._tray_icon.is_available()
        if self.settings_store.current.system_tray and tray_ready and not self._force_exit:
            if event.CanVeto():
                event.Veto()
            self.Hide()
            return
        if self._tray_icon is not None:
            self._tray_icon.RemoveIcon()
            self._tray_icon.Destroy()
            self._tray_icon = None
        self.picker_panel.cleanup()
        if self._hindi_panel is not None:
            self._hindi_panel.cleanup()
        if self._translator_panel is not None:
            self._translator_panel.cleanup()
        event.Skip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="eg-lipi — Cross-Platform wxPython Emoji, Math, Hindi & Offline Translator"
    )
    parser.add_argument(
        "--version",
        "-V",
        action="store_true",
        help="Print eg-lipi version and exit",
    )
    parser.add_argument(
        "--portable",
        action="store_true",
        help="Store user data (recent history, language packs) inside ./data/",
    )
    parser.add_argument(
        "--simulate-no-font",
        action="store_true",
        help="Simulate missing emoji font to preview the font-install prompt",
    )
    args, _ = parser.parse_known_args(argv)

    if args.version:
        if sys.stdout is not None:
            print(f"eg-lipi {__version__}")
        return 0
    if args.portable:
        enable_portable_mode(True)

    app = wx.App(False)
    frame = WxEmojiPickerFrame(simulate_no_font=args.simulate_no_font)
    frame.Show()
    app.MainLoop()
    return 0
