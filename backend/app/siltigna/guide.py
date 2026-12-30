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


# Amharic and Arabic translations of the same facts (also CC BY-SA 4.0, same attribution).
# They still need a native-speaker review. Ethiopic examples and transcriptions are never translated.
FACTS_TR = {
    "am": [
        "ስልጥኛ (ስልጤ፣ ስልጥኘ፣ «የስልጤ አፍ» ተብሎም ይጠራል) የኢትዮጵያ ሴማዊ ቋንቋ ነው፤ በዋናነት በስልጤ ዞንና እንደ አዲስ አበባ ባሉ ከተሞች በሚኖሩ የስልጤ ሰዎች ይነገራል።",
        "ቢያንስ ከ1980ዎቹ ጀምሮ በግዕዝ (ኢትዮጵያ) ፊደል — ከአማርኛ ጋር በተመሳሳይ ፊደላት — ይጻፋል።",
        "ስልጥኛ 5 አጭርና 5 ረጅም አናባቢዎች (በድምሩ 10) አሉት። የግዕዝ ፊደል ግን 7 የአናባቢ ቅርጾች ብቻ ስላሉት፣ አጻጻፉ አናባቢው ረጅም ወይም አጭር መሆኑን አያሳይም።",
        "አጭሩ «a» ብዙ ጊዜ እንደ አማርኛው «ə» ይነበባል፤ አጫጭር አናባቢዎችም በሐረግ መጨረሻ ላይ ከሞላ ጎደል ጸጥ ሊሉ ይችላሉ።",
        "ከh እና ʔ (የጉሮሮ ማቆሚያ) በስተቀር ሁሉም ተነባቢዎች ሊጠብቁ («ሊደገሙ») ይችላሉ። ፊደሉ መጥበቅንም አያሳይም፤ ስለዚህ ተማሪዎች በጆሮ መማር አለባቸው።",
        "በአናባቢ ርዝመት ብቻ የሚለያዩ የቃላት ጥንዶች ጥቂት ስለሆኑ፣ የርዝመት ምልክት አለመኖሩ ብዙም አለመግባባት አያስከትልም።",
        "የp ድምፅ ብርቅ ነው (በአዘርነት ቀበሌኛ ውስጥ በጥቂት ቃላት ብቻ)፤ ʔ ደግሞ እንደ አማርኛው ብዙ ጊዜ ይቀራል።",
        "ቀበሌኛዎቹ አዘርነት-በርበሬ፣ ስልጢ፣ ውሪሮ፣ ኡልባረግ እና ወላኔን ያካትታሉ። አጻጻፍና ቃላት በቀበሌኛዎች መካከል ሊለያዩ ይችላሉ።",
    ],
    "ar": [
        "السلطية (سِلطي، ስልጥኘ، وتُسمّى أيضًا «የስልጤ አፍ») لغة سامية إثيوبية، يتحدث بها أساسًا أهل منطقة سلطي، والسلطيون في مدن مثل أديس أبابا.",
        "تُكتب منذ الثمانينيات على الأقل بالخط الجعزي (الإثيوبي) — بالحروف نفسها التي تُكتب بها الأمهرية.",
        "في السلطية 5 حركات قصيرة و5 طويلة (10 في المجموع). لكن للخط الجعزي 7 أشكال للحركات فقط، لذلك لا تُظهر الكتابة هل الحركة طويلة أم قصيرة.",
        "كثيرًا ما تُنطق «a» القصيرة مثل «ə» في الأمهرية، وقد تكاد الحركات القصيرة تختفي في آخر العبارة.",
        "كل الحروف الساكنة يمكن أن تُشدَّد ما عدا h وʔ (الهمزة). ولا يُظهر الخط التشديد أيضًا، فعلى المتعلم أن يتعلمه بالسماع.",
        "لأن الكلمات التي لا تختلف إلا في طول الحركة قليلة، فإن غياب علامات الطول نادرًا ما يسبب سوء فهم.",
        "صوت p نادر (في كلمات قليلة فقط في لهجة أزرنت)، وكثيرًا ما تسقط الهمزة ʔ كما في الأمهرية.",
        "من لهجاتها: أزرنت-بربري، وسلطي، وووريرو، وأولبارغ، وولاني. وقد تختلف الكتابة والكلمات بين اللهجات.",
    ],
}
# Per vowel order: (order label, reads as, [meanings in example order]).
ORDERS_TR = {
    "am": [
        ("1ኛ (ä)", "a (አጭር)", ["አለፈ"]),
        ("2ኛ (u)", "u ወይም uu", ["ሞት", "ነገር"]),
        ("3ኛ (i)", "ii (ረጅም)፤ በቃል መጨረሻ ወይም ከአንዳንድ መድረሻዎች በፊት አጭር i", ["ዓይን", "ጓደኛ", "ጓደኛው", "ሰዎች አሉ"]),
        ("4ኛ (a)", "aa (ረጅም)", ["ቤትሽ"]),
        ("5ኛ (e)", "e ወይም ee", ["ሸፈነ"]),
        ("6ኛ (ə)", "i — ወይም ምንም አናባቢ የለም", ["እግር", "አሥራ ሁለት"]),
        ("7ኛ (o)", "o ወይም oo", ["ኤሊ", "ቆረጠ"]),
    ],
    "ar": [
        ("الأول (ä)", "a (قصيرة)", ["مرّ"]),
        ("الثاني (u)", "u أو uu", ["موت", "شيء"]),
        ("الثالث (i)", "ii (طويلة)؛ وi قصيرة في آخر الكلمة أو قبل بعض اللواحق", ["عين", "صديق", "صديقه", "قال الناس"]),
        ("الرابع (a)", "aa (طويلة)", ["بيتكِ"]),
        ("الخامس (e)", "e أو ee", ["غطّى"]),
        ("السادس (ə)", "i — أو بلا حركة", ["قدم", "اثنا عشر"]),
        ("السابع (o)", "o أو oo", ["سلحفاة", "قطع"]),
    ],
}
ATTRIBUTION_TR = {
    "am": "ከዊኪፒዲያው «Siltʼe language» ጽሑፍ (CC BY-SA 4.0) የተወሰደና የተተረጎመ፤ ጽሑፉ Gutt & Hussein Mohammed (1997) እና Gutt (1983, 1997)ን ይጠቅሳል።",
    "ar": "مقتبس ومترجم من مقالة ويكيبيديا «Siltʼe language» (CC BY-SA 4.0)، التي تستشهد بـ Gutt & Hussein Mohammed (1997) وGutt (1983, 1997).",
}


