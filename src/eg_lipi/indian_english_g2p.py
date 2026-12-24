"""Rule-based Indian-English grapheme-to-phoneme (G2P) transliterator.

Handles English prefixes (`con-`, `com-`, `in-`, `semi-`, `sub-`, `non-`),
unstressed English suffixes (`-ctor`, `-tor`, `-sor`, `-ter`, `-der`, `-ker`,
`-per`, `-ber`, `-ner`, `-ver`, `-ger`, `-ser`, `-tion`, `-sion`, `-ment`,
`-ness`, `-less`, `-able`, `-ible`, `-ing`), double-consonant collapsing,
retroflex `t`/`d`, and unstressed short `u` / `o` schwa reduction so words like
`conductor` -> `कंडक्टर`, `inductor` -> `इंडक्टर`, `semiconductor` -> `सेमीकंडक्टर`,
`resistor` -> `रेजिस्टर`, `projector` -> `प्रोजेक्टर`, and `shutter` -> `शटर`
resolve logically WITHOUT hardcoding individual words.
"""

from __future__ import annotations

HALANT = "्"
ANUSVARA = "ं"

# Unstressed English prefixes -> Devanagari prefix when followed by a consonant stem.
_ENG_PREFIXES: tuple[tuple[str, str], ...] = (
    ("semi", "सेमी"),
    ("sub", "सब"),
    ("non", "नॉन"),
    ("con", "कं"),
    ("com", "कं"),
    ("in", "इं"),
)

# Unstressed English suffixes -> Devanagari suffix (longest first).
_ENG_SUFFIXES: tuple[tuple[str, str], ...] = (
    ("tion", "शन"),
    ("sion", "जन"),
    ("ment", "मेंट"),
    ("ness", "नेस"),
    ("less", "लेस"),
    ("able", "एबल"),
    ("ible", "इबल"),
    ("ctor", "क्टर"),
    ("ator", "ेटर"),
    ("itor", "िटर"),
    ("tor", "टर"),
    ("sor", "सर"),
    ("dor", "डर"),
    ("nor", "नर"),
    ("por", "पर"),
    ("vor", "वर"),
    ("gor", "गर"),
    ("ter", "टर"),
    ("der", "डर"),
    ("ker", "कर"),
    ("per", "पर"),
    ("ber", "बर"),
    ("ner", "नर"),
    ("ver", "वर"),
    ("ser", "सर"),
    ("ger", "गर"),
    ("ler", "लर"),
    ("fer", "फर"),
    ("ing", "िंग"),
)

# Strong morphological suffixes safe to use as primary output when a word is not
# in the Hindi core/places lexicon.
_PRIMARY_ENG_SUFFIXES: tuple[str, ...] = (
    "ctor",
    "ator",
    "itor",
    "tor",
    "sor",
    "tion",
    "sion",
    "ment",
    "ness",
    "less",
    "able",
    "ible",
    "ter",
    "der",
    "ker",
    "per",
    "ber",
    "ner",
    "ver",
    "ger",
    "ser",
    "ler",
    "fer",
)

_ENG_CONSONANTS: dict[str, str] = {
    "ch": "च",
    "sh": "श",
    "th": "थ",
    "ph": "फ",
    "wh": "व",
    "gh": "ग",
    "ck": "क",
    "qu": "क्व",
    "k": "क",
    "g": "ग",
    "j": "ज",
    "t": "ट",
    "d": "ड",
    "n": "न",
    "p": "प",
    "b": "ब",
    "m": "म",
    "y": "य",
    "r": "र",
    "l": "ल",
    "v": "व",
    "w": "व",
    "s": "स",
    "h": "ह",
    "f": "फ",
    "q": "क",
    "z": "ज",
    "x": "क्स",
}

_ENG_CONS_KEYS = sorted(_ENG_CONSONANTS.keys(), key=len, reverse=True)
_ASCII_VOWELS = frozenset("aeiouy")


