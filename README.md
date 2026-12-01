# <img src="assets/icons/eg-lipi.png" alt="eg-lipi" width="40" align="absmiddle" /> eg-lipi

[![Version](https://img.shields.io/badge/version-1.1.0-2563eb.svg)](./VERSION)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-16a34a.svg)](./LICENSE)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-475569.svg)](#-quick-start)
[![Offline Core](https://img.shields.io/badge/offline-100%25%20local%20core-0f766e.svg)](./docs/security-and-privacy.md)

**One lightweight, portable desktop utility for Unicode emojis, mathematical & special characters, offline phonetic Hindi typing, and 100% offline neural translation.**

[Features](#-key-features) • [Screenshots](#-screenshots) • [Quick Start](#-quick-start) • [Portable Mode](#-portable-mode) • [Documentation](#-documentation) • [License](#-license)

---

## 📸 Screenshots

![eg-lipi Emoji Picker](docs/screenshots/emoji-picker.png)

| Offline Hindi Typing (`namaste` → `नमस्ते` + Akshar Board) | Math & Special Characters (929 Symbols) |
| :---: | :---: |
| ![eg-lipi Hindi Typing](docs/screenshots/hindi-typing.png) | ![eg-lipi Math and Special Symbols](docs/screenshots/math-symbols.png) |

---

## ✨ Key Features

| Module | Capability | Privacy & Offline Support |
| :--- | :--- | :--- |
| **😀 Emojis** | **1,906** base emojis (**3,781** with skin tones) across 9 Unicode 16.0 categories + `Recent` & `All`, search by name or `U+XXXX` codepoint | **100% Offline** |
| **∑ Math & Special** | **929** curated non-alphabet symbols (`Math & Logic`, `Arrows`, `Currency & Units`, `Punctuation`, `Shapes & UI`, `Box & Blocks`) | **100% Offline** |
| **अ Hindi Typing** | Phonetic Roman → Devanagari (`namaste` → `नमस्ते`), ranked word suggestions (`1..N` + click overrides), and interactive **Hindi Akshar Board** | **100% Offline** |
| **🔄 Translator** | On-demand Argos `.argosmodel` packs powered by lightweight `ctranslate2` + `sentencepiece` (direct & 2-hop English pivot, ~44 MB runtime vs ~3–5 GB full PyTorch stacks) | **Online only to download packs; 100% Offline to translate** |
| **🔤 Font Setup** | Detects installed emoji fonts and installs **Noto Color Emoji** per-user, via system package manager (`pkexec`), or from local `.ttf`/`.otf`/`.ttc` files | **Local install offline; download over HTTPS** |
| **⚙️ Tray, History & UI** | Dark slate theme, bounded font scaling (`10–28px`), optional **System Tray** mode (stays running on close until right-click Exit), and **1–50 MB FIFO rotating copy history** | **100% Local (`settings.json`, `history.jsonl`)** |

---

## 🚀 Quick Start

### Option 1: Prebuilt Setups & Portable Releases (Windows, macOS, Linux)

Download either the **Native Setup** or **Zero-Install Portable** bundle from [GitHub Releases](https://github.com/EG1DOTIN/eg-lipi/releases) (**Standard** with offline translation runtime, or smaller **Lite** without it):

- **Native Setups:** Windows Inno Setup (`-setup.exe`), Linux Debian/Ubuntu (`-setup.deb` → `sudo apt install ./eg-lipi-*.deb`), macOS (`-setup.dmg`).
- **Portable Archives:** Extract anywhere (including a USB drive) and launch `eg-lipi.exe` / `eg-lipi.app` / `./eg-lipi`. Portable archives ship with `.portable`, keeping recent history and downloaded packs inside `./data/`.

### Option 2: Run from Source

```bash
# 1. Install dependencies
# Windows / macOS:
pip install -r requirements.txt

# Linux (Debian / Ubuntu):
sudo apt install python3-wxgtk4.0 fontconfig
pip install ctranslate2 sentencepiece

# 2. Launch eg-lipi
python3 main.py
```

### Useful CLI Flags

```bash
python3 main.py --portable          # Store recent items & language packs inside ./data/
python3 main.py --version           # Print single-source version and exit
python3 main.py --simulate-no-font  # Preview missing-emoji-font prompt
```

---

## 🧳 Portable Mode

eg-lipi supports three writable storage modes (details in [Security, Privacy & Portability](./docs/security-and-privacy.md)):

1. **Portable Folder Mode** (`--portable`, `EG_LIPI_PORTABLE=1`, or `.portable` marker beside the executable) → `./data/`
2. **Custom Directory** (`EG_LIPI_DATA_DIR=/path/to/dir`) → custom path
3. **Standard OS Mode** (default when running from source without `.portable`) → OS-native app data folder

---

## 🗂️ Project Structure

```text
.
├── main.py                         # Entry point (--portable, --version, --simulate-no-font)
├── VERSION                         # Single source of truth for app version (SemVer)
├── LICENSE                         # Apache License 2.0
├── NOTICE                          # Attribution & third-party component notices
├── pyproject.toml                  # PEP 621 metadata reading VERSION dynamically
├── requirements.txt                # wxPython + ctranslate2 + sentencepiece
├── .github/workflows/              # CI tests & cross-platform portable executable releases
├── assets/                         # Bundled Unicode 16.0 JSON datasets & app icons
├── docs/                           # Architecture, Hindi/Translator & security guides
├── scripts/                        # Cross-platform portable PyInstaller & icon builders
├── src/eg_lipi/                    # Core services & unified wxPython UI
│   └── ui_wx/                      # Unified cross-platform wxPython UI
└── tests/                          # Automated unit, security & UI tests
```

Subdirectory guides: [assets/README.md](./assets/README.md) • [docs/README.md](./docs/README.md) • [src/eg_lipi/README.md](./src/eg_lipi/README.md) • [ui_wx/README.md](./src/eg_lipi/ui_wx/README.md) • [tests/README.md](./tests/README.md)

---

## 📚 Documentation

- [Documentation Hub](./docs/README.md)
- [Architecture & Logic Flows](./docs/architecture.md)
- [Unified Cross-Platform GUI Architecture](./docs/gui-comparison.md)
- [Hindi Typing & Offline Translator Guide](./docs/hindi-and-translator.md)
- [Security, Privacy & Portability](./docs/security-and-privacy.md)

---

## 🧪 Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## 📄 License

Licensed under the [Apache License 2.0](./LICENSE). See [NOTICE](./NOTICE) and [THIRD_PARTY_LICENSES.txt](./THIRD_PARTY_LICENSES.txt) for copyright attribution, third-party license texts, and trademark notices.
