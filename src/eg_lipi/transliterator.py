"""Offline English (Roman) to Hindi (Devanagari) phonetic transliterator and suggester."""

from __future__ import annotations

import re

from eg_lipi.hindi_lexicon import COMMON_WORDS, CONSONANTS, HINDI_AKSHAR_BOARD, VOWELS

HALANT = "्"
ANUSVARA = "ं"
CHANDRABINDU = "ँ"
VISARGA = "ः"
DEVANAGARI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")

_CONSONANT_KEYS = sorted(CONSONANTS.keys(), key=len, reverse=True)
_VOWEL_KEYS = sorted(VOWELS.keys(), key=len, reverse=True)
_LEXICON_ITEMS: tuple[tuple[str, str], ...] = tuple(COMMON_WORDS.items())

_VARIANT_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("d", ("R", "D", "d")),
    ("dh", ("Rh", "Dh", "dh")),
    ("t", ("T", "t")),
    ("th", ("Th", "th")),
    ("s", ("sh", "s")),
    ("n", ("N", "n")),
    ("i", ("ee", "i")),
    ("u", ("oo", "u")),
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

    word = _normalize_word_case(word)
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

            out.append(CONSONANTS[c_key])
            i += len(c_key)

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
    return COMMON_WORDS[lower] if lower in COMMON_WORDS else _phonetic_word(word)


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

    if lower in COMMON_WORDS:
        push(COMMON_WORDS[lower])
    push(_phonetic_word(cleaned))

    max_pool = limit + 4
    for src, replacements in _VARIANT_RULES:
        if len(suggestions) >= max_pool:
            break
        if src not in lower:
            continue
        for rep in replacements:
            idx = lower.rfind(src)
            if idx >= 0:
                push(_phonetic_word(lower[:idx] + rep + lower[idx + len(src) :]))
            alt2 = lower.replace(src, rep)
            if alt2 in COMMON_WORDS:
                push(COMMON_WORDS[alt2])
            push(_phonetic_word(alt2))
            if len(suggestions) >= max_pool:
                break

    if len(lower) >= 2 and len(suggestions) < limit:
        for rom, dev in _LEXICON_ITEMS:
            if rom.startswith(lower):
                push(dev)
                if len(suggestions) >= limit:
                    break

    return suggestions[:limit]


def extract_last_word(text: str) -> str:
    """Return the trailing Roman alphabetic token being typed, or empty string."""
    m = re.search(r"([A-Za-z^]+(?:\.n[A-Za-z^]*)*)$", text)
    return m.group(1) if m else ""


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
    "suggest_hindi_words",
    "transliterate_to_hindi",
    "transliterate_word_to_hindi",
]