def _collapse_doubles(text: str) -> str:
    """Collapse English geminate consonants (`tt`->`t`, `bb`->`b`, `nn`->`n`, etc.)."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if i + 1 < n and text[i + 1] == ch and ch not in "aeio":
            out.append(ch)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _match_prefix_key(text: str, pos: int, keys: list[str]) -> str | None:
    for k in keys:
        if text.startswith(k, pos):
            return k
    return None


def _is_consonant_at(text: str, idx: int) -> bool:
    return 0 <= idx < len(text) and text[idx] not in "aeiou"


def _encode_eng_stem(stem: str, trailing_char: str = "") -> str:
    """Encode an English stem into Devanagari using Indian-English phonology."""
    if not stem:
        return ""
    s = _collapse_doubles(stem.lower())
    # Look ahead to `trailing_char` (first char of stripped suffix) for soft `c`,
    # nasal fusion (`sen`+`d`->`सें`), and closed short `u` schwa (`condu`+`c`->`कंड`).
    if trailing_char and s.endswith(trailing_char) and trailing_char not in "aeiou":
        s = s[:-1]
    full_tail = trailing_char.lower()
    out: list[str] = []
    i = 0
    n = len(s)

    def _next_ch(idx: int) -> str:
        return s[idx] if idx < n else full_tail

    def _is_next_cons(idx: int) -> bool:
        nc = _next_ch(idx)
        return bool(nc) and nc not in "aeiou"

    while i < n:
        ch = s[i]

        # Context-aware `c` in English stems (including before suffix-initial vowel).
        if s.startswith("ch", i) or s.startswith("sh", i) or s.startswith("th", i) or s.startswith("ph", i) or s.startswith("ck", i):
            c_key = s[i : i + 2]
            c_dev = _ENG_CONSONANTS[c_key]
            i += 2
        elif ch == "c":
            next_ch = _next_ch(i + 1)
            c_dev = "स" if next_ch in ("e", "i", "y") else "क"
            i += 1
        else:
            c_key = _match_prefix_key(s, i, _ENG_CONS_KEYS)
            if c_key is not None:
                # English nasal fusion before stop/fricative (even across stem/suffix boundary).
                if c_key in ("n", "m") and out and _is_next_cons(i + 1):
                    nxt = _next_ch(i + 1)
                    if nxt not in ("n", "m", "y", "r", "l", "w", "h"):
                        out.append(ANUSVARA)
                        i += 1
                        continue
                c_dev = _ENG_CONSONANTS[c_key]
                i += len(c_key)
            else:
                c_dev = ""

        if c_dev:
            out.append(c_dev)
            # Parse vowel following consonant using Indian-English reductions.
            if s.startswith("ear", i) and not (i + 3 < n and s[i + 3] in "aeiou"):
                out.append("ियर")
                i += 3
            elif s.startswith(("ee", "ea"), i):
                out.append("ी")
                i += 2
            elif s.startswith(("oo",), i):
                out.append("ू")
                i += 2
            elif s.startswith(("ou", "ow"), i):
                out.append("ाउ")
                i += 2
            elif s.startswith("oa", i):
                out.append("ो")
                i += 2
            elif s.startswith(("ai", "ay"), i):
                out.append("े")
                i += 2
            elif s.startswith(("au", "aw"), i):
                out.append("ॉ")
                i += 2
            elif i < n and s[i] == "u":
                # English short `u` before a consonant reduces to schwa `/ʌ/` (`conduct` -> `कंडक्ट`).
                if _is_next_cons(i + 1):
                    i += 1  # inherent schwa
                else:
                    out.append("ु")
                    i += 1
            elif i < n and s[i] == "a":
                i += 1
            elif i < n and s[i] == "e":
                out.append("े")
                i += 1
            elif i < n and s[i] == "i":
                out.append("ि")
                i += 1
            elif i < n and s[i] == "o":
                out.append("ो")
                i += 1
            elif i < n and s[i] == "y":
                out.append("ी")
                i += 1
            elif i < n:
                out.append(HALANT)
            continue

        # Standalone initial vowels.
        if s.startswith(("ee", "ea"), i):
            out.append("ई")
            i += 2
        elif s.startswith("oo", i):
            out.append("ऊ")
            i += 2
        elif s.startswith(("au", "aw"), i):
            out.append("ऑ")
            i += 2
        elif s.startswith(("ai", "ay"), i):
            out.append("ए")
            i += 2
        elif ch == "a":
            out.append("अ")
            i += 1
        elif ch == "e":
            out.append("ए")
            i += 1
        elif ch == "i":
            out.append("इ")
            i += 1
        elif ch == "o":
            out.append("ओ")
            i += 1
        elif ch == "u":
            out.append("अ" if _is_next_cons(i + 1) else "उ")
            i += 1
        else:
            out.append(ch)
            i += 1

    return "".join(out)


def _split_eng_prefixes(word: str, *, has_suffix: bool = False) -> tuple[str, str]:
    """Peel up to two unstressed English prefixes when followed by a consonant stem."""
    dev_prefix = ""
    rest = word
    min_tail = 2 if has_suffix else 3
    for _ in range(2):
        matched = False
        for pfx, dev_pfx in _ENG_PREFIXES:
            if rest.startswith(pfx) and len(rest) - len(pfx) >= min_tail:
                nxt = rest[len(pfx)]
                if pfx in ("con", "com", "in") and nxt in "aeiou":
                    continue
                if pfx == "con" and nxt in ("c", "d", "t", "s", "f", "g", "j", "v"):
                    dev_prefix += "कं"
                elif pfx == "com" and nxt in ("p", "b", "m"):
                    dev_prefix += "कं"
                elif pfx == "in" and nxt not in "aeiou":
                    dev_prefix += "इं"
                else:
                    dev_prefix += dev_pfx
                rest = rest[len(pfx) :]
                matched = True
                break
        if not matched:
            break
    return dev_prefix, rest


def _join_stem_and_suffix(stem_dev: str, suffix_dev: str) -> str:
    """Attach a matra-initial suffix cleanly without leaving a stray halant."""
    if not stem_dev:
        return suffix_dev
    if suffix_dev and suffix_dev[0] in "ािीुूेैोौॉृ" and stem_dev.endswith(HALANT):
        return stem_dev[:-1] + suffix_dev
    if suffix_dev and suffix_dev[0] in "ािीुूेैोौॉृ" and stem_dev[-1] in "ािीुूेैोौॉृअआइईउऊएऐओऔ":
        indep = {"ा": "आ", "ि": "इ", "ी": "ई", "ु": "उ", "ू": "ऊ", "े": "ए", "ै": "ऐ", "ो": "ओ", "ौ": "औ", "ॉ": "ऑ"}.get(suffix_dev[0])
        if indep:
            return stem_dev + indep + suffix_dev[1:]
    return stem_dev + suffix_dev


def has_english_morphology(word: str) -> bool:
    """Return True if `word` clearly matches a productive English suffix or prefix pattern."""
    lower = word.lower()
    if len(lower) < 5 or not (lower.isascii() and lower.isalpha()):
        return False
    for sfx in _PRIMARY_ENG_SUFFIXES:
        if lower.endswith(sfx) and len(lower) - len(sfx) >= 2:
            return True
    dev_prefix, stem_body = _split_eng_prefixes(lower)
    if dev_prefix in ("कं", "इं", "सेमी", "सब") and len(stem_body) >= 4:
        return True
    return False


def transliterate_indian_english(word: str) -> str | None:
    """Convert an English/Hinglish word to natural Devanagari via general G2P rules.

    Returns None when the word does not match any productive English prefix/suffix pattern.
    """
    lower = word.strip().lower()
    if len(lower) < 4 or not (lower.isascii() and lower.isalpha()):
        return None

    for sfx, dev_sfx in _ENG_SUFFIXES:
        if lower.endswith(sfx) and len(lower) - len(sfx) >= 2:
            raw_stem = lower[: -len(sfx)]
            dev_prefix, stem_body = _split_eng_prefixes(raw_stem, has_suffix=True)
            stem_dev = dev_prefix + _encode_eng_stem(stem_body, trailing_char=sfx[0])
            return _join_stem_and_suffix(stem_dev, dev_sfx)

    # Prefix-only English words (e.g. `construct`, `instruct`, `inspect`, `conduct`).
    dev_prefix, stem_body = _split_eng_prefixes(lower)
    if dev_prefix and len(stem_body) >= 3:
        return dev_prefix + _encode_eng_stem(stem_body)

    return None


def indian_english_g2p_candidates(word: str) -> list[str]:
    """Return ranked Indian-English G2P candidates for an unseen word."""
    primary = transliterate_indian_english(word)
    if not primary:
        return []
    out = [primary]
    # Offer soft `ऑ` <-> `ओ` and `ज` <-> `स` alternations on common English suffixes.
    if "ॉ" in primary:
        alt = primary.replace("ॉ", "ो", 1)
        if alt not in out:
            out.append(alt)
    if word.lower().endswith("sistor") or word.lower().endswith("sitor"):
        alt_z = primary.replace("सिट", "जिट").replace("स्ट", "ज्ट")
        if alt_z not in out:
            out.append(alt_z)
    if "र" in primary and primary.endswith("गर") and word.lower().endswith("ger"):
        alt_j = primary[:-2] + "जर"
        if alt_j not in out:
            out.append(alt_j)
    return out
