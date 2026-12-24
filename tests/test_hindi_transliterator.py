"""Tests for offline Hindi phonetic typing, suggestions, and Akshar board."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from eg_lipi.transliterator import (  # noqa: E402
    HINDI_AKSHAR_BOARD,
    extract_last_word,
    suggest_hindi_words,
    transliterate_to_hindi,
)


class TestHindiTransliteratorAndSuggestions(unittest.TestCase):
    def test_pahaad_and_retroflex_words(self) -> None:
        self.assertEqual(transliterate_to_hindi("pahaad"), "पहाड़")
        self.assertEqual(transliterate_to_hindi("pahad"), "पहाड़")
        self.assertEqual(transliterate_to_hindi("ladka"), "लड़का")
        self.assertEqual(transliterate_to_hindi("bada"), "बड़ा")
        self.assertEqual(transliterate_to_hindi("sadak"), "सड़क")
        self.assertEqual(transliterate_to_hindi("ped"), "पेड़")
        self.assertEqual(transliterate_to_hindi("ghadi"), "घड़ी")
        self.assertEqual(transliterate_to_hindi("padhai"), "पढ़ाई")

    def test_word_suggestions_and_overrides(self) -> None:
        sugs = suggest_hindi_words("pahaad", limit=6)
        self.assertGreaterEqual(len(sugs), 2)
        self.assertEqual(sugs[0], "पहाड़")
        self.assertTrue(any(s in sugs for s in ("पहाड", "पहाद")))

        prefix_sugs = suggest_hindi_words("pah", limit=6)
        self.assertIn("पहाड़", prefix_sugs)
        self.assertIn("पहला", prefix_sugs)
        self.assertEqual(suggest_hindi_words(""), [])
        self.assertEqual(suggest_hindi_words("   "), [])

        overridden = transliterate_to_hindi("main pahaad par gaya", word_overrides={"pahaad": "पहाड"})
        self.assertIn("पहाड", overridden)

    def test_extract_last_word_and_akshar_board(self) -> None:
        self.assertEqual(extract_last_word("namaste pahaad"), "pahaad")
        self.assertEqual(extract_last_word("namaste "), "")
        self.assertEqual(extract_last_word(""), "")

        self.assertEqual(len(HINDI_AKSHAR_BOARD), 4)
        for group_name, chars in HINDI_AKSHAR_BOARD:
            self.assertTrue(group_name)
            self.assertGreater(len(chars), 5)
            self.assertEqual(len(chars), len(set(chars)))

    def test_capitalization_digits_and_punctuation(self) -> None:
        self.assertEqual(
            transliterate_to_hindi("Namaste Bharat! Mera naam Rahul hai."),
            "नमस्ते भारत! मेरा नाम राहुल है।",
        )
        self.assertEqual(transliterate_to_hindi("kshama gyan"), "क्षमा ज्ञान")
        self.assertEqual(transliterate_to_hindi("2026", convert_digits=True), "२०२६")
        self.assertEqual(transliterate_to_hindi("hello.", danda_period=False), "हेल्लो.")
        self.assertEqual(transliterate_to_hindi(""), "")

    def test_uppercase_itrans_anusvara_and_mixed_script(self) -> None:
        # ALL-CAPS and Title-Case should not trigger spurious ITRANS retroflex/anusvara codes.
        self.assertEqual(transliterate_to_hindi("NAMASTE"), "नमस्ते")
        self.assertEqual(transliterate_to_hindi("THAKUR"), "थकुर")
        self.assertEqual(transliterate_to_hindi("Mera"), "मेरा")
        self.assertEqual(suggest_hindi_words("NAMASTE", limit=6)[0], "नमस्ते")
        self.assertFalse(any("ण" in s for s in suggest_hindi_words("NAMASTE", limit=6)))

        # .n anusvara should work cleanly without triggering period-to-danda.
        self.assertEqual(transliterate_to_hindi("a.n"), "अं")
        self.assertEqual(transliterate_to_hindi("a.n hello."), "अं हेल्लो।")
        self.assertEqual(extract_last_word("namaste a.n"), "a.n")

        # Mixed Devanagari and English leaves existing Devanagari untouched.
        self.assertEqual(transliterate_to_hindi("नमस्ते hello"), "नमस्ते हेल्लो")

    def test_loanwords_hard_soft_c_and_initial_retroflex_suggestions(self) -> None:
        self.assertEqual(transliterate_to_hindi("doctor"), "डॉक्टर")
        self.assertEqual(suggest_hindi_words("doctor", limit=6)[0], "डॉक्टर")
        self.assertFalse(any(s.startswith("ड़") for s in suggest_hindi_words("doctor", limit=6)))
        self.assertEqual(transliterate_to_hindi("computer"), "कंप्यूटर")
        self.assertEqual(transliterate_to_hindi("college"), "कॉलेज")
        self.assertEqual(transliterate_to_hindi("office"), "ऑफिस")
        self.assertEqual(transliterate_to_hindi("hospital"), "हॉस्पिटल")
        self.assertEqual(transliterate_to_hindi("ticket"), "टिकट")

        # Mid-word prefix suggests known loanword.
        self.assertIn("डॉक्टर", suggest_hindi_words("doc", limit=6))

        # Unseen words get hard-c, retroflex (including index 0), and chandra-o variants.
        self.assertIn("प्रॉक्टोर", suggest_hindi_words("proctor", limit=6))
        self.assertIn("डॉग", suggest_hindi_words("dog", limit=6))
        self.assertIn("टॉप", suggest_hindi_words("top", limit=6))
        self.assertIn("ठकुर", suggest_hindi_words("thakur", limit=6))

    def test_nasal_ng_ny_compound_suffixes_and_places(self) -> None:
        from eg_lipi.transliterator import _phonetic_word

        # Engine-level fixes (bypassing dictionary) for ng/ny and compound suffixes.
        self.assertEqual(_phonetic_word("dungarpur"), "दुंगरपुर")
        self.assertEqual(_phonetic_word("mungarpur"), "मुंगरपुर")
        self.assertEqual(_phonetic_word("bharatpur"), "भरतपुर")
        self.assertEqual(_phonetic_word("shivgarh"), "शिवगढ़")
        self.assertEqual(_phonetic_word("ganga"), "गंगा")
        self.assertEqual(_phonetic_word("mangal"), "मंगल")
        self.assertEqual(_phonetic_word("kanya"), "कन्या")
        self.assertEqual(_phonetic_word("rampur"), "रमपुर")
        self.assertEqual(_phonetic_word("kanpur"), "कनपुर")

        # Full output + suggestions for places and nasal words.
        self.assertEqual(transliterate_to_hindi("dungarpur"), "डूंगरपुर")
        sugs = suggest_hindi_words("dungarpur", limit=6)
        self.assertEqual(sugs[0], "डूंगरपुर")
        self.assertIn("डुंगरपुर", sugs)
        self.assertFalse(any("ङ" in s or "ण" in s or "्" in s for s in sugs))
        self.assertIn("डूंगर", suggest_hindi_words("dungar", limit=6))
        self.assertEqual(transliterate_to_hindi("jaipur"), "जयपुर")
        self.assertEqual(transliterate_to_hindi("jodhpur"), "जोधपुर")
        self.assertEqual(transliterate_to_hindi("mumbai"), "मुंबई")
