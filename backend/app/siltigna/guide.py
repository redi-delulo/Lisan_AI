"""Siltigna sound and spelling guide.

Facts and example words are adapted from the Wikipedia article "Siltʼe language"
(https://en.wikipedia.org/wiki/Silt%CA%BCe_language), licensed CC BY-SA 4.0, which in turn cites
Gutt & Hussein Mohammed (1997) and Gutt (1983, 1997). This guide section is therefore shared under
CC BY-SA 4.0 with that attribution. It contains facts about the language, not dictionary data.
"""
from __future__ import annotations

ATTRIBUTION = {
    "text": "Adapted from the Wikipedia article “Siltʼe language” (CC BY-SA 4.0), which cites Gutt & Hussein Mohammed (1997) and Gutt (1983, 1997).",
    "url": "https://en.wikipedia.org/wiki/Silt%CA%BCe_language",
    "license": "CC BY-SA 4.0",
}

FACTS = [
    "Siltigna (Siltʼe, ስልጥኘ, also called የስልጤ አፍ) is an Ethiopian Semitic language, spoken mainly in the Siltʼe Zone and by Siltʼe people in cities such as Addis Ababa.",
    "It has been written in the Geʽez (Ethiopic) script — the same letters as Amharic — since at least the 1980s.",
    "Siltigna has 5 short and 5 long vowels (10 in total). The Ethiopic script has only 7 vowel forms, so writing does not show whether a vowel is long or short.",
    "Short “a” is often pronounced like the “ə” in Amharic, and short vowels can become almost silent at the end of a phrase.",
    "Every consonant except h and ʔ (glottal stop) can be doubled (“geminated”). The script does not show doubling either, so learners must learn it by ear.",
    "Because there are few word pairs that differ only by vowel length, missing length marks rarely cause misunderstanding.",
    "The sound p is rare (only a few words in the Azarnat dialect), and ʔ is often dropped, as in Amharic.",
    "Dialects include Azernet-Berbere, Silti, Wuriro, Ulbareg and Wolane. Spelling and words can differ between dialects.",
]

# How the 7 Ethiopic vowel orders are read in Siltigna, with examples (Ethiopic, transcription, meaning).
VOWEL_ORDERS = [
    {"order": "1st (ä)", "example_letter": "ለ", "reads_as": "a (short)", "examples": [["አለፈ", "alafa", "he passed"]]},
    {"order": "2nd (u)", "example_letter": "ሉ", "reads_as": "u or uu", "examples": [["ሙት", "mut", "death"], ["ሙት", "muut", "thing"]]},
    {"order": "3rd (i)", "example_letter": "ሊ", "reads_as": "ii (long); short i at the end of a word or before certain endings",
     "examples": [["ኢን", "iin", "eye"], ["መሪ", "mari", "friend"], ["መሪከ", "marika", "his friend"], ["ባሊ", "baali", "people said"]]},
    {"order": "4th (a)", "example_letter": "ላ", "reads_as": "aa (long)", "examples": [["ጋራሽ", "gaaraaš", "your (f.) house"]]},
    {"order": "5th (e)", "example_letter": "ሌ", "reads_as": "e or ee", "examples": [["ኤፌ", "eeffe", "he covered"]]},
    {"order": "6th (ə)", "example_letter": "ል", "reads_as": "i — or no vowel at all", "examples": [["እንግር", "ingir", "foot"], ["አስሮሽት", "asroošt", "twelve"]]},
    {"order": "7th (o)", "example_letter": "ሎ", "reads_as": "o or oo", "examples": [["ቆጬ", "kʼočʼe", "tortoise"], ["ቆጬ", "kʼoočʼe", "he cut"]]},
]


def guide() -> dict:
    return {"facts": FACTS, "vowel_orders": VOWEL_ORDERS, "attribution": ATTRIBUTION}


def ai_notes() -> str:
    """Short, factual notes given to the AI so it explains Siltigna sounds and spelling correctly."""
    return (
        "\n\nSILTIGNA SOUND AND SPELLING FACTS (from published linguistic descriptions; use them to explain pronunciation and spelling, "
        "never to make up words): Siltigna is written in Ethiopic script like Amharic. It has 5 short and 5 long vowels but the script "
        "shows only 7 vowel forms, so vowel length and consonant doubling are not written. 1st order (ä) reads a; 2nd u/uu; 3rd mostly ii; "
        "4th aa; 5th e/ee; 6th i or no vowel; 7th o/oo. Short a often sounds like ə. Dialects (Azernet-Berbere, Silti, Wuriro, Ulbareg, Wolane) differ, "
        "so say when a word may vary by dialect."
    )
