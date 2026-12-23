"""Whole messages that ask for the household's own records, and the time they name: "excel
november", "list yesterday", "ഇന്നത്തെ ലിസ്റ്റ്" (docs/next-ad-round/contract.md,
docs/day-two-round/contract.md).

Every word must belong: one that names the thing asked for, filler like "send me", or a time. So
"excel course 500" and "list price 20" are still entries.
"""

import re
from dataclasses import dataclass
from datetime import date
from typing import Literal

from finboy.services.assistant.periods import normalized, read_period
from finboy.services.money.engine import PeriodSpec
from finboy.services.money.personal_categories import key

_WORD = re.compile(r"[^\s.,!।?;:()\"'“”‘’]+")
_POSSESSIVE = re.compile(r"['’]s\b", re.IGNORECASE)


def clean(text: str) -> str:
    """One spelling per word: Malayalam's legacy letters are read as the modern ones."""
    return normalized(key(text))


def words(*lines: str) -> frozenset[str]:
    return frozenset(word for line in lines for word in clean(line).split())


ASKING = words(
    "can could you please pls send share give get make download want need me my the a an as in of",
    "for to file sheet statement report entries records list data money finboy",
    "भेजो भेजिए भेजें भेज दो दें दीजिए दे चाहिए मुझे मेरी मेरा मेरे की का के में शीट फ़ाइल फाइल",
    "bhejo bhej do dena chahiye mujhe meri mera ka ki ke mein me",
    "അയക്കൂ അയയ്ക്കൂ അയക്കാമോ അയയ്ക്കാമോ തരൂ തരാമോ വേണം എനിക്ക് എന്റെ ഒരു ഷീറ്റ് ഫയൽ ആയി",
    "ayakku ayakkoo tharu tharoo tharamo venam enikku ente oru aayi",
)
EVERYTHING = words("all everything full complete सब सारी सारा पूरी पूरा മുഴുവൻ എല്ലാം muzhuvan ellam")
# Words that only name a time; `read_period` says which one.
TIMES = words(
    "this last previous past month months week weeks year years days day today yesterday",
    "इस पिछले महीने महीना हफ़्ते हफ्ते साल दिन आज का is pichle mahine hafte saal din aaj",
    "ഈ കഴിഞ്ഞ മാസം മാസത്തെ മാസങ്ങളിലെ ആഴ്ച ആഴ്ചത്തെ വർഷം വർഷത്തെ ദിവസം ദിവസത്തെ ഇന്ന് ഇന്നലെ",
    "ee kazhinja masam masathe aazhcha varsham divasam innu innale",
)
# Records are in the past, so "कल" (yesterday or tomorrow) can only mean yesterday here.
_SAME = {
    clean(said): clean(meant)
    for said, meant in (
        ("कल", "yesterday"),
        ("kal", "yesterday"),
        ("ഇന്നത്തെ", "ഇന്ന്"),
        ("innathe", "innu"),
        ("ഇന്നലത്തെ", "ഇന്നലെ"),
        ("innalathe", "innale"),
    )
}


@dataclass(frozen=True)
class Asked:
    period: PeriodSpec | Literal["all"]
    # The time as the message named it, so FinBoy can say "send *excel last week*".
    said: str = ""


def asked_for(
    text: str, today: date, names: frozenset[str], filler: frozenset[str] = frozenset()
) -> Asked | None:
    """The time asked about when the whole message asks for one of `names`; this month when it
    names no time. None when any word doesn't belong."""
    found = [_SAME.get(word, word) for word in _WORD.findall(clean(_POSSESSIVE.sub("", text)))]
    if not any(word in names for word in found):
        return None
    rest = [word for word in found if word not in names | ASKING | filler]
    if not rest:
        return Asked(PeriodSpec())
    said = " ".join(rest)
    if all(word in EVERYTHING for word in rest):
        return Asked("all", said)
    if any(word not in TIMES and not _dated(word, today) for word in rest):
        return None
    period = read_period(f"in {said}" if re.fullmatch(r"20\d{2}", said) else said, today).period
    return Asked(period, said) if period is not None else None


def _dated(word: str, today: date) -> bool:
    """A month's name, a year or the small number in "last 3 months"."""
    if re.fullmatch(r"20\d{2}|\d{1,2}", word):
        return True
    return read_period(word, today).period is not None
