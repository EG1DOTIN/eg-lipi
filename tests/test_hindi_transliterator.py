"""Comprehensive tests for offline Hindi phonetic typing, suggestions, and edge cases."""

from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from eg_lipi.transliterator import (  # noqa: E402
    HINDI_AKSHAR_BOARD,
    _phonetic_word,
    extract_last_word,
    extract_word_at_caret,
    suggest_hindi_words,
    transliterate_to_hindi,
    transliterate_word_to_hindi,
)


class TestHindiTransliteratorCore(unittest.TestCase):
    def test_pahaad_and_retroflex_words(self) -> None:
        expected = {
            "pahaad": "पहाड़",
            "pahad": "पहाड़",
            "ladka": "लड़का",
            "ladki": "लड़की",
            "ladke": "लड़के",
            "bada": "बड़ा",
            "badi": "बड़ी",
            "bade": "बड़े",
            "sadak": "सड़क",
            "sarak": "सड़क",
            "ped": "पेड़",
            "ghadi": "घड़ी",
            "padhai": "पढ़ाई",
            "padhna": "पढ़ना",
            "badhna": "बढ़ना",
            "chhota": "छोटा",
            "kapda": "कपड़ा",
            "tukda": "टुकड़ा",
            "jhadu": "झाड़ू",
            "chidiya": "चिड़िया",
        }
        for rom, dev in expected.items():
            with self.subTest(word=rom):
                self.assertEqual(transliterate_to_hindi(rom), dev)

    def test_conjuncts_and_half_letters(self) -> None:
        expected = {
            "kshama": "क्षमा",
            "gyan": "ज्ञान",
            "vigyan": "विज्ञान",
            "shruti": "श्रुति",
            "shri": "श्रि",
            "trishul": "त्रिशुल",
            "prakash": "प्रकश",
            "prem": "प्रेम",
            "krishna": "कृष्ण",
            "kripaya": "कृपया",
            "prithvi": "पृथ्वी",
            "swagat": "स्वागत",
            "vishwa": "विश्व",
            "chandra": "चंद्र",
            "surya": "सूर्य",
            "yatra": "यात्रा",
            "mitra": "मित्र",
            "patra": "पत्र",
            "prashn": "प्रश्न",
            "uttar": "उत्तर",
            "vakya": "वाक्य",
            "vidya": "विद्या",
            "school": "स्कूल",
            "vidyalaya": "विद्यालय",
        }
        for rom, dev in expected.items():
            with self.subTest(word=rom):
                self.assertEqual(transliterate_to_hindi(rom), dev)

    def test_nasals_anusvara_chandrabindu_and_visarga(self) -> None:
        expected = {
            "ganga": "गंगा",
            "mangal": "मंगल",
            "jangal": "जंगल",
            "dangal": "दंगल",
            "langur": "लंगूर",
            "angur": "अंगूर",
            "sangam": "संगम",
            "sangat": "संगत",
            "shankar": "शंकर",
            "patang": "पतंग",
            "surang": "सुरंग",
            "tarang": "तरंग",
            "pankha": "पंखा",
            "bhang": "भंग",
            "rang": "रंग",
            "sang": "संग",
            "kanya": "कन्या",
            "manyata": "मन्यता",
            "anya": "अन्या",
            "bandar": "बंदर",
            "mandir": "मंदिर",
            "sandesh": "संदेश",
            "sundar": "सुंदर",
            "hindi": "हिंदी",
            "haan": "हाँ",
            "yahan": "यहाँ",
            "wahan": "वहाँ",
            "kahan": "कहाँ",
            "gaon": "गाँव",
            "chaand": "चाँद",
            "main": "मैं",
            "mein": "में",
            "hain": "हैं",
            "hoon": "हूँ",
            "nahi": "नहीं",
            "dukh": "दुःख",
            "aM": "अं",
            "a.n": "अं",
            "a.n.": "अं।",
            "an^": "अँ",
            "aH": "अः",
        }
        for rom, dev in expected.items():
            with self.subTest(word=rom):
                self.assertEqual(transliterate_to_hindi(rom), dev)

    def test_nuqta_consonants_and_loanword_sounds(self) -> None:
        expected = {
            "kagaz": "कागज़",
            "zindagi": "ज़िंदगी",
            "zameen": "ज़मीन",
            "safar": "सफ़र",
            "waqt": "वक्त",
            "bazaar": "बाज़ार",
            "qalam": "क़लम",
            "faisla": "फ़ैस्ला",
            "firozabad": "फ़िरोज़ाबाद",
            "ghaziabad": "ग़ाज़ियाबाद",
            "faridabad": "फ़रीदाबाद",
        }
        for rom, dev in expected.items():
            with self.subTest(word=rom):
                self.assertEqual(transliterate_to_hindi(rom), dev)

    def test_hard_soft_c_and_english_loanwords(self) -> None:
        expected = {
            "doctor": "डॉक्टर",
            "doktor": "डॉक्टर",
            "daktor": "डॉक्टर",
            "dactar": "डॉक्टर",
            "computer": "कंप्यूटर",
            "college": "कॉलेज",
            "office": "ऑफिस",
            "hospital": "हॉस्पिटल",
            "police": "पुलिस",
            "ticket": "टिकट",
            "pocket": "पॉकेट",
            "rocket": "रॉकेट",
            "packet": "पैकेट",
            "cricket": "क्रिकेट",
            "clock": "क्लोक",
            "click": "क्लिक",
            "car": "कार",
            "cup": "कप",
            "class": "क्लास",
            "city": "सिटी",
            "center": "सेंटर",
            "cycle": "साइकिल",
            "notice": "नोटिस",
            "service": "सर्विस",
            "music": "म्यूजिक",
            "topic": "टॉपिक",
            "public": "पब्लिक",
            "accha": "अच्छा",
            "achha": "अच्छा",
            "chai": "चाय",
            "sach": "सच",
            "chawal": "चावल",
        }
        for rom, dev in expected.items():
            with self.subTest(word=rom):
                self.assertEqual(transliterate_to_hindi(rom), dev)

    def test_compound_suffixes_engine_and_indian_places(self) -> None:
        # Engine-only (bypassing dictionary) checks for unseen compound words & nasals.
        engine_expected = {
            "dungarpur": "दुंगरपुर",
            "mungarpur": "मुंगरपुर",
            "bharatpur": "भरतपुर",
            "shivgarh": "शिवगढ़",
            "ramgarh": "रमगढ़",
            "garh": "गढ़",
            "ganeshnagar": "गनेशनगर",
            "kishanganj": "किशनगंज",
            "shantinagar": "शंतिनगर",
            "rampur": "रमपुर",
            "kanpur": "कनपुर",
            "nagpur": "नगपुर",
            "rampoor": "रमपूर",
            "somnath": "सोमनाथ",
            "amarnath": "अमरनाथ",
            "ganga": "गंगा",
            "mangal": "मंगल",
            "kanya": "कन्या",
        }
        for rom, dev in engine_expected.items():
            with self.subTest(engine_word=rom):
                self.assertEqual(_phonetic_word(rom), dev)

        # Full transliteration checks for Indian states, districts, and cities.
        places = {
            "dungarpur": "डूंगरपुर",
            "doongarpur": "डूंगरपुर",
            "jaipur": "जयपुर",
            "jodhpur": "जोधपुर",
            "udaipur": "उदयपुर",
            "bikaner": "बीकानेर",
            "banswara": "बांसवाड़ा",
            "bhilwara": "भीलवाड़ा",
            "chittorgarh": "चित्तौड़गढ़",
            "hanumangarh": "हनुमानगढ़",
            "pratapgarh": "प्रतापगढ़",
            "jaisalmer": "जैसलमेर",
            "barmer": "बाड़मेर",
            "bharatpur": "भरतपुर",
            "rajasthan": "राजस्थान",
            "gujarat": "गुजरात",
            "maharashtra": "महाराष्ट्र",
            "delhi": "दिल्ली",
            "mumbai": "मुंबई",
            "kolkata": "कोलकाता",
            "chennai": "चेन्नई",
            "hyderabad": "हैदराबाद",
            "bangalore": "बेंगलुरु",
            "bengaluru": "बेंगलुरु",
            "lucknow": "लखनऊ",
            "varanasi": "वाराणसी",
            "ahmedabad": "अहमदाबाद",
            "chandigarh": "चंडीगढ़",
            "aligarh": "अलीगढ़",
        }
        for rom, dev in places.items():
            with self.subTest(place=rom):
                self.assertEqual(transliterate_to_hindi(rom), dev)

    def test_vowels_diphthongs_and_single_letter_itrans(self) -> None:
        expected = {
            "a": "अ",
            "aa": "आ",
            "i": "इ",
            "ee": "ई",
            "ii": "ई",
            "u": "उ",
            "oo": "ऊ",
            "uu": "ऊ",
            "e": "ए",
            "ai": "ऐ",
            "o": "ओ",
            "au": "औ",
            "A": "आ",
            "I": "ई",
            "U": "ऊ",
            "E": "ऐ",
            "O": "औ",
            "aao": "आओ",
            "jaao": "जाओ",
            "gaya": "गया",
            "gaye": "गये",
            "hue": "हुए",
            "om": "ओम",
            "ek": "एक",
        }
        for rom, dev in expected.items():
            with self.subTest(vowel=rom):
                self.assertEqual(transliterate_to_hindi(rom), dev)


