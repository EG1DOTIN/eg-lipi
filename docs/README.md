# eg-lipi Documentation

Welcome to the detailed technical and user documentation for **eg-lipi** (cross-platform emoji, math/special character picker, offline Hindi typing assistant, and offline neural translator).

## Documentation Index

| Document | Focus | Key Topics |
| :--- | :--- | :--- |
| [Architecture & Logic Flows](./architecture.md) | Code structure & runtime flow | Module map, class/function reference, startup & picker flowcharts |
| [GUI Architecture](./gui-comparison.md) | Unified `wxPython` UI | OS backing (Win32 / Cocoa / GTK 3), color emoji rendering, startup routing |
| [Hindi Typing & Offline Translator](./hindi-and-translator.md) | Language engines | Phonetic rules, `pahaad` / retroflex suggestions, Akshar board, `.argosmodel` pipeline |
| [Security, Privacy & Portability](./security-and-privacy.md) | Hardening & portable mode | HTTPS enforcement, zip-slip/zip-bomb guards, `--portable`, path sanitization |

## Quick Project Map

- Entry point: [main.py](../main.py)
- Dependencies: [requirements.txt](../requirements.txt)
- Bundled datasets: [assets/README.md](../assets/README.md)
- Core & UI source: [src/eg_lipi/README.md](../src/eg_lipi/README.md)
- Automated tests: [tests/README.md](../tests/README.md)
