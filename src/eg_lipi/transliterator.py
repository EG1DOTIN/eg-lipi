"""Offline English (Roman) to Hindi (Devanagari) phonetic transliterator and suggester."""

from __future__ import annotations

import re

from eg_lipi.hindi_english_words import HINGLISH_WORDS
from eg_lipi.hindi_lexicon import COMMON_WORDS, CONSONANTS, HINDI_AKSHAR_BOARD, VOWELS
from eg_lipi.hindi_loanwords import LOAN_WORDS
from eg_lipi.hindi_places import PLACES_AND_WORDS
from eg_lipi.indian_english_g2p import (
    has_english_morphology,
    indian_english_g2p_candidates,
    transliterate_indian_english,
)

HALANT = "्"
ANUSVARA = "ं"
CHANDRABINDU = "ँ"
VISARGA = "ः"
DEVANAGARI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")

# Do not greedily collapse `ng`->`ङ` or `ny`->`ञ`: in everyday Romanized Hindi
# they almost always represent `ंग` (e.g. `ganga`, `dungarpur`) and `न्य` (`kanya`).
_COMBINED_LEXICON: dict[str, str] = {
    **HINGLISH_WORDS,
    **PLACES_AND_WORDS,
    **LOAN_WORDS,
    **COMMON_WORDS,
}
_CONSONANT_KEYS = sorted(
    (k for k in CONSONANTS if k not in ("ng", "ny")),
    key=len,
    reverse=True,
)
_VOWEL_KEYS = sorted(VOWELS.keys(), key=len, reverse=True)
_LEXICON_ITEMS: tuple[tuple[str, str], ...] = tuple(_COMBINED_LEXICON.items())

# Common Hindi compound suffixes where the preceding syllable retains its inherent schwa.
_COMPOUND_SUFFIXES: tuple[tuple[str, str], ...] = (
    ("nagar", "नगर"),
    ("garh", "गढ़"),
    ("ganj", "गंज"),
    ("dham", "धाम"),
    ("nath", "नाथ"),
    ("wada", "वाड़ा"),
    ("wadi", "वाड़ी"),
    ("wala", "वाला"),
    ("wali", "वाली"),
    ("wale", "वाले"),
    ("poor", "पूर"),
    ("pur", "पुर"),
    ("kot", "कोट"),
    ("marg", "मार्ग"),
    ("path", "पथ"),
)

_VARIANT_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("sh", ("Sh", "s")),
    ("d", ("D", "R", "d")),
    ("dh", ("Dh", "Rh", "dh")),
    ("t", ("T", "t")),
    ("th", ("Th", "th")),
    ("c", ("k", "s", "ch")),
    ("u", ("oo", "u")),
    ("i", ("ee", "i")),
    ("ai", ("ay", "aee")),
    ("o", ("au", "o")),
    ("a", ("aa", "a")),
    ("n", ("N", "n")),
    ("s", ("sh", "S", "s")),
    ("f", ("ph", "f")),
    ("w", ("v", "w")),
)


def _normalize_word_case(word: str) -> str:
    """Lowercase ALL-CAPS or Title-Case words while preserving explicit mid-word ITRANS case."""
    if len(word) > 1 and word.isupper():
        return word.lower()
    if len(word) > 1 and word[0].isupper() and word[1:].islower():
        return word.lower()
    return word


def _match_prefix(text: str, pos: int, keys: list[str]) -> str | None:
    for k in keys:
        if text.startswith(k, pos):
            return k
    return None


def _phonetic_word(word: str) -> str:
    """Rule-based phonetic Roman-to-Devanagari conversion without dictionary lookup."""
    if not word:
        return ""

    # Preserve inherent schwa and avoid anusvara fusion before common Hindi compound suffixes
    # (e.g. `dungarpur` -> `दुंगर` + `पुर`, `rampur` -> `राम` + `पुर`, `ramgarh` -> `राम` + `गढ़`).
    lower = word.lower()
    if lower == "garh":
        return "गढ़"
    for suffix, dev_suffix in _COMPOUND_SUFFIXES:
        if len(lower) >= len(suffix) + 2 and lower.endswith(suffix):
            prefix = word[: -len(suffix)]
            if prefix:
                return _phonetic_word_core(prefix) + dev_suffix

    return _phonetic_word_core(word)