def guide(lang: str = "en") -> dict:
    """The guide in English, Amharic or Arabic (any other value gives English)."""
    if lang not in FACTS_TR:
        return {"facts": FACTS, "vowel_orders": VOWEL_ORDERS, "attribution": ATTRIBUTION, "lang": "en"}
    orders = []
    for v, (label, reads, meanings) in zip(VOWEL_ORDERS, ORDERS_TR[lang]):
        orders.append({**v, "order": label, "reads_as": reads, "examples": [[e, tr, m] for (e, tr, _), m in zip(v["examples"], meanings)]})
    return {"facts": FACTS_TR[lang], "vowel_orders": orders, "attribution": {**ATTRIBUTION, "text": ATTRIBUTION_TR[lang]}, "lang": lang}


def ai_notes() -> str:
    """Short, factual notes given to the AI so it explains Siltigna sounds and spelling correctly."""
    return (
        "\n\nSILTIGNA SOUND AND SPELLING FACTS (from published linguistic descriptions; use them to explain pronunciation and spelling, "
        "never to make up words): Siltigna is written in Ethiopic script like Amharic. It has 5 short and 5 long vowels but the script "
        "shows only 7 vowel forms, so vowel length and consonant doubling are not written. 1st order (ä) reads a; 2nd u/uu; 3rd mostly ii; "
        "4th aa; 5th e/ee; 6th i or no vowel; 7th o/oo. Short a often sounds like ə. Dialects (Azernet-Berbere, Silti, Wuriro, Ulbareg, Wolane) differ, "
        "so say when a word may vary by dialect."
    )
