"""Money a household says it has now, like "I have ₹500 in hand" (SCRUM-84).

Nothing came in and nothing was spent, so it is never saved. Speech-to-text writes amounts as
digits, and the reader took "₹2000 in my hand" for income. Only a whole message that says nothing
else is read here ("got 500 in hand" is income and "കയ്യിൽ നിന്ന് 500 പോയി" is spending), so any
other word leaves the message to the reader.
"""

import re

from finboy.services.ingestion.hindi_numbers import only_amount
from finboy.services.money.personal_categories import key


def _words(text: str) -> list[str]:
    """Words without the punctuation around them; "500രൂപ" is split after the digits."""
    split = re.sub(r"(?<=\d)(?=[^\d\s.,])", " ", key(text))
    return [word for item in split.split() if (word := item.strip(".,!।;:()\"'“”‘’*"))]


def _table(*lines: str) -> frozenset[tuple[str, ...]]:
    return frozenset(tuple(_words(phrase)) for line in lines for phrase in line.split(" | "))


# Phrases that place the money with the household, whatever else the message says.
PLACES = _table(
    "in hand | in my hand | in my hands | in our hand | in our hands | on hand | with me | with us",
    "in my pocket | in my purse | in my wallet",
    "मेरे पास | हमारे पास | पास में | हाथ में | हाथ मे | जेब में | पर्स में",
    "mere paas | mere pas | hamare paas | hamare pas | paas mein | paas me",
    "haath mein | haath me | haath main | hath mein | hath me | jeb mein | jeb me",
    "കയ്യിൽ | കൈയിൽ | കൈയ്യിൽ | കയ്യിലുണ്ട് | കൈയിലുണ്ട് | കൈയ്യിലുണ്ട്",
    "കയ്യിലുള്ളത് | കൈയിലുള്ളത് | കൈയ്യിലുള്ളത് | കൈവശം | കൈവശമുണ്ട് | പോക്കറ്റിൽ | പേഴ്സിൽ",
    "kayyil | kayil | kaiyil | kayyilund | kayyilundu | kayilund | kayilundu | kayyilullath",
    "kayyilullathu | kaivasham | pocketil",
)
# Phrases that only mean it when the message says nothing else.
HELD = PLACES | _table(
    "i have | we have | left | remaining | balance | bank balance | account balance",
    "बचे हैं | बचे है | बचा है | बच गए | बच गया | bache hain | bache hai | bacha hai",
    "ഉണ്ട് | ഉള്ളത് | ഉള്ളൂ | ഉള്ളു | രൂപയുണ്ട് | രൂപയുള്ളൂ | രൂപയാണുള്ളത് | ബാക്കിയുണ്ട്",
    "undu | und | ullath | ullathu | ulloo | ullu",
)
LONGEST = max(len(phrase) for phrase in HELD)
# Words that add nothing to either.
FILLER = frozenset(
    word
    for line in (
        "i we my our me have has hv is are am the a an of and so ok there now today currently",
        "still only just about around total cash money amount right altogether",
        "मेरे मेरा हमारे अभी अब आज सिर्फ़ सिर्फ बस केवल कुल नकद नगद कैश पैसे पैसा है हैं हूँ हूं ही तो के में और",
        "mere mera hamare abhi ab aaj sirf bas kul paise paisa hai hain he h hi to me mein",
        "എന്റെ എൻ്റെ എൻറെ എനിക്ക് ഞങ്ങളുടെ ഇപ്പോൾ ഇപ്പൊ ഇപ്പോ ഇന്ന് ആകെ മൊത്തം മാത്രം മാത്രമേ",
        "കാശ് പണം പൈസ ക്യാഷ് കാഷ് ആണ് ആയി ഇനി ബാക്കി",
        "ente enikku enikk ippo ippol innu aake motham matram mathram kash kaash kashu panam",
        "anu aanu baki baaki",
    )
    for word in _words(line)
)
# "From my hand": the money went out.
FROM = frozenset(_words("നിന്ന് നിന്നും നിന്ന ninnu ninnum ninn से se"))


# Verbs that say the money moved.
MOVED = frozenset(
    word
    for line in (
        "got get getting received recieved receive collected gave give given paid pay spent spend",
        "मिले मिला मिली मिल गए गया दिए दिया दी दे",
        "mile mila mili mil gaye gaya diye diya di",
        "കിട്ടി കിട്ടിയിട്ടുണ്ട് കൊടുത്തു നൽകി",
        "kitti kittiyittund koduthu nalki",
    )
    for word in _words(line)
)


def moved(text: str) -> bool:
    """ "Got 500 in hand" or "gave 500 cash in hand": the whole message says money moved, and "in
    hand" only says how. Production's reader took these for money already there."""
    words, rest, placed, verbs, at = _words(text), [], False, False, 0
    while at < len(words):
        size = next(
            (n for n in range(LONGEST, 0, -1) if tuple(words[at : at + n]) in PLACES),
            0,
        )
        if size:
            placed, at = True, at + size
            continue
        if words[at] in MOVED:
            verbs = True
        elif words[at] not in FILLER:
            rest.append(words[at])
        at += 1
    return placed and verbs and only_amount(" ".join(rest), verbs=False) is not None


def amount(text: str) -> int | None:
    """The amount (in paise) when the whole message says only how much money there is now."""
    words, rest, held, at = _words(text), [], False, 0
    while at < len(words):
        size = next(
            (n for n in range(LONGEST, 0, -1) if tuple(words[at : at + n]) in HELD),
            0,
        )
        if size:
            held, at = True, at + size
            continue
        if words[at] not in FILLER:
            rest.append(words[at])
        at += 1
    return only_amount(" ".join(rest), verbs=False) if held else None


def mentioned(text: str) -> bool:
    """Whether a message speaks of money in hand at all, so no fast rule takes it for a payment."""
    words = _words(text)
    return any(
        tuple(words[at : at + size]) in PLACES
        and (at + size == len(words) or words[at + size] not in FROM)
        for at in range(len(words))
        for size in range(1, LONGEST + 1)
        if at + size <= len(words)
    )