def _phonetic_word_core(word: str) -> str:
    """Core single-token phonetic Roman-to-Devanagari converter."""
    if not word:
        return ""

    out: list[str] = []
    i = 0
    n = len(word)

    while i < n:
        ch = word[i]
        if i > 0 and (ch == "M" or word.startswith(".n", i)):
            out.append(ANUSVARA)
            i += 1 if ch == "M" else 2
            continue
        if i > 0 and (word.startswith("n^", i) or word.startswith("N^", i)):
            out.append(CHANDRABINDU)
            i += 2
            continue
        if i > 0 and ch == "H":
            out.append(VISARGA)
            i += 1
            continue

        c_key = _match_prefix(word, i, _CONSONANT_KEYS)
        if c_key is None and ch.lower() != ch:
            c_key = _match_prefix(word[i:].lower(), 0, _CONSONANT_KEYS)

        if c_key is not None:
            if c_key in ("n", "m") and out and i + 1 < n:
                next_c = _match_prefix(word, i + 1, _CONSONANT_KEYS)
                if next_c is not None and next_c not in ("n", "m", "y", "r", "l", "v", "w", "h"):
                    out.append(ANUSVARA)
                    i += 1
                    continue

            # Context-aware `c`: `ck` -> क, `ce`/`ci`/`cy` -> स (soft c), else क (hard c).
            if c_key == "c":
                next_ch = word[i + 1].lower() if i + 1 < n else ""
                if next_ch == "k":
                    out.append("क")
                    i += 2
                elif next_ch in ("e", "i", "y"):
                    out.append("स")
                    i += 1
                else:
                    out.append("क")
                    i += 1
            else:
                out.append(CONSONANTS[c_key])
                i += len(c_key)

            # Indian-English `-ear` -> `ियर` (e.g. unseen `smear`, `spear`, `shear` -> `स्मियर`, etc.)
            if word[i : i + 3].lower() == "ear" and (i + 3 == n or word[i + 3].lower() not in "aeiou"):
                out.append("ियर")
                i += 3
                continue

            v_key = _match_prefix(word, i, _VOWEL_KEYS)
            if v_key is not None:
                _, matra = VOWELS[v_key]
                if v_key == "a" and i + 1 == n:
                    matra = "ा"
                if matra:
                    out.append(matra)
                i += len(v_key)
            elif i < n:
                if _match_prefix(word, i, _CONSONANT_KEYS) is not None or word[i] not in (" ", "\t", "\n"):
                    out.append(HALANT)
            continue

        v_key = _match_prefix(word, i, _VOWEL_KEYS)
        if v_key is not None:
            indep, _ = VOWELS[v_key]
            out.append(indep)
            i += len(v_key)
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def transliterate_word_to_hindi(word: str) -> str:
    """Convert a single Roman-script word phonetically into Devanagari."""
    if not word:
        return ""
    lower = word.lower()
    if lower in _COMBINED_LEXICON:
        return _COMBINED_LEXICON[lower]
    normalized = _normalize_word_case(word)
    if normalized == lower and has_english_morphology(lower):
        eng = transliterate_indian_english(lower)
        if eng:
            return eng
    return _phonetic_word(normalized)


def _iter_positions(text: str, sub: str) -> list[int]:
    positions: list[int] = []
    start = 0
    while True:
        idx = text.find(sub, start)
        if idx < 0:
            break
        positions.append(idx)
        start = idx + len(sub)
    return positions


def _retroflex_form(word: str) -> str:
    """Produce a combined retroflex spelling (initial d->D, t->T, English st/tr/dr/nd/nt/ld/lt/rt/rd)."""
    out = word
    if out.startswith("dh"):
        out = "Dh" + out[2:]
    elif out.startswith("d"):
        out = "D" + out[1:]
    if out.startswith("st"):
        out = "sT" + out[2:]
    elif out.startswith("tr"):
        out = "Tr" + out[2:]
    elif out.startswith("dr"):
        out = "Dr" + out[2:]
    for src, dst in (("nd", "nD"), ("nt", "nT"), ("ld", "lD"), ("lt", "lT"), ("rd", "rD"), ("rt", "rT"), ("ct", "kT")):
        if src in out:
            out = out.replace(src, dst)
    if "th" in out:
        out = out.replace("th", "Th")
    elif "t" in out and "T" not in out:
        out = out.replace("t", "T")
    return out