class TestHindiCasePunctuationAndBoundaryCases(unittest.TestCase):
    def test_capitalization_digits_and_punctuation(self) -> None:
        self.assertEqual(
            transliterate_to_hindi("Namaste Bharat! Mera naam Rahul hai."),
            "नमस्ते भारत! मेरा नाम राहुल है।",
        )
        self.assertEqual(transliterate_to_hindi("NAMASTE"), "नमस्ते")
        self.assertEqual(transliterate_to_hindi("THAKUR"), "थकुर")
        self.assertEqual(transliterate_to_hindi("DOCTOR"), "डॉक्टर")
        self.assertEqual(transliterate_to_hindi("DUNGaRPUR"), "डूंगरपुर")
        self.assertEqual(transliterate_to_hindi("Mera"), "मेरा")
        self.assertEqual(transliterate_to_hindi("Jaipur"), "जयपुर")
        self.assertEqual(transliterate_to_hindi("2026", convert_digits=True), "२०२६")
        self.assertEqual(transliterate_to_hindi("2026", convert_digits=False), "2026")
        self.assertEqual(transliterate_to_hindi("100%"), "100%")
        self.assertEqual(transliterate_to_hindi("hello.", danda_period=False), "हेल्लो.")
        self.assertEqual(transliterate_to_hindi("hello.", danda_period=True), "हेल्लो।")
        self.assertEqual(transliterate_to_hindi("..."), "।।।")
        self.assertEqual(transliterate_to_hindi("a. b."), "अ। ब।")

    def test_multiline_mixed_script_emojis_and_degenerate_inputs(self) -> None:
        self.assertEqual(transliterate_to_hindi(""), "")
        self.assertEqual(transliterate_to_hindi("   \t\n  "), "   \t\n  ")
        self.assertEqual(transliterate_word_to_hindi(""), "")
        self.assertEqual(transliterate_to_hindi("namaste\nbharat\r\n2026"), "नमस्ते\nभारत\r\n2026")
        self.assertEqual(transliterate_to_hindi("namaste 🙏 bharat 🇮🇳"), "नमस्ते 🙏 भारत 🇮🇳")
        self.assertEqual(transliterate_to_hindi("मैं Jaipur से हूँ!"), "मैं जयपुर से हूँ!")
        self.assertEqual(transliterate_to_hindi("12345"), "12345")
        self.assertEqual(transliterate_to_hindi("^"), "^")
        self.assertEqual(transliterate_to_hindi("^^"), "^^")
        self.assertEqual(transliterate_to_hindi(".n"), "।न")
        self.assertEqual(transliterate_to_hindi("a."), "अ।")
        self.assertEqual(transliterate_to_hindi("a..n"), "अ।।न")
        self.assertEqual(transliterate_to_hindi("n^"), "न्^")
        self.assertEqual(transliterate_to_hindi("M"), "म")
        self.assertEqual(transliterate_to_hindi("H"), "ह")
        self.assertEqual(transliterate_to_hindi("aaaa"), "आआ")
        self.assertEqual(transliterate_to_hindi("k" * 60), ("क्" * 59) + "क")

    def test_word_overrides_edge_cases(self) -> None:
        self.assertEqual(
            transliterate_to_hindi("main pahaad par gaya", word_overrides={"pahaad": "पहाड"}),
            "मैं पहाड पर गया",
        )
        # Case-insensitive override key and multiple occurrences.
        self.assertEqual(
            transliterate_to_hindi(
                "PAHAAD aur pahaad 2026.",
                convert_digits=True,
                danda_period=True,
                word_overrides={"Pahaad": "पहाड"},
            ),
            "पहाड और पहाड २०२६।",
        )
        # Empty override falls back to normal transliteration.
        self.assertEqual(
            transliterate_to_hindi("pahaad", word_overrides={"pahaad": ""}),
            "पहाड़",
        )


