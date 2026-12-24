# <img src="assets/icons/eg-lipi.png" alt="eg-lipi" width="40" align="absmiddle" /> eg-lipi

[![Version](https://img.shields.io/badge/version-1.2.0-2563eb.svg)](./VERSION)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-16a34a.svg)](./LICENSE)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-475569.svg)](#-installation)
[![Offline Core](https://img.shields.io/badge/offline-100%25%20local%20core-0f766e.svg)](./docs/security-and-privacy.md)

**One lightweight, portable desktop utility for Unicode emojis, mathematical & special characters, offline phonetic Hindi typing, and 100% offline neural translation.**

[Features](#-key-features) • [Screenshots](#-screenshots) • [Installation](#-installation) • [Uninstallation](#-uninstallation) • [Build from Source](#-build-from-source) • [Portable Mode](#-portable-mode) • [Tests](#-tests) • [Documentation](#-documentation) • [License](#-license)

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
| **😀 Emojis** | **1,906** base emojis (**3,781** with skin tones) across 9 Unicode 16.0 categories + per-mode `Recent` & `All`, pre-indexed search by name or `U+XXXX` codepoint | **100% Offline** |
| **∑ Math & Special** | **929** curated non-alphabet symbols (`Math & Logic`, `Arrows`, `Currency & Units`, `Punctuation`, `Shapes & UI`, `Box & Blocks`) with separate `Recent` history | **100% Offline** |
| **अ Hindi Typing** | Phonetic Roman → Devanagari (`namaste` → `नमस्ते`), pooled word suggestions (`Alt+1..6` + click overrides), `.n` anusvara support, and interactive **Hindi Akshar Board** | **100% Offline** |
| **🔄 Translator** | On-demand Argos `.argosmodel` packs powered by lightweight `ctranslate2` + `sentencepiece` (direct & 2-hop English pivot, `Ctrl+Enter` translate, swap text & languages, Clear, LRU model cache, safe rollback on failed verify) | **Online only to download packs; 100% Offline to translate** |
| **🔤 Font Setup** | Detects installed emoji fonts and installs **Noto Color Emoji** per-user, via system package manager (`pkexec`), or from local `.ttf`/`.otf`/`.ttc` files | **Local install offline; download over HTTPS** |
| **⚙️ Tray, History & UI** | Dark slate theme, bounded font scaling (`10–28px`, `Ctrl++`/`Ctrl+-`/`Ctrl+0`), optional **System Tray** mode (when tray is available), and **1–50 MB FIFO rotating copy history** | **100% Local (`settings.json`, `history.jsonl`, `recent.json`)** |

---

## 📦 Installation

### Option 1: Prebuilt Native Setups & Portable Releases

Download artifacts from [GitHub Releases](https://github.com/EG1DOTIN/eg-lipi/releases) in either edition:
- **Standard** — includes the offline neural translation runtime (`ctranslate2` + `sentencepiece`).
- **Lite** (`-lite-`) — smaller bundle without the offline translation runtime.

#### Windows (x64)
- **Native Setup:** Run `eg-lipi-v<version>-windows-x64-setup.exe` (or `-lite-setup.exe`) and follow the Inno Setup wizard. Supports per-user or system-wide install and optional desktop shortcut.
- **Portable:** Extract `eg-lipi-v<version>-windows-x64-portable.zip` anywhere (including a USB drive) and run `eg-lipi.exe`.

#### Linux (x64)
- **Debian / Ubuntu (`.deb`):**
  ```bash
  sudo apt install ./eg-lipi-v<version>-linux-amd64-setup.deb
  # Or Lite edition:
  sudo apt install ./eg-lipi-v<version>-linux-amd64-lite-setup.deb
  ```
  Installs into `/opt/eg-lipi`, adds `/usr/bin/eg-lipi`, and creates an application menu entry.
- **Portable (`.tar.gz`):**
  ```bash
  tar -xzf eg-lipi-v<version>-linux-x64-portable.tar.gz
  ./eg-lipi/eg-lipi
  ```

#### macOS (arm64)
- **Native Setup (`.dmg`):** Open `eg-lipi-v<version>-macos-arm64-setup.dmg` (or `-lite-setup.dmg`) and drag `eg-lipi.app` into **Applications**.
- **Portable (`.zip`):** Extract `eg-lipi-v<version>-macos-arm64-portable.zip` and launch `eg-lipi.app`. Data stays in `./data/` beside `eg-lipi.app` when `.portable` is present.

> **Note:** Portable archives ship with a `.portable` marker file, keeping settings, history, recent items, and downloaded language packs inside `./data/`.

### Option 2: Install & Run from Source

Requires **Python 3.10+**.

```bash
git clone https://github.com/EG1DOTIN/eg-lipi.git
cd eg-lipi

# 1. Install dependencies
# Windows / macOS:
pip install -r requirements.txt

# Linux (Debian / Ubuntu):
sudo apt install python3-wxgtk4.0 fontconfig
pip install ctranslate2 sentencepiece

# Linux (Fedora):
# sudo dnf install python3-wxpython4 fontconfig && pip install ctranslate2 sentencepiece

# Linux (Arch):
# sudo pacman -S python-wxpython fontconfig && pip install ctranslate2 sentencepiece

# 2. Launch eg-lipi
python3 main.py
```

*(Optional)* Install as a local package via PEP 621 metadata:

```bash
pip install --no-build-isolation .
eg-lipi
```

### Useful CLI Flags

```bash
python3 main.py --portable          # Store settings, history & language packs inside ./data/
python3 main.py --version           # Print single-source version and exit
python3 main.py --simulate-no-font  # Preview missing-emoji-font prompt
```

---

## 🗑️ Uninstallation

### 1. Remove the Application

#### Windows
- **Native Setup:** Open **Settings → Apps → Installed apps**, select **eg-lipi**, and click **Uninstall** (or run the uninstaller from the Start Menu group).
- **Portable:** Delete the extracted `eg-lipi` folder.

#### Linux
- **Debian / Ubuntu (`.deb`):**
  ```bash
  sudo apt remove eg-lipi
  # Optional: purge package metadata
  sudo apt purge eg-lipi
  ```
- **Portable:** Delete the extracted `eg-lipi` folder.

#### macOS
- **Native Setup / Portable:** Drag `eg-lipi.app` from **Applications** (or its portable folder) to the **Trash**.

#### Installed from Source
```bash
pip uninstall eg-lipi
# Delete the cloned repository folder if no longer needed
```

### 2. Remove User Data (Settings, History & Language Packs)

Uninstalling the app leaves user data intact in case you reinstall. To remove everything cleanly:

| Storage Mode | Location |
| :--- | :--- |
| **Windows (Standard)** | `%LOCALAPPDATA%\eg-lipi` |
| **macOS (Standard)** | `~/Library/Application Support/eg-lipi` |
| **Linux (Standard)** | `${XDG_DATA_HOME:-~/.local/share}/eg-lipi` |
| **Portable Mode** | `<eg-lipi-folder>/data` |
| **Custom Directory** | The path set in `EG_LIPI_DATA_DIR` |

Example commands:

```bash
# Linux (Standard)
rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/eg-lipi"

# macOS (Standard)
rm -rf "$HOME/Library/Application Support/eg-lipi"
```

```powershell
# Windows PowerShell (Standard)
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\eg-lipi"
```

### 3. Optional: Remove Downloaded Emoji Font

If you used **Emoji Font Setup → Download & Install Noto Color Emoji (Current User)**:

- **Linux:**
  ```bash
  rm -f "${XDG_DATA_HOME:-$HOME/.local/share}/fonts/NotoColorEmoji.ttf"
  rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/fontconfig/conf.d/01-eg-lipi.conf"
  fc-cache -f
  ```
- **macOS:** Delete `~/Library/Fonts/NotoColorEmoji.ttf`.
- **Windows:** Delete `%LOCALAPPDATA%\Microsoft\Windows\Fonts\NotoColorEmoji.ttf` and remove its entry under `HKCU\Software\Microsoft\Windows NT\CurrentVersion\Fonts` (or uninstall via **Settings → Personalization → Fonts**).

---

## 🛠️ Build from Source

All build scripts read the version directly from [`VERSION`](./VERSION) and write artifacts to `./release/`.

### Build Prerequisites

- **All platforms:** Python 3.10+, wxPython, and PyInstaller (`pip install pyinstaller`). For **Standard** builds, also install `ctranslate2` and `sentencepiece`.
- **Linux:** `dpkg-deb` (preinstalled on Debian/Ubuntu) to build `.deb` packages; system `python3-wxgtk4.0` or Ubuntu wheelhouse wxPython.
- **Windows:** [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`ISCC.exe`) to build `-setup.exe` installers.
- **macOS:** `hdiutil` and `codesign` (included with macOS / Xcode Command Line Tools) to build `.dmg` images.

### Build Portable Archives (`scripts/build_portable.py`)

```bash
# Standard edition (includes offline neural translator engine)
python3 scripts/build_portable.py --smoke-test

# Lite edition (omits ctranslate2, sentencepiece, numpy, yaml)
python3 scripts/build_portable.py --lite --smoke-test
```

Outputs:
- Windows: `release/eg-lipi-v<version>-windows-<arch>[-lite]-portable.zip`
- Linux: `release/eg-lipi-v<version>-linux-<arch>[-lite]-portable.tar.gz`
- macOS: `release/eg-lipi-v<version>-macos-<arch>[-lite]-portable.zip`

### Build Native OS Setups (`scripts/build_setup.py`)

```bash
# Standalone build (runs PyInstaller and packages the OS installer)
python3 scripts/build_setup.py --smoke-test
python3 scripts/build_setup.py --lite --smoke-test

# Faster chained build (reuses build/dist/eg-lipi from build_portable.py --keep-dist)
python3 scripts/build_portable.py --lite --keep-dist --smoke-test
python3 scripts/build_setup.py --lite --from-dist --smoke-test

python3 scripts/build_portable.py --keep-dist --smoke-test
python3 scripts/build_setup.py --from-dist --smoke-test
```

Outputs:
- Windows: `release/eg-lipi-v<version>-windows-<arch>[-lite]-setup.exe`
- Linux: `release/eg-lipi-v<version>-linux-amd64[-lite]-setup.deb` (or `arm64`)
- macOS: `release/eg-lipi-v<version>-macos-<arch>[-lite]-setup.dmg`

### Regenerate App Icons (Optional)

Requires `Pillow` and either `rsvg-convert` or ImageMagick `convert`:

```bash
python3 scripts/generate_icons.py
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
├── .github/workflows/pipeline.yml  # CI tests, version checks & cross-platform releases
├── assets/                         # Bundled Unicode 16.0 JSON datasets & app icons
├── docs/                           # Architecture, Hindi/Translator & security guides
├── scripts/
│   ├── build_portable.py           # Cross-platform PyInstaller portable archive builder
│   ├── build_setup.py              # Native .exe / .deb / .dmg setup installer builder
│   └── generate_icons.py           # SVG → PNG/ICO/ICNS icon exporter
├── src/eg_lipi/                    # Core services & unified wxPython UI
│   └── ui_wx/                      # Unified cross-platform wxPython UI
└── tests/                          # Automated unit, security & GUI tests
```

Subdirectory guides: [assets/README.md](./assets/README.md) • [docs/README.md](./docs/README.md) • [src/eg_lipi/README.md](./src/eg_lipi/README.md) • [ui_wx/README.md](./src/eg_lipi/ui_wx/README.md) • [tests/README.md](./tests/README.md)

---

## 🧪 Tests

```bash
# Run unit, security, transliterator, history & translator tests
python3 -m unittest discover -s tests -v

# On Linux, run with system Python (and xvfb-run when headless) to include wxPython GUI tests
xvfb-run -a /usr/bin/python3 -m unittest discover -s tests -v
```

---

## 📚 Documentation

- [Documentation Hub](./docs/README.md)
- [Architecture & Logic Flows](./docs/architecture.md)
- [Unified Cross-Platform GUI Architecture](./docs/gui-comparison.md)
- [Hindi Typing & Offline Translator Guide](./docs/hindi-and-translator.md)
- [Security, Privacy & Portability](./docs/security-and-privacy.md)

---

## 📄 License

Licensed under the [Apache License 2.0](./LICENSE). See [NOTICE](./NOTICE) and [THIRD_PARTY_LICENSES.txt](./THIRD_PARTY_LICENSES.txt) for copyright attribution, third-party license texts, and trademark notices.
