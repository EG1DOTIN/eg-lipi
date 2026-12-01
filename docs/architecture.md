# Architecture & Logic Flows

## High-Level Design

eg-lipi separates **small, single-purpose domain services** from the unified cross-platform **wxPython UI** ([ui_wx](../src/eg_lipi/ui_wx/README.md)) through [PickerService](../src/eg_lipi/picker_service.py).

```mermaid
flowchart TD
    Entry["main.py (--portable, --version, --simulate-no-font)"] --> Paths["paths.py (Portable / OS data dirs)"]
    Entry --> WX["ui_wx (WxEmojiPickerFrame)"]

    WX --> Service["picker_service.py (PickerService)"]

    Service --> Data["emoji_data.py + assets/*.json"]
    WX --> FontMgr["font_detector.py + font_installer.py"]
    WX --> Hindi["transliterator.py + hindi_lexicon.py"]
    WX --> Trans["translator.py + translator_models.py"]
    WX --> State["settings.py + history_store.py + tray.py"]

    FontMgr --> Net["net.py (HTTPS-only downloader)"]
    Trans --> Net
```

## Module & Class Inventory

| Module | Primary Classes / Functions | Responsibility |
| :--- | :--- | :--- |
| [main.py](../main.py) | `main` | CLI flags (`--portable`, `--version`), `.venv` attachment, Linux system-wx handoff |
| [version.py](../src/eg_lipi/version.py) | `get_version`, `__version__` | Single-source-of-truth version loader reading [VERSION](../VERSION) |
| [paths.py](../src/eg_lipi/paths.py) | `enable_portable_mode`, `get_app_data_dir`, `get_user_fonts_dir` | Relative/frozen asset paths, icon paths, and portable/OS-standard writable storage |
| [settings.py](../src/eg_lipi/settings.py) | `AppSettings`, `SettingsStore`, `clamp_font_size` | Dark-theme preferences, system tray toggle, bounded font size (`10–28px`), history limit |
| [history_store.py](../src/eg_lipi/history_store.py) | `HistoryEntry`, `RotatingHistoryStore` | Size-limited FIFO rotating copy history (`1–50 MB` max) |
| [net.py](../src/eg_lipi/net.py) | `validate_https_url`, `fetch_https_text`, `download_https_file` | HTTPS-only downloads, byte limits, atomic `.part` file replacement |
| [emoji_data.py](../src/eg_lipi/emoji_data.py) | `CharEntry`, `CharCategory`, `RecentStore`, `filter_chars` | Loads [emoji_data.json](../assets/emoji_data.json) & [special_chars.json](../assets/special_chars.json) |
| [picker_service.py](../src/eg_lipi/picker_service.py) | `PickerService` | Shared category tab generation, search filtering, recent lookup |
| [font_detector.py](../src/eg_lipi/font_detector.py) | `FontStatus`, `detect_emoji_fonts`, `detect_package_manager` | Cross-platform emoji font & package manager detection |
| [font_installer.py](../src/eg_lipi/font_installer.py) | `install_user_emoji_font`, `install_system_emoji_font` | User-level & whitelisted Linux font installation |
| [hindi_lexicon.py](../src/eg_lipi/hindi_lexicon.py) | `VOWELS`, `CONSONANTS`, `COMMON_WORDS`, `HINDI_AKSHAR_BOARD` | Phonetic tables, everyday lexicon, Akshar virtual board data |
| [transliterator.py](../src/eg_lipi/transliterator.py) | `transliterate_to_hindi`, `suggest_hindi_words` | Offline Roman-to-Devanagari typing and ranked suggestions |
| [translator_models.py](../src/eg_lipi/translator_models.py) | `AvailablePackage`, `InstalledPackage`, `safe_extract_zip` | Pack dataclasses, index parser, zip-slip/symlink/zip-bomb guard |
| [translator.py](../src/eg_lipi/translator.py) | `OfflineTranslatorManager`, `is_engine_available` | On-demand downloads, verification, offline direct/pivot translation |
