"""Compact Roman-to-Devanagari typing guide and per-Akshar phonetic key hints."""

from __future__ import annotations

# Displayed inside the Akshar Board "Typing Guide" tab and the "? Typing Help" dialog.
HINDI_TYPING_GUIDE: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    (
        "Vowels & Matras (स्वर / मात्राएँ)",
        (
            ("a → अ / inherent", "e.g. kamal → कमल"),
            ("aa / A → आ (ा)", "e.g. naam → नाम"),
            ("i → इ (ि) • ee / ii → ई (ी)", "e.g. din → दिन, paani → पानी"),
            ("u → उ (ु) • oo / uu → ऊ (ू)", "e.g. subah → सुबह, phool → फूल"),
            ("e → ए (े) • ai → ऐ (ै)", "e.g. mera → मेरा, kaise → कैसे"),
            ("o → ओ (ो) • au → औ (ौ)", "e.g. dost → दोस्त, aur → और"),
            ("ri → ऋ (ृ)", "e.g. krishna → कृष्ण, amrit → अमृत"),
        ),
    ),
    (
        "Retroflex, Flaps & Nuqta (ट-वर्ग / नुक़्ता)",
        (
            ("T → ट • Th → ठ", "e.g. paTna → पट्ना (use mid-word caps)"),
            ("D → ड • Dh → ढ", "e.g. Dhol → ढोल"),
            ("R → ड़ • Rh → ढ़", "e.g. pahaR → पहाड़, baRhna → बढ़ना"),
            ("N → ण", "e.g. gaNesh → गणेश"),
            ("q → क़ • z → ज़ • f → फ़", "e.g. qalam → क़लम, zindagi → ज़िंदगी"),
        ),
    ),
    (
        "Special Marks & Conjuncts (संयुक्त अक्षर)",
        (
            ("a.n / aM → अं (ं)", "anusvara (dot above)"),
            ("an^ → अँ (ँ)", "chandrabindu (moon-dot)"),
            ("aH → अः (ः)", "visarga (two dots)"),
            ("ksh → क्ष • gya / dny → ज्ञ", "e.g. kshama → क्षमा, gyan → ज्ञान"),
            ("shr → श्र • tr → त्र", "e.g. shruti → श्रुति, mitra → मित्र"),
            ("ng → ंग • ny → न्य", "e.g. ganga → गंगा, kanya → कन्या"),
            (". → । (when enabled)", "Hindi purna viram (full stop)"),
        ),
    ),
    (
        "Smart Shortcuts & Tips",
        (
            ("Alt+1 .. Alt+8", "Pick suggestion for the word at cursor"),
            ("Keep English word", "Original English appears as last option"),
            ("Click inside any word", "Show suggestions for that word"),
            ("Indian-English Hinglish", "stand → स्टैंड, clear → क्लियर, doctor → डॉक्टर"),
            ("Place suffixes", "pur, garh, nagar, ganj, dham, nath"),
            ("ALL-CAPS / Title-Case", "NAMASTE / Mera work without ITRANS quirks"),
        ),
    ),
)

# Concise key hints appended to Akshar Board button tooltips.
AKSHAR_TYPING_HINTS: dict[str, str] = {
    "अ": "a", "आ": "aa / A", "इ": "i", "ई": "ee / ii / I", "उ": "u", "ऊ": "oo / uu / U",
    "ऋ": "ri", "ए": "e", "ऐ": "ai / E", "ओ": "o", "औ": "au / O", "अं": "a.n / aM", "अः": "aH",
    "ा": "aa", "ि": "i", "ी": "ee / ii", "ु": "u", "ू": "oo / uu", "ृ": "ri",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ं": ".n / M (after vowel)", "ँ": "n^ (after vowel)",
    "ः": "H (after vowel)", "्": "half-letter (no vowel after consonant)",
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng (legacy)",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny (legacy)",
    "ट": "T", "ठ": "Th", "ड": "D", "ढ": "Dh", "ण": "N", "ड़": "R (or mid-word d)", "ढ़": "Rh (or mid-word dh)",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v / w",
    "श": "sh", "ष": "Sh / S", "स": "s", "ह": "h",
    "क्ष": "ksh", "त्र": "tr", "ज्ञ": "gya / dny", "श्र": "shr",
    "क़": "q", "ज़": "z", "फ़": "f",
    "।": ". (with Period → । enabled)", "₹": "currency symbol",
}


def format_typing_guide_text() -> str:
    """Format the typing guide as clean plain text for the modal help dialog."""
    lines: list[str] = []
    for section_title, items in HINDI_TYPING_GUIDE:
        lines.append(f"■ {section_title}")
        for key, example in items:
            lines.append(f"   • {key:<32} {example}")
        lines.append("")
    return "\n".join(lines).rstrip()
