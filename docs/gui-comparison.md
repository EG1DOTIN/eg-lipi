# Unified Cross-Platform GUI Architecture

EG-Lipi uses **wxPython** ([ui_wx](../src/eg_lipi/ui_wx/README.md)) as its single unified GUI across **Windows, macOS, and Linux** — eliminating duplicate UI layers while rendering natively on every platform.

## Platform Backing

| Platform | Native Toolkit Under `wxPython` | Color Emojis & Devanagari |
| :--- | :--- | :--- |
| **Windows** | Win32 native controls (`pip install wxPython`) | Full color (`Segoe UI Emoji`) + native shaping |
| **macOS** | Cocoa native controls (`pip install wxPython`) | Full color (`Apple Color Emoji`) + native shaping |
| **Linux** | **GTK 3** (`wxGTK3` via `python3-wxgtk4.0` or Ubuntu wheel) | Full color (`Noto Color Emoji` + Pango/Cairo) |

## Startup Flow

```mermaid
flowchart TD
    Start["main.py"] --> HasWx{"wxPython importable?"}
    HasWx -->|"Yes"| UseWx["Launch ui_wx (WxEmojiPickerFrame)"]
    HasWx -->|"No (Linux venv)"| SysPy{"System python3 has wx?"}
    SysPy -->|"Yes"| Reexec["os.execv to system python3 + attach .venv"]
    SysPy -->|"No"| Prompt["Show clear OS wxPython install command"]
```
