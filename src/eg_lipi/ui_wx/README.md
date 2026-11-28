# `ui_wx` — wxPython UI Package

Primary cross-platform GUI using native OS widgets (Win32 on Windows, Cocoa on macOS, GTK 3 on Linux).

| File | Class / Entry | Responsibility |
| :--- | :--- | :--- |
| [main_window.py](./main_window.py) | `WxEmojiPickerFrame`, `main` | Top branding header, compact menu strip, dark theme, lazy workspace switching |
| [tray.py](./tray.py) | `WxTrayIcon`, `load_wx_app_icon` | System tray icon (`Show/Hide` & right-click `Exit`) + app icon loader |
| [styles.py](./styles.py) | `apply_dark_theme` | Dark slate palette across wxPython panels and inputs |
| [history_dialog.py](./history_dialog.py) | `WxHistoryDialog` | Rotating history viewer, filter, re-copy & clear |
| [picker_panel.py](./picker_panel.py) | `EmojiGridCanvas`, `WxPickerPanel` | Category bar, virtualized zero-lag grid (`Arrow`/`Enter` keyboard nav), preview & copy |
| [font_dialog.py](./font_dialog.py) | `WxFontInstallerDialog` | Modal dialog for emoji font status & installation |
| [hindi_panel.py](./hindi_panel.py) | `WxHindiTypingPanel` | Offline Hindi typing, `Alt+1..6` word suggestions, resizable Akshar board |
| [translator_panel.py](./translator_panel.py) | `WxOfflineTranslatorPanel` | Offline translation workspace (From/To/Swap/Translate) |
| [pack_manager_panel.py](./pack_manager_panel.py) | `WxLanguagePackManagerPanel` | On-demand language pack fetch, download, verify, remove |