def _indian_english_variants(lower: str) -> list[str]:
    """Generate Indian-English Devanagari variants for unseen Hinglish words."""
    variants: list[str] = []
    is_hindi_compound = any(lower.endswith(sfx) and len(lower) >= len(sfx) + 2 for sfx, _ in _COMPOUND_SUFFIXES)
    retro = _retroflex_form(lower)
    if retro != lower:
        variants.append(_phonetic_word(retro))
        # Indian-English `a` -> `ै` inside English clusters (e.g. `strand` -> `स्ट्रैंड`, `band` -> `बैंड`),
        # skipped for Hindi compound place names (`...pur`/`...garh`/`...nagar`).
        if not is_hindi_compound:
            for idx, ch in enumerate(retro):
                if ch == "a" and 0 < idx < len(retro) - 1 and retro[idx - 1] != "a" and retro[idx + 1] != "a":
                    variants.append(_phonetic_word(retro[:idx] + "ai" + retro[idx + 1 :]))
                    break
    if lower.endswith("tion") and len(lower) > 4:
        variants.append(_phonetic_word(lower[:-4]) + "शन")
    elif lower.endswith("sion") and len(lower) > 4:
        variants.append(_phonetic_word(lower[:-4]) + "जन")
    if lower.endswith("ing") and len(lower) > 3:
        variants.append(_phonetic_word(lower[:-3]) + "िंग")
    return [v for v in variants if v]


def suggest_hindi_words(word: str, limit: int = 6) -> list[str]:
    """Return ranked Devanagari spelling candidates for a Romanized word."""
    cleaned = _normalize_word_case(word.strip())
    if not cleaned:
        return []

    lower = cleaned.lower()
    suggestions: list[str] = []

    def push(item: str) -> None:
        if item and item not in suggestions:
            suggestions.append(item)

    if lower in _COMBINED_LEXICON:
        push(_COMBINED_LEXICON[lower])
    # Rank general Indian-English G2P candidates right up front for English-shaped words
    # (e.g. unseen `conductor` -> `कंडक्टर`, `inductor` -> `इंडक्टर`, `projector` -> `प्रोजेक्टर`).
    is_eng_shape = has_english_morphology(lower) and lower not in _COMBINED_LEXICON
    if is_eng_shape:
        for g2p_cand in indian_english_g2p_candidates(lower):
            push(g2p_cand)
    base = _phonetic_word(cleaned)
    push(base)
    if not is_eng_shape:
        for g2p_cand in indian_english_g2p_candidates(lower):
            push(g2p_cand)

    max_pool = max(limit + 8, 14)

    # Prefix dictionary matches are often more helpful than noisy synthetic variants
    # when the user is still mid-word (e.g. "doc" -> "डॉक्टर", "pah" -> "पहाड़").
    if len(lower) >= 3:
        for rom, dev in _LEXICON_ITEMS:
            if rom.startswith(lower):
                push(dev)
                if len(suggestions) >= max_pool:
                    break

    # Combined retroflex + Indian-English variants (e.g. unseen `stand`/`daktor`/`proctor`).
    retro = _retroflex_form(lower)
    if retro != lower:
        retro_dev = _phonetic_word(retro)
        push(retro_dev)
        if "ो" in retro_dev:
            push(retro_dev.replace("ो", "ॉ", 1))
        # Also offer long-u / long-i pairing on retroflex words (e.g. "dungar" -> "डूंगर").
        if "u" in retro:
            push(_phonetic_word(retro.replace("u", "oo", 1)))
        if "i" in retro:
            push(_phonetic_word(retro.replace("i", "ee", 1)))

    for eng_var in _indian_english_variants(lower):
        push(eng_var)

    # Chandra-o loanword variant for the raw phonetic form (e.g. "ो" -> "ॉ").
    if "ो" in base:
        push(base.replace("ो", "ॉ", 1))

    # Hindi/Sanskrit phonological alternations:
    # - `sh` -> `ष` + `ण` (Natva rule: e.g. `poshan` -> `पोषण`, `shoshan` -> `शोषण`).
    # - Trailing `ा` dropped (e.g. `manushya` -> `मनुष्य`, `bhavishya` -> `भविष्य`, `rama` -> `राम`).
    sh_idx = lower.find("sh")
    if sh_idx >= 0 and "n" in lower[sh_idx + 2 :]:
        tail = lower[sh_idx + 2 :].replace("n", "N")
        push(_phonetic_word(lower[:sh_idx] + "Sh" + tail))
    if base.endswith("ा") and len(base) >= 3:
        push(base[:-1])
        if "sh" in lower:
            push(_phonetic_word(lower.replace("sh", "Sh")).rstrip("ा"))

    for src, replacements in _VARIANT_RULES:
        if len(suggestions) >= max_pool:
            break
        positions = _iter_positions(lower, src)
        if not positions:
            continue
        for rep in replacements:
            # Never offer ड़, ढ़, or ण at the very start of a word; avoid `ण` before consonants.
            if rep in ("R", "Rh"):
                valid_positions = [p for p in positions if p > 0]
            elif rep == "N":
                valid_positions = [
                    p
                    for p in positions
                    if p > 0
                    and lower[p - 1] != "."
                    and (p + 1 == len(lower) or lower[p + 1] in "aeiou")
                ]
            else:
                valid_positions = positions
            for idx in reversed(valid_positions):
                candidate = lower[:idx] + rep + lower[idx + len(src) :]
                if candidate in _COMBINED_LEXICON:
                    push(_COMBINED_LEXICON[candidate])
                push(_phonetic_word(candidate))
                if len(suggestions) >= max_pool:
                    break
            if len(suggestions) >= max_pool:
                break

    if len(lower) == 2 and len(suggestions) < limit:
        for rom, dev in _LEXICON_ITEMS:
            if rom.startswith(lower):
                push(dev)
                if len(suggestions) >= limit:
                    break

    final = suggestions[:limit]
    # Keep the raw English token available as the last option for Hinglish typing
    # (just like Easy Hindi Typing / Google Input Tools), when limit >= 2.
    raw_token = word.strip()
    if (
        limit >= 2
        and len(raw_token) >= 2
        and raw_token.isascii()
        and raw_token.isalpha()
        and raw_token not in final
    ):
        if len(final) >= limit:
            final[-1] = raw_token
        else:
            final.append(raw_token)
    return final


