# Hindi Typing & Offline Translator Guide

## 1. Offline English → Hindi Typing ([transliterator.py](../src/eg_lipi/transliterator.py))

The Hindi typing assistant operates **100% offline** with zero external dependencies and combines three complementary tools:

1. **Phonetic Transliteration Engine (`transliterate_to_hindi`):**
   - Evaluates an everyday Hindi lexicon (`COMMON_WORDS`, including retroflex/flapped words such as `pahaad` → `पहाड़`, `ladka` → `लड़का`, `bada` → `बड़ा`, `sadak` → `सड़क`, `ped` → `पेड़`, `ghadi` → `घड़ी`).
   - Falls back to greedy longest-match phonetic rules (`ksh` → `क्ष`, `gya` → `ज्ञ`, `shr` → `श्र`, `chh` → `छ`, `kh` → `ख`, nasal `n`/`m` → anusvara `ं`, trailing single `a` → `ा`).
   - Optional toggles for converting `.` → `।` (Purna Viram) and `0–9` → `०–९`.
2. **Word Suggestions (`suggest_hindi_words`):**
   - Generates ranked candidate spellings for the active Roman word by testing ambiguous retroflex/dental/sibilant/vowel substitutions (`d` ↔ `ड़`/`ड`/`द`, `dh` ↔ `ढ़`/`ध`/`ढ`, `t` ↔ `त`/`ट`, `s` ↔ `स`/`श`, `n` ↔ `न`/`ण`, `i` ↔ `ee`, `u` ↔ `oo`) plus prefix matches in the lexicon.
   - Clicking any suggestion stores a per-word override so live re-transliteration preserves your chosen spelling.
3. **Interactive Hindi Akshar Board (`HINDI_AKSHAR_BOARD`):**
   - Virtual keyboard grouped into **Swar (स्वर)**, **Matra (मात्राएँ)**, **Vyanjan (व्यंजन)**, and **Digits & Marks** to insert exact characters directly into the editable Hindi output box.

```mermaid
flowchart LR
    Roman["Roman Input ('pahaad')"] --> Token["extract_last_word() -> 'pahaad'"]
    Token --> Suggest["suggest_hindi_words() -> ['पहाड़', 'पहाड', 'पहाद']"]
    Roman --> Trans["transliterate_to_hindi() + word_overrides"]
    Trans --> Out["Editable Hindi Output ('पहाड़')"]
    Suggest -->|"User clicks suggestion"| Override["Save word_override & refresh"]
    Override --> Trans
    Board["Hindi Akshar Board click"] -->|"Insert Swar/Matra/Vyanjan"| Out
```

---

## 2. Offline Neural Translator ([translator.py](../src/eg_lipi/translator.py))

### Why `ctranslate2` + `sentencepiece` Instead of Full `argostranslate`?

| Property | Full `argostranslate` | EG-Lipi Lightweight Runner |
| :--- | :--- | :--- |
| **Installed Packages** | ~83 packages (`torch`, `cuda-toolkit`, `spacy`, `stanza`) | **4 packages** (`ctranslate2`, `sentencepiece`, `numpy`, `pyyaml`) |
| **Download Footprint** | ~3–5 GB (includes CUDA runtime) | **~44 MB** CPU-only wheels |
| **Model Compatibility** | Argos `.argosmodel` | Official Argos `.argosmodel` packs (CTranslate2 + SentencePiece) |
| **Offline Translation** | Yes (after download) | **Yes (100% offline after download)** |

### On-Demand Download & Verification Pipeline

```mermaid
flowchart TD
    Online["Online Only: Fetch index.json (HTTPS)"] --> Select["User selects language pair (e.g. en -> hi)"]
    Select --> Download["download_https_file() -> .download_*.argosmodel"]
    Download --> Extract["_safe_extract_zip() (zip-slip, symlink & size checks)"]
    Extract --> Verify["verify_package() runs offline 'Hello' smoke test"]
    Verify -->|"Valid output"| Ready["Package ready in data/translator/packages/"]
    Verify -->|"Empty or corrupt"| Fail["Raise error & avoid silent failure"]
    Ready --> Offline["Offline Usage: Direct or 2-hop Pivot via English"]
```
