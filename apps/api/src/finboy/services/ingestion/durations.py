"""Lengths of time people write or say, read by rules: "last 7 days", "3 months", "a 2-week",
"पिछले 7 दिन", "15 दिनों", "pichle 7 din", "കഴിഞ്ഞ 7 ദിവസത്തെ", "kazhinja 7 divasam".

A count before a day, week, month or year word says how long, never how much: "outing last 7 day"
asks about a week of outings, it is not ₹7, and "milk 30 days 1800" is ₹1,800. The diary reader
blanks these spans before it reads an amount, as it blanks dates (dates.py), and a message whose
only number is a length of time asks a question (docs/whatsapp.md, "Lengths of time").
"""

import re

from finboy.services.ingestion.dates import Span, fold
from finboy.services.ingestion.dates import strip as blank

# The longest length of time each unit says; a larger count is an amount ("rent 500 month").
_MOST = {"day": 366, "week": 104, "month": 120, "year": 30}
# Without "last", "for" or the like, an English singular unit needs a small count: "7 day" is a
# week, while "maid 200 day" is a rate in rupees.
_BARE = {"day": 31, "week": 12, "month": 12, "year": 5}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90}
_ONES = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_UNITS: dict[str, str] = {
    # English, romanised Hindi and Manglish; दिन and ദിവസം say days for any count.
    r"days?|din|dino|dinon|divasam|divasathe|divasangal": "day",
    r"weeks?|wks?|hafte|hafta|hafton|aazhcha|azhcha|aazhchathe": "week",
    r"months?|mths?|mahine|mahina|mahino|mahinon|masam|maasam|masathe|maasathe|masangal": "month",
    r"years?|yrs?|saal|salon|varsham|varshathe": "year",
}
_HINDI: dict[str, str] = {
    "दिन(?:ों)?": "day",
    "हफ़?्त(?:े|ा|ों)|सप्ताह(?:ों)?": "week",
    "मही(?:ने|ना|नों)|माह": "month",
    "साल(?:ों)?|वर्ष(?:ों)?": "year",
}
# Malayalam takes endings: ദിവസത്തെ, ദിവസങ്ങൾ, ആഴ്ചയിലെ, മാസത്തെ; ർ may be written ര്‍.
_MALAYALAM: dict[str, str] = {
    "ദിവസ": "day",
    "ആഴ്ച": "week",
    "മാസ": "month",
    "വ(?:ർ|ര്‍)ഷ": "year",
}
_LEAD = (
    r"(?:\b(?:last|past|previous|prev|next|coming|for|over|within|these|those|pichle|pichhle"
    r"|pichhale|beete|agle|kazhinja|kazhinna|adutha)\s+(?:the\s+)?"
    r"|(?:पिछले|बीते|अगले|കഴിഞ്ഞ|അടുത്ത)\s*)"
)
_COUNT = (
    r"(?<![\d.,])(?P<digits>\d{1,3})(?![\d,]|\.\d)"
    rf"|\b(?P<tens>{'|'.join(_TENS)})[\s-](?P<ones>{'|'.join(_ONES)})"
)
# Units follow their count directly ("7days", "7-day", "7 दिन"), so only their end is bounded.
_UNIT = (
    "|".join(rf"(?P<l{index}>{words})\b" for index, words in enumerate(_UNITS))
    + "|"
    + "|".join(rf"(?P<h{index}>{words})(?![ऀ-ॿ])" for index, words in enumerate(_HINDI))
    + "|"
    + "|".join(rf"(?P<m{index}>{stem})[ഀ-ൿ‌‍]*" for index, stem in enumerate(_MALAYALAM))
)
_SAID = re.compile(rf"(?P<lead>{_LEAD})?(?:{_COUNT})\s*-?\s*(?:{_UNIT})")
_FAMILIES = (
    {f"l{index}": family for index, family in enumerate(_UNITS.values())}
    | {f"h{index}": family for index, family in enumerate(_HINDI.values())}
    | {f"m{index}": family for index, family in enumerate(_MALAYALAM.values())}
)


def _length(found: re.Match[str]) -> bool:
    """Whether a count before a unit is a length of time rather than an amount."""
    if found["digits"]:
        count = int(found["digits"])
    else:
        count = _TENS[found["tens"]] + _ONES.index(found["ones"]) + 1
    group = next(name for name in _FAMILIES if found[name])
    family = _FAMILIES[group]
    if not 1 <= count <= _MOST[family]:
        return False
    english_singular = group.startswith("l") and found[group] in {"day", "week", "month", "year"}
    if found["lead"] or not english_singular or count == 1:
        return True
    return count <= _BARE[family]


def spans(text: str) -> tuple[Span, ...]:
    """Where the text says a length of time, each with its "last" or "पिछले" when said."""
    return tuple(found.span() for found in _SAID.finditer(fold(text)) if _length(found))


def strip(text: str) -> str:
    """The text with its lengths of time blanked out, for reading an amount."""
    return blank(text, spans(text))
