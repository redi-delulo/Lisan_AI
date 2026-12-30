"""Phrase requests: everyday words and sentences we ask native Siltigna speakers to give us.

Only the English and Amharic are written here (by the Lisan team; Amharic to be checked by a native speaker).
There is no Siltigna in this file: every Siltigna answer comes from a native speaker, goes into the suggestion
queue, and is shown to students only after a reviewer approves it, like all other Siltigna content.

To add a request: add a line below. Keys never change once used (answers are linked to them).
"""
from __future__ import annotations

from typing import NamedTuple


class Prompt(NamedTuple):
    key: str
    topic: str
    english: str
    amharic: str


TOPICS = ("greetings", "family", "numbers", "food", "market", "time", "school", "body", "home")

PROMPTS: tuple[Prompt, ...] = (
    # Greetings
    Prompt("greet_hello", "greetings", "Hello", "ሰላም"),
    Prompt("greet_morning", "greetings", "Good morning (to an elder, polite)", "እንደምን አደሩ?"),
    Prompt("greet_how_m", "greetings", "How are you? (to a man)", "እንዴት ነህ?"),
    Prompt("greet_how_f", "greetings", "How are you? (to a woman)", "እንዴት ነሽ?"),
    Prompt("greet_fine", "greetings", "I am fine.", "ደህና ነኝ።"),
    Prompt("greet_thanks", "greetings", "Thank you.", "አመሰግናለሁ።"),
    Prompt("greet_welcome", "greetings", "Welcome!", "እንኳን ደህና መጡ!"),
    Prompt("greet_name_m", "greetings", "What is your name? (to a man)", "ስምህ ማን ነው?"),
    Prompt("greet_name_f", "greetings", "What is your name? (to a woman)", "ስምሽ ማን ነው?"),
    Prompt("greet_bye_m", "greetings", "Goodbye. (to a man)", "ደህና ሁን።"),
    Prompt("greet_bye_f", "greetings", "Goodbye. (to a woman)", "ደህና ሁኚ።"),
    # Family
    Prompt("fam_mother", "family", "mother", "እናት"),
    Prompt("fam_father", "family", "father", "አባት"),
    Prompt("fam_brother", "family", "brother", "ወንድም"),
    Prompt("fam_sister", "family", "sister", "እህት"),
    Prompt("fam_child", "family", "child", "ልጅ"),
    Prompt("fam_grandmother", "family", "grandmother", "ሴት አያት"),
    Prompt("fam_grandfather", "family", "grandfather", "ወንድ አያት"),
    Prompt("fam_husband", "family", "husband", "ባል"),
    Prompt("fam_wife", "family", "wife", "ሚስት"),
    # Numbers
    Prompt("num_1", "numbers", "one", "አንድ"),
    Prompt("num_2", "numbers", "two", "ሁለት"),
    Prompt("num_3", "numbers", "three", "ሶስት"),
    Prompt("num_4", "numbers", "four", "አራት"),
    Prompt("num_5", "numbers", "five", "አምስት"),
    Prompt("num_6", "numbers", "six", "ስድስት"),
    Prompt("num_7", "numbers", "seven", "ሰባት"),
    Prompt("num_8", "numbers", "eight", "ስምንት"),
    Prompt("num_9", "numbers", "nine", "ዘጠኝ"),
    Prompt("num_10", "numbers", "ten", "አስር"),
    # Food and drink
    Prompt("food_water", "food", "water", "ውሃ"),
    Prompt("food_bread", "food", "bread", "ዳቦ"),
    Prompt("food_milk", "food", "milk", "ወተት"),
    Prompt("food_coffee", "food", "coffee", "ቡና"),
    Prompt("food_hungry", "food", "I am hungry.", "ርቦኛል።"),
    Prompt("food_thirsty", "food", "I am thirsty.", "ጠምቶኛል።"),
    Prompt("food_eat_m", "food", "Come and eat! (to a man)", "ና ብላ!"),
    # Market and money
    Prompt("mkt_market", "market", "market", "ገበያ"),
    Prompt("mkt_money", "market", "money", "ገንዘብ"),
    Prompt("mkt_how_much", "market", "How much is it?", "ስንት ነው?"),
    Prompt("mkt_expensive", "market", "It is expensive.", "ውድ ነው።"),
    # Time
    Prompt("time_today", "time", "today", "ዛሬ"),
    Prompt("time_tomorrow", "time", "tomorrow", "ነገ"),
    Prompt("time_yesterday", "time", "yesterday", "ትናንት"),
    Prompt("time_morning", "time", "morning", "ጠዋት"),
    Prompt("time_night", "time", "night", "ሌሊት"),
    # School
    Prompt("sch_school", "school", "school", "ትምህርት ቤት"),
    Prompt("sch_teacher", "school", "teacher", "መምህር"),
    Prompt("sch_book", "school", "book", "መጽሐፍ"),
    Prompt("sch_learning", "school", "I am learning Siltigna.", "ስልጥኛ እየተማርኩ ነው።"),
    Prompt("sch_understand_not", "school", "I don't understand.", "አልገባኝም።"),
    Prompt("sch_again", "school", "Please say it again.", "እባክህ እንደገና በል።"),
    # Body
    Prompt("body_head", "body", "head", "ራስ"),
    Prompt("body_eye", "body", "eye", "ዓይን"),
    Prompt("body_hand", "body", "hand", "እጅ"),
    Prompt("body_foot", "body", "foot", "እግር"),
    Prompt("body_mouth", "body", "mouth", "አፍ"),
    # Home
    Prompt("home_house", "home", "house", "ቤት"),
    Prompt("home_door", "home", "door", "በር"),
    Prompt("home_come_in_m", "home", "Come in. (to a man)", "ግባ።"),
    Prompt("home_sit_m", "home", "Please sit down. (to a man)", "እባክህ ተቀመጥ።"),
)

BY_KEY = {p.key: p for p in PROMPTS}
assert len(BY_KEY) == len(PROMPTS), "duplicate prompt key"
assert all(p.topic in TOPICS for p in PROMPTS)
