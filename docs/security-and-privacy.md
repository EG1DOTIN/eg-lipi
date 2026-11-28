# Security, Privacy & Portability

## Privacy & 100% Portability

- **No hardcoded user paths:** All bundled assets ([assets/](../assets/README.md)) and source modules resolve relative to `Path(__file__).resolve()` via [paths.py](../src/eg_lipi/paths.py).
- **No telemetry or background network calls:** Network access occurs **only** when the user explicitly clicks:
  1. **Fetch Language List (Online)** or **Download & Verify** in the Translator panel.
  2. **Download & Install Noto Color Emoji** in the Font Setup dialog.
- **Portable Storage Modes:**

| Mode | Trigger | Writable Data Location |
| :--- | :--- | :--- |
| **Standard OS Mode** | Default (`python3 main.py`) | Linux: `$XDG_DATA_HOME/eg-lipi` (or `~/.local/share/eg-lipi`)<br>macOS: `~/Library/Application Support/eg-lipi`<br>Windows: `%LOCALAPPDATA%\eg-lipi` |
| **Portable Folder Mode** | `--portable`, `EG_LIPI_PORTABLE=1`, or `.portable` marker file | `./data/` beside the project root or portable executable (ideal for USB drives) |
| **Custom Directory** | `EG_LIPI_DATA_DIR=/custom/path` | Specified path |

---

## Security Controls Implemented

| Risk Area | Control | Implementation |
| :--- | :--- | :--- |
| **Unencrypted / MITM Downloads** | Strict **HTTPS-only** validation (`validate_https_url` rejects `http://`, `file://`, `ipfs://`, etc.) | [net.py](../src/eg_lipi/net.py) |
| **Unbounded Download / DoS** | Streaming chunk cap (`MAX_FONT_BYTES = 80 MiB`, `MAX_MODEL_ARCHIVE_BYTES = 500 MiB`, `10 MiB` JSON limit) + atomic `.part` rename | [net.py](../src/eg_lipi/net.py), [translator.py](../src/eg_lipi/translator.py) |
| **Zip-Slip Path Traversal** | Canonical `.resolve()` containment check on every archive member before extraction | `_safe_extract_zip` in [translator.py](../src/eg_lipi/translator.py) |
| **Zip Bombs & Symlink Attacks** | Rejects symlink entries (`stat.S_ISLNK`), caps member count (`500`) and uncompressed size (`1.5 GiB`) | `_safe_extract_zip` in [translator.py](../src/eg_lipi/translator.py) |
| **Malicious Metadata Paths** | Strict regex `^[A-Za-z0-9_-]{1,16}$` validation on `from_code` and `to_code` | `_validate_lang_code` in [translator.py](../src/eg_lipi/translator.py) |
| **Untrusted Font Files** | Extension whitelist (`.ttf`, `.otf`, `.ttc`), filename sanitization (`Path.name`), and size cap | `_safe_font_destination` in [font_installer.py](../src/eg_lipi/font_installer.py) |
| **Command Injection (`pkexec`)** | List-form `subprocess` (`shell=False`) validated against static `_ALLOWED_COMMANDS` whitelist | `install_system_emoji_font` in [font_installer.py](../src/eg_lipi/font_installer.py) |
| **Corrupt Local State** | Defensive JSON parsing ignores malformed `recent.json` or `index_cache.json` without crashing | [emoji_data.py](../src/eg_lipi/emoji_data.py), [translator.py](../src/eg_lipi/translator.py) |