def extract_last_word(text: str) -> str:
    """Return the trailing Roman alphabetic token being typed, or empty string."""
    m = re.search(r"([A-Za-z^]+(?:\.n[A-Za-z^]*)*)$", text)
    return m.group(1) if m else ""


def extract_word_at_caret(text: str, pos: int | None = None) -> str:
    """Return the Roman token touching `pos` (caret), or the trailing token when omitted."""
    if not text:
        return ""
    if pos is None or pos >= len(text):
        return extract_last_word(text)
    if pos <= 0:
        return ""

    # Expand left and right across ASCII letters, `^`, and `.n` anusvara markers.
    def _is_word_char(idx: int) -> bool:
        ch = text[idx]
        return (ch.isascii() and ch.isalpha()) or ch == "^"

    start = pos
    while start > 0:
        if _is_word_char(start - 1):
            start -= 1
            if start >= 2 and text[start - 1 : start + 1] == ".n" and _is_word_char(start - 2):
                start -= 2
        elif start >= 3 and text[start - 2 : start] == ".n" and _is_word_char(start - 3):
            start -= 2
        else:
            break

    end = pos
    n = len(text)
    while end < n:
        if _is_word_char(end):
            end += 1
        elif end + 1 < n and text[end : end + 2] == ".n" and end > start:
            end += 2
        else:
            break

    token = text[start:end]
    return token if re.fullmatch(r"[A-Za-z^]+(?:\.n[A-Za-z^]*)*", token) else ""


def transliterate_to_hindi(
    text: str,
    convert_digits: bool = False,
    danda_period: bool = True,
    word_overrides: dict[str, str] | None = None,
) -> str:
    """Transliterate Romanized English/Hinglish text into Hindi Devanagari offline."""
    if not text:
        return ""

    overrides = {k.lower(): v for k, v in (word_overrides or {}).items()}
    result: list[str] = []
    token: list[str] = []

    def flush_token() -> None:
        if not token:
            return
        raw_word = "".join(token)
        result.append(overrides.get(raw_word.lower()) or transliterate_word_to_hindi(raw_word))
        token.clear()

    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if (ch.isascii() and ch.isalpha()) or ch == "^":
            token.append(ch)
            i += 1
        elif ch == "." and token and i + 1 < n and text[i + 1] == "n":
            token.append(".n")
            i += 2
        else:
            flush_token()
            if ch == "." and danda_period:
                result.append("।")
            elif convert_digits and ch.isascii() and ch.isdigit():
                result.append(ch.translate(DEVANAGARI_DIGITS))
            else:
                result.append(ch)
            i += 1

    flush_token()
    return "".join(result)


__all__ = [
    "HINDI_AKSHAR_BOARD",
    "extract_last_word",
    "extract_word_at_caret",
    "suggest_hindi_words",
    "transliterate_to_hindi",
    "transliterate_word_to_hindi",
]
