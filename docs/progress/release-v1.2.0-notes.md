# eg-lipi v1.2.0 Release Notes

**Release Date:** 2026-12-24  
**Version:** `1.2.0` (single-source [`VERSION`](../../VERSION))

---

## Highlights

- **Rule-Based Indian-English (Hinglish) G2P Engine:** Offline transliteration now logically handles unstressed English prefixes/suffixes (`con-`, `com-`, `in-`, `semi-`, `sub-`, `-ctor`, `-tor`, `-sor`, `-ter`, `-der`, `-ker`, `-per`, `-ber`, `-ner`, `-ver`, `-ger`, `-ser`, `-ler`, `-fer`, `-tion`, `-sion`, `-ment`, `-ing`), schwa reduction, retroflex `t`/`d`, and double-consonant collapsing (e.g., `conductor → कंडक्टर`, `inductor → इंडक्टर`, `semiconductor → सेमीकंडक्टर`, `stand → स्टैंड`, `clear → क्लियर`).
- **Smarter Offline Hindi Typing & Suggestions:**
  - Caret-aware **8-item** pooled suggestions (`Alt+1..8`) that update as you move or click inside any word, with the original English word available as the last option for Hinglish typing.
  - Fixed `ng → ंग` / `ny → न्य` nasals, compound place suffixes (`pur`, `poor`, `garh`, `nagar`, `ganj`, `dham`, `nath`, etc.), context-aware hard/soft `c`, `.n` anusvara, `sh → ष`, Natva (`षण`), final-`ा` dropping, and ALL-CAPS / Title-Case normalization.
  - Added curated offline lexicons for everyday Hinglish loanwords, Indian-English terms, and Indian states/cities/districts (e.g., `dungarpur → डूंगरपुर`, `doctor → डॉक्टर`, `upanishad → उपनिषद`).
- **Built-in Typing Help & Resizable Dialogs:**
  - Added a **`? Typing Help`** dialog and **`Typing Guide (?)`** tab inside the Akshar Board with crisp two-column native Devanagari rendering and per-Akshar phonetic key hints on button tooltips.
  - Enabled resizing and maximize buttons across the Typing Guide, Emoji Font Setup, and Rotating Copy History dialogs.
  - Simplified the Hindi input placeholder (`Type Hinglish here (e.g. namaste)...`) and removed the redundant suggestion-bar placeholder.
- **Security, Data Safety & Rollback:**
  - Backup-and-restore rollback on failed language-pack installs or upgrades, atomic writes for `index_cache.json` and `recent.json`, and containment validation in `uninstall_package()`.
  - HTTPS-only redirect handler and safe `Content-Length` parsing in `net.py`.
  - Streaming zip-bomb protection (counting actual decompressed bytes) and explicit absolute/drive-letter path rejection in `safe_extract_zip()`.
  - UTF-8 subprocess decoding in font detection, accurate Windows font registration types, timeout & error details in system font install, and `WxFontInstallerDialog` closed-state lifecycle guards.
- **Performance & UX Optimizations:**
  - `O(1)` append-on-write rotating history store (`collections.deque`) with binary-search JSON truncation.
  - Precomputed lowercase search index for emoji/symbol filtering and `RefreshRect()` cell-level hover repainting.
  - Cached installed-pack metadata and bounded **LRU model cache** (default 2 models) with `unload_models()`.
  - Separate backward-compatible `emoji` and `symbol` buckets in `recent.json`, preserved original `entry.kind` when re-copying from History, preserved Translator language choices across tab switches, Translator **Clear** button, `Ctrl+Enter` shortcut, text + language swap, pack removal confirmation, numeric download progress gauge, and source-language-aware verification samples.
  - System tray double-toggle fix, lazy menu IDs, tray availability check before hiding on close, and `Ctrl++` / numpad / `Ctrl+0` zoom shortcuts.
- **Documentation & Build Improvements:**
  - Updated [`README.md`](../../README.md) with full per-OS **Installation**, **Uninstallation** (including user data & downloaded emoji font cleanup), and **Build from Source** instructions.
  - Dynamic Unicode version and `Installed-Size` in `.deb` packaging, macOS `_prune_bloat` support, and CI verification keeping the `README.md` version badge synced with `VERSION`.

---

## Testing

- Expanded automated unit and GUI test suite to **48 tests** (including exhaustive Hindi transliteration, Indian-English G2P, `sh → ष`, caret-aware suggestions, security/rollback, LRU cache, and wxPython UI regression tests).
- All **48 tests pass** (`python3` + `/usr/bin/python3` GUI tests), along with CI version-sync and no-hardcoded-path checks.

---

## Assets

Standard (with offline neural translator runtime) and Lite editions are built by the release workflow:
- **Windows (x64):** `-setup.exe`, `-lite-setup.exe`, `-portable.zip`, `-lite-portable.zip`
- **Linux (x64 / amd64):** `-setup.deb`, `-lite-setup.deb`, `-portable.tar.gz`, `-lite-portable.tar.gz`
- **macOS (arm64):** `-setup.dmg`, `-lite-setup.dmg`, `-portable.zip`, `-lite-portable.zip`
- Checksums: `SHA256SUMS.txt`
