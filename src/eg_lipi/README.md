# `eg_lipi` Package

Modular core services and UI backends kept small and easy to read.

## Core Modules

| File | Purpose |
| :--- | :--- |
| [__init__.py](./__init__.py) | Public package metadata (`__version__`) |
| [version.py](./version.py) | Single-source-of-truth version loader reading [VERSION](../../VERSION) |
| [paths.py](./paths.py) | Portable, frozen-bundle & OS-standard path resolution (`--portable`, `.portable`, `EG_LIPI_DATA_DIR`) |
| [settings.py](./settings.py) | Persisted dark-theme preferences, system tray toggle, bounded font size (`10–28px`), history cap |
| [history_store.py](./history_store.py) | Size-limited FIFO rotating copy history (`1, 2, 5, 10, 20, 50 MB` max) |
| [net.py](./net.py) | HTTPS-only downloads, byte limits, atomic `.part` writes |
| [emoji_data.py](./emoji_data.py) | Dataset loader, filter engine, `RecentStore` |
| [picker_service.py](./picker_service.py) | Shared `PickerService` controller used by the unified wxPython UI |
| [font_detector.py](./font_detector.py) | Cross-platform emoji font & package manager detection |
| [font_installer.py](./font_installer.py) | User-level & elevated Linux emoji font installation |
| [font_manager.py](./font_manager.py) | Public facade re-exporting font detection & installation APIs |
| [hindi_lexicon.py](./hindi_lexicon.py) | Phonetic character maps, everyday Hindi lexicon, `HINDI_AKSHAR_BOARD` |
| [transliterator.py](./transliterator.py) | Offline Hindi phonetic transliteration & word suggestion engine |
| [translator_models.py](./translator_models.py) | Translation pack models, HTTPS index parser, safe zip extractor |
| [translator.py](./translator.py) | `OfflineTranslatorManager` (on-demand download, verify, offline inference) |

## UI Package

| Package | Toolkit | README |
| :--- | :--- | :--- |
| `ui_wx/` | wxPython (unified cross-platform GUI for Windows, macOS, and Linux GTK 3) | [ui_wx/README.md](./ui_wx/README.md) |