class TestHindiSuggestionsAndBoard(unittest.TestCase):
    def test_ranked_suggestions_for_key_cases(self) -> None:
        pahaad_sugs = suggest_hindi_words("pahaad", limit=6)
        self.assertEqual(pahaad_sugs[0], "पहाड़")
        self.assertTrue(any(s in pahaad_sugs for s in ("पहाड", "पहाद")))

        doctor_sugs = suggest_hindi_words("doctor", limit=6)
        self.assertEqual(doctor_sugs[0], "डॉक्टर")
        self.assertIn("डॉक्टर", suggest_hindi_words("doc", limit=6))

        dungarpur_sugs = suggest_hindi_words("dungarpur", limit=6)
        self.assertEqual(dungarpur_sugs[0], "डूंगरपुर")
        self.assertIn("डुंगरपुर", dungarpur_sugs)
        self.assertFalse(any("ङ" in s or "ण" in s or "्" in s for s in dungarpur_sugs))
        self.assertIn("डूंगर", suggest_hindi_words("dungar", limit=6))

        # Prefix suggestions for short fragments.
        prefix_sugs = suggest_hindi_words("pah", limit=6)
        self.assertIn("पहाड़", prefix_sugs)
        self.assertIn("पहला", prefix_sugs)

        # Unseen English-like words get retroflex, hard-c, and chandra-o variants.
        self.assertIn("प्रॉक्टोर", suggest_hindi_words("proctor", limit=6))
        self.assertIn("डॉग", suggest_hindi_words("dog", limit=6))
        self.assertIn("टॉप", suggest_hindi_words("top", limit=6))
        self.assertIn("ठकुर", suggest_hindi_words("thakur", limit=6))

        # Uppercase input produces clean Hindi suggestions without ITRANS garbage.
        namaste_sugs = suggest_hindi_words("NAMASTE", limit=6)
        self.assertEqual(namaste_sugs[0], "नमस्ते")
        self.assertFalse(any("ण" in s for s in namaste_sugs))

    def test_suggestion_invariants_across_many_words(self) -> None:
        self.assertEqual(suggest_hindi_words(""), [])
        self.assertEqual(suggest_hindi_words("   \t  "), [])
        self.assertEqual(suggest_hindi_words("doctor", limit=0), [])
        self.assertEqual(len(suggest_hindi_words("doctor", limit=1)), 1)
        self.assertLessEqual(len(suggest_hindi_words("doctor", limit=20)), 20)

        samples = (
            "doctor", "dungarpur", "dungar", "mungarpur", "jaipur", "jodhpur",
            "udaipur", "bikaner", "mumbai", "delhi", "kolkata", "chennai",
            "namaste", "pahaad", "ganga", "mangal", "kanya", "patang", "rang",
            "sang", "bhang", "surang", "shantinagar", "kishanganj", "city",
            "cycle", "cricket", "office", "hospital", "college", "computer",
            "thakur", "dost", "top", "dog", "proctor", "NAMASTE", "THAKUR",
            "a.n", "aM", "aH", "n^", "a", "k", "z", "ng", "ny", "  doctor  ",
        )
        bad_starts = ("ड़", "ढ़", "ण")
        for word in samples:
            with self.subTest(sample=word):
                sugs = suggest_hindi_words(word, limit=6)
                self.assertTrue(sugs)
                self.assertLessEqual(len(sugs), 6)
                self.assertEqual(len(sugs), len(set(sugs)))
                for cand in sugs:
                    self.assertFalse(cand.startswith(bad_starts), f"Unexpected start in {cand!r} for {word!r}")
                # Determinism check.
                self.assertEqual(sugs, suggest_hindi_words(word, limit=6))

        # `.n` anusvara marker must never be mutated into `.ण`.
        self.assertFalse(any(".ण" in s for s in suggest_hindi_words("a.n", limit=6)))

        # Non-alphabetic / Devanagari inputs should not crash.
        for other in ("🙏", "12345", "नमस्ते", "..."):
            with self.subTest(other=other):
                sugs = suggest_hindi_words(other, limit=6)
                self.assertIsInstance(sugs, list)
                self.assertLessEqual(len(sugs), 6)

    def test_extract_last_word_and_akshar_board(self) -> None:
        self.assertEqual(extract_last_word("namaste pahaad"), "pahaad")
        self.assertEqual(extract_last_word("namaste a.n"), "a.n")
        self.assertEqual(extract_last_word("namaste a.n."), "")
        self.assertEqual(extract_last_word("namaste n^"), "n^")
        self.assertEqual(extract_last_word("line1\ndungarpur"), "dungarpur")
        self.assertEqual(extract_last_word("मैं Jaipur"), "Jaipur")
        self.assertEqual(extract_last_word("namaste "), "")
        self.assertEqual(extract_last_word("namaste 123"), "")
        self.assertEqual(extract_last_word(""), "")

        self.assertEqual(len(HINDI_AKSHAR_BOARD), 4)
        for group_name, chars in HINDI_AKSHAR_BOARD:
            self.assertTrue(group_name)
            self.assertGreater(len(chars), 5)
            self.assertEqual(len(chars), len(set(chars)))
        all_chars = {ch for _g, chars in HINDI_AKSHAR_BOARD for ch in chars}
        for required in ("अ", "आ", "ा", "ि", "ी", "ु", "ू", "ं", "ँ", "ः", "्", "क", "ड़", "ढ़", "।", "₹"):
            self.assertIn(required, all_chars)

    def test_extract_word_at_caret_and_typing_guide(self) -> None:
        from eg_lipi.hindi_guide import (
            AKSHAR_TYPING_HINTS,
            HINDI_TYPING_GUIDE,
            format_typing_guide_text,
        )

        sentence = "main doctor hoon"
        self.assertEqual(extract_word_at_caret(sentence, 0), "")
        self.assertEqual(extract_word_at_caret(sentence, 2), "main")
        self.assertEqual(extract_word_at_caret(sentence, 4), "main")
        self.assertEqual(extract_word_at_caret(sentence, 5), "doctor")
        self.assertEqual(extract_word_at_caret("main  doctor", 5), "")
        self.assertEqual(extract_word_at_caret(sentence, 8), "doctor")
        self.assertEqual(extract_word_at_caret(sentence, 11), "doctor")
        self.assertEqual(extract_word_at_caret(sentence, len(sentence)), "hoon")
        self.assertEqual(extract_word_at_caret("a.n b", 3), "a.n")
        self.assertEqual(extract_word_at_caret("a.n b", 1), "a.n")
        self.assertEqual(extract_word_at_caret("", 0), "")

        self.assertGreaterEqual(len(HINDI_TYPING_GUIDE), 4)
        guide_txt = format_typing_guide_text()
        self.assertIn("Alt+1 .. Alt+8", guide_txt)
        self.assertIn("doctor → डॉक्टर", guide_txt)
        self.assertIn("a.n", guide_txt)
        self.assertIn("ड़", AKSHAR_TYPING_HINTS)
        self.assertIn("क्ष", AKSHAR_TYPING_HINTS)

    def test_indian_english_hinglish_and_verbatim_english_suggestions(self) -> None:
        from eg_lipi.hindi_english_words import HINGLISH_WORDS
        from eg_lipi.hindi_lexicon import COMMON_WORDS
        from eg_lipi.hindi_places import PLACES_AND_WORDS

        # Hinglish dictionary must never shadow core Hindi words or places.
        self.assertEqual(set(HINGLISH_WORDS) & set(COMMON_WORDS), set())
        self.assertEqual(set(HINGLISH_WORDS) & set(PLACES_AND_WORDS), set())

        # Exact user-reported sentence.
        self.assertEqual(transliterate_to_hindi("mera stand clear hai"), "मेरा स्टैंड क्लियर है")
        self.assertEqual(
            transliterate_to_hindi("mera stand clear hai aur doctor payment online booking ready hai"),
            "मेरा स्टैंड क्लियर है और डॉक्टर पेमेंट ऑनलाइन बुकिंग रेडी है",
        )

        # Broad Indian-English Hinglish vocabulary checks.
        hinglish_expected = {
            "stand": "स्टैंड",
            "standing": "स्टैंडिंग",
            "clear": "क्लियर",
            "clean": "क्लीन",
            "start": "स्टार्ट",
            "state": "स्टेट",
            "status": "स्टेटस",
            "stage": "स्टेज",
            "staff": "स्टाफ",
            "study": "स्टडी",
            "style": "स्टाइल",
            "story": "स्टोरी",
            "strong": "स्ट्रांग",
            "standard": "स्टैंडर्ड",
            "smart": "स्मार्ट",
            "special": "स्पेशल",
            "hand": "हैंड",
            "land": "लैंड",
            "brand": "ब्रांड",
            "grand": "ग्रैंड",
            "back": "बैक",
            "black": "ब्लैक",
            "track": "ट्रैक",
            "trade": "ट्रेड",
            "trend": "ट्रेंड",
            "traffic": "ट्रैफिक",
            "transfer": "ट्रांसफर",
            "travel": "ट्रैवल",
            "drive": "ड्राइव",
            "dream": "ड्रीम",
            "drink": "ड्रिंक",
            "dress": "ड्रेस",
            "plan": "प्लान",
            "scan": "स्कैन",
            "app": "ऐप",
            "map": "मैप",
            "chat": "चैट",
            "near": "नियर",
            "dear": "डियर",
            "year": "ईयर",
            "real": "रियल",
            "deal": "डील",
            "read": "रीड",
            "easy": "इजी",
            "payment": "पेमेंट",
            "comment": "कमेंट",
            "document": "डॉक्यूमेंट",
            "government": "गवर्नमेंट",
            "management": "मैनेजमेंट",
            "booking": "बुकिंग",
            "typing": "टाइपिंग",
            "question": "क्वेश्चन",
            "condition": "कंडीशन",
            "position": "पोजीशन",
            "location": "लोकेशन",
            "information": "इंफॉर्मेशन",
            "application": "एप्लीकेशन",
            "default": "डिफ़ॉल्ट",
            "perfect": "परफेक्ट",
            "select": "सिलेक्ट",
            "product": "प्रोडक्ट",
            "forward": "फॉरवर्ड",
            "happy": "हैप्पी",
            "ready": "रेडी",
            "details": "डिटेल्स",
        }
        for rom, dev in hinglish_expected.items():
            with self.subTest(hinglish=rom):
                self.assertEqual(transliterate_to_hindi(rom), dev)

        # Unseen words still get Indian-English variants (retroflex, ै, -ear, -tion, -ing).
        self.assertIn("स्ट्रैंड", suggest_hindi_words("strand", limit=8))
        self.assertIn("स्मियर", suggest_hindi_words("smear", limit=8))
        self.assertTrue(any(s.endswith("शन") for s in suggest_hindi_words("gration", limit=8)))
        self.assertTrue(any(s.endswith("िंग") for s in suggest_hindi_words("blazing", limit=8)))

        # Original English word appears as last option for Hinglish typing when limit >= 2.
        stand_sugs = suggest_hindi_words("stand", limit=8)
        self.assertEqual(stand_sugs[0], "स्टैंड")
        self.assertEqual(stand_sugs[-1], "stand")
        self.assertEqual(suggest_hindi_words("clear", limit=8)[-1], "clear")
        self.assertEqual(suggest_hindi_words("doctor", limit=8)[-1], "doctor")
        # limit=1 still returns the primary Devanagari suggestion.
        self.assertEqual(suggest_hindi_words("stand", limit=1), ["स्टैंड"])

        # Hindi place compounds must not get spurious `ै` from English cluster rules.
        self.assertFalse(any("ै" in s for s in suggest_hindi_words("dungarpur", limit=8)))

    def test_sh_to_retroflex_ss_suggestions(self) -> None:
        # `sh` should always offer retroflex `ष` logically (no hardcoding required).
        for rom, expected_ss in (
            ("upanishad", "उपनिषद"),
            ("parishad", "परिषद"),
            ("purush", "पुरुष"),
            ("poshan", "पोषण"),
            ("manushya", "मनुष्य"),
            ("bhavishya", "भविष्य"),
            ("vishesh", "विशेष"),
            ("jyotish", "ज्योतिष"),
        ):
            with self.subTest(sh_word=rom):
                sugs = suggest_hindi_words(rom, limit=8)
                self.assertIn(expected_ss, sugs, f"Expected {expected_ss!r} in {sugs!r}")
        self.assertIn("उपनिषद", suggest_hindi_words("upanishad", limit=4))

    def test_general_indian_english_g2p_unseen_words(self) -> None:
        from eg_lipi.hindi_english_words import HINGLISH_WORDS
        from eg_lipi.hindi_lexicon import COMMON_WORDS
        from eg_lipi.hindi_loanwords import LOAN_WORDS
        from eg_lipi.hindi_places import PLACES_AND_WORDS

        # Confirm these technical words are solved LOGICALLY (not hardcoded).
        all_dicts = set(COMMON_WORDS) | set(LOAN_WORDS) | set(PLACES_AND_WORDS) | set(HINGLISH_WORDS)
        g2p_expected = {
            "conductor": "कंडक्टर",
            "inductor": "इंडक्टर",
            "semiconductor": "सेमीकंडक्टर",
            "constructor": "कंस्ट्रक्टर",
            "instructor": "इंस्ट्रक्टर",
            "conduct": "कंडक्ट",
            "construct": "कंस्ट्रक्ट",
            "instruct": "इंस्ट्रक्ट",
            "inspect": "इंस्पेक्ट",
            "inject": "इंजेक्ट",
            "projector": "प्रोजेक्टर",
            "protector": "प्रोटेक्टर",
            "selector": "सेलेक्टर",
            "injector": "इंजेक्टर",
            "reflector": "रेफ्लेक्टर",
            "abductor": "अब्डक्टर",
            "deductor": "डेडक्टर",
            "vector": "वेक्टर",
            "indicator": "इंडिकेटर",
            "sensor": "सेंसर",
            "cursor": "करसर",
            "processor": "प्रोसेसर",
            "controller": "कंट्रोलर",
            "cooler": "कूलर",
            "heater": "हीटर",
            "dealer": "डीलर",
            "trailer": "ट्रेलर",
            "number": "नंबर",
            "member": "मेंबर",
            "rubber": "रबर",
            "winter": "विंटर",
            "summer": "समर",
            "runner": "रनर",
            "coder": "कोडर",
            "proctor": "प्रोक्टर",
        }
        for word, expected in g2p_expected.items():
            with self.subTest(g2p_word=word):
                if word not in ("number", "member", "winter", "summer"):
                    self.assertNotIn(word, all_dicts, f"{word} should be solved logically, not hardcoded")
                self.assertEqual(transliterate_to_hindi(word), expected)
                sugs = suggest_hindi_words(word, limit=8)
                self.assertEqual(sugs[0], expected)
                self.assertEqual(sugs[-1], word)

    def test_transliterator_performance_sanity(self) -> None:
        sentence = "namaste bharat! mera naam rahul hai aur main dungarpur se doctor hoon. "
        started = time.perf_counter()
        for _ in range(100):
            out = transliterate_to_hindi(sentence)
            self.assertIn("डूंगरपुर", out)
            self.assertIn("डॉक्टर", out)
        for w in ("doctor", "dungarpur", "namaste", "pahaad", "ganga", "kanya", "computer", "cricket"):
            for _ in range(10):
                self.assertTrue(suggest_hindi_words(w, limit=6))
        self.assertLess(time.perf_counter() - started, 2.0)
