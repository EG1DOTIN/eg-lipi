# Automated Tests

Modular unit, security, offline-translator, Hindi-transliteration, and GUI tests.

| File | Coverage |
| :--- | :--- |
| [test_datasets_and_security.py](./test_datasets_and_security.py) | Portable paths, HTTPS-only guards, symlink/zip-slip protection, datasets, `PickerService`, `RecentStore` |
| [test_hindi_transliterator.py](./test_hindi_transliterator.py) | `pahaad` / retroflex words, `suggest_hindi_words`, word overrides, `HINDI_AKSHAR_BOARD`, digits/punctuation |
| [test_offline_translator.py](./test_offline_translator.py) | Index parsing, sentence splitting, archive checks, download/verify/pivot/uninstall, offline guarantee |
| [test_history_and_settings.py](./test_history_and_settings.py) | FIFO rotating history (`1–50 MB`), bounded font size (`10–28px`), dark theme settings, app icons |
| [test_fonts_and_ui.py](./test_fonts_and_ui.py) | Launcher routing, font detection & install, `TestWxWindow` |

Run all tests from the repository root:

```bash
python3 -m unittest discover -s tests -v
```
