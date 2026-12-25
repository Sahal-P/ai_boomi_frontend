"""Deterministic rupee amounts from digits and Hindi, Hinglish, English or Malayalam number words.

Spoken Hindi amounts mix forms: "500", "पाँच सौ", "बारह सौ" (1,200), "डेढ़ सौ" (150), "ढाई हज़ार"
(2,500), "सवा लाख" (1,25,000), "साढ़े तीन सौ" (350), "पौने दो सौ" (175), "paanch sau". Anything
ambiguous (two amounts, a bare fraction, an unknown word inside a number) yields None so the
caller asks "कितने रुपये?" instead of recording a guess. English households say "five hundred",
"two thousand five hundred", "twenty-five" or "2.5k" (docs/signup-round/contract.md).

Malayalam number words (എഴുനൂറ്, ആയിരത്തഞ്ഞൂറ്, രണ്ട് ലക്ഷം) are split into the same tokens by
malayalam_numbers: OpenAI speech-to-text writes spoken Malayalam amounts as words, not digits.
"""

import re
import unicodedata
from decimal import Decimal
from fractions import Fraction

from finboy.services.ingestion import malayalam_numbers

MAX_RUPEES = 10**7  # one crore; larger spoken amounts are treated as misheard

_DIGITS = str.maketrans("०१२३४५६७८९൦൧൨൩൪൫൬൭൮൯", "01234567890123456789")
_NUMBER = re.compile(r"\d+(?:\.\d{1,2})?")
_SEPARATORS = re.compile(r"[\s,;:!?।|/()\[\]\"'“”‘’\-–—]+")


def _norm(word: str) -> str:
    """Spelling-tolerant key: no nukta, chandrabindu as anusvara, Latin lowercased."""
    word = unicodedata.normalize("NFC", word).lower().strip(".")
    return word.replace("़", "").replace("ँ", "ं")


_HINDI = """
शून्य 0|एक 1|दो 2|तीन 3|चार 4|पांच पाँच 5|छह छः छै छे 6|सात 7|आठ 8|नौ 9|दस 10|ग्यारह 11|बारह 12
तेरह 13|चौदह 14|पंद्रह पन्द्रह 15|सोलह 16|सत्रह 17|अठारह 18|उन्नीस 19|बीस 20|इक्कीस 21|बाईस 22
तेईस 23|चौबीस 24|पच्चीस 25|छब्बीस 26|सत्ताईस 27|अट्ठाईस अठ्ठाईस अठाईस 28|उनतीस 29|तीस 30
इकतीस 31|बत्तीस 32|तैंतीस तैतीस 33|चौंतीस चौतीस 34|पैंतीस पैतीस 35|छत्तीस 36|सैंतीस 37|अड़तीस 38
उनतालीस 39|चालीस 40|इकतालीस 41|बयालीस 42|तैंतालीस 43|चवालीस चौवालीस 44|पैंतालीस 45|छियालीस 46
सैंतालीस 47|अड़तालीस 48|उनचास 49|पचास 50|इक्यावन 51|बावन 52|तिरपन 53|चौवन 54|पचपन 55|छप्पन 56
सत्तावन 57|अट्ठावन अठ्ठावन 58|उनसठ 59|साठ 60|इकसठ 61|बासठ 62|तिरसठ 63|चौंसठ चौसठ 64|पैंसठ 65
छियासठ 66|सड़सठ सरसठ 67|अड़सठ 68|उनहत्तर 69|सत्तर 70|इकहत्तर 71|बहत्तर 72|तिहत्तर 73|चौहत्तर 74
पचहत्तर 75|छिहत्तर 76|सतहत्तर 77|अठहत्तर 78|उनासी उन्यासी 79|अस्सी 80|इक्यासी 81|बयासी 82|तिरासी 83
चौरासी 84|पचासी 85|छियासी 86|सत्तासी 87|अट्ठासी अठ्ठासी 88|नवासी नब्बासी 89|नब्बे 90|इक्यानवे 91
बानवे 92|तिरानवे 93|चौरानवे 94|पंचानवे पचानवे 95|छियानवे 96|सत्तानवे 97|अट्ठानवे 98|निन्यानवे निन्यानबे 99
ek 1|do 2|teen tin 3|char chaar 4|panch paanch paach 5|chhe chhah che 6|saat 7|aath 8|nau 9|das 10
gyarah gyaarah 11|barah baarah 12|terah 13|chaudah 14|pandrah 15|solah 16|satrah 17|atharah 18
unnis 19|bees 20|pachchees pachis 25|tees 30|chalis chaalis 40|pachas pachaas 50|saath 60
sattar 70|assi 80|nabbe 90
"""
WORDS: dict[str, Fraction] = {}
for _entry in re.split(r"[|\n]", _HINDI):
    *_names, _value = _entry.split() or [""]
    for _name in _names:
        WORDS[_norm(_name)] = Fraction(int(_value))
_ENGLISH_UNITS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_ENGLISH_TENS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
for _value, _name in enumerate(_ENGLISH_UNITS):
    WORDS.setdefault(_name, Fraction(_value))
for _name, _value in _ENGLISH_TENS.items():
    WORDS[_name] = Fraction(_value)
# Fractions said on their own before a multiplier: डेढ़ सौ = 150, ढाई हज़ार = 2,500.
for _name, _value in {
    "डेढ़": "3/2",
    "dedh": "3/2",
    "ढाई": "5/2",
    "अढ़ाई": "5/2",
    "dhai": "5/2",
}.items():
    WORDS[_norm(_name)] = Fraction(_value)
# Malayalam numbers below 100 and halves (ഒന്നര) stay words, like their Hindi counterparts.
WORDS.update({name: Fraction(value) for name, value in malayalam_numbers.SMALL.items()})
WORDS.update(malayalam_numbers.HALVES)

MULTIPLIERS = {
    _norm(name): value
    for names, value in (
        ("सौ sau hundred", 100),
        ("हज़ार हजार hazar hazaar hajar thousand k", 1000),
        ("लाख lakh lakhs lac", 100_000),
        ("करोड़ करोड crore crores karod", 10_000_000),
    )
    for name in names.split()
}
# Modifiers adjust the number that follows: सवा = +¼, साढ़े = +½, पौने = −¼ (of the multiplier).
MODIFIERS = {
    _norm(name): Fraction(value)
    for names, value in (
        ("सवा sawa sava", "1/4"),
        ("साढ़े साढे sadhe saadhe sade", "1/2"),
        ("पौने paune pone", "-1/4"),
    )
    for name in names.split()
}
CURRENCY = {
    _norm(name)
    for name in [
        "₹",
        "रुपये",
        "रुपए",
        "रुपया",
        "रुपयों",
        "रु",
        "rs",
        "rs.",
        "inr",
        "rupees",
        "rupee",
        "rupaye",
        "rupaiye",
        "rupay",
        "രൂപ",
        "രൂപയ്ക്ക്",
        "രൂപയുടെ",
        "രൂപയും",
        "roopa",
    ]
}


def _tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text).translate(_DIGITS)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)  # 1,200 and 1,25,000
    text = re.sub(r"(?<=\d)(?=[^\d\s.,])|(?<=[^\d\s.,])(?=\d)", " ", text)  # ₹500, 500रुपये
    tokens = [token for token in (_norm(item) for item in _SEPARATORS.split(text)) if token]
    tokens = malayalam_numbers.tokens(tokens)
    merged: list[str] = []
    for index, token in enumerate(tokens):
        previous = merged[-1] if merged else ""
        if token == "k" and not _NUMBER.fullmatch(previous):
            token = "k?"  # "2.5k" is an amount; a stray letter is not
        elif (
            token == "and"
            and (previous in WORDS or previous in MULTIPLIERS)
            and index + 1 < len(tokens)
        ):
            continue  # "two thousand and five hundred" is one amount
        elif previous in _ENGLISH_TENS and token in _ENGLISH_UNITS[1:10]:
            merged[-1] = str(_ENGLISH_TENS[previous] + _ENGLISH_UNITS.index(token))
            continue  # "twenty five" / "twenty-five"
        merged.append(token)
    return merged


def _is_amount_token(token: str) -> bool:
    return (
        bool(_NUMBER.fullmatch(token))
        or token in WORDS
        or token in MULTIPLIERS
        or (token in MODIFIERS)
    )


def _value(run: list[str]) -> Fraction | None:
    """Groups of [modifier] [number] [multiplier] with strictly falling multipliers."""
    total, last, index = Fraction(0), None, 0
    while index < len(run):
        modifier = MODIFIERS.get(run[index])
        if modifier is not None:
            index += 1
        base = None
        if index < len(run) and (_NUMBER.fullmatch(run[index]) or run[index] in WORDS):
            token = run[index]
            base = Fraction(token) if _NUMBER.fullmatch(token) else WORDS[token]
            index += 1
        multiplier = None
        if index < len(run) and run[index] in MULTIPLIERS:
            multiplier = MULTIPLIERS[run[index]]
            index += 1
        if base is None and multiplier is None:
            return None
        if modifier is not None:
            if multiplier is None:
                return None  # "साढ़े तीन" alone is not a rupee amount
            base = (base or Fraction(1)) + modifier
        group = multiplier or 1
        if last is not None and group >= last:
            return None
        total += (base if base is not None else Fraction(1)) * group
        last = group
    return total


def find_amounts(text: str, *, entry: bool = False) -> list[int]:
    """Every distinct amount (in paise) stated in text, in order of appearance.

    `entry` reads a diary entry, where the amount follows the item: a lone number word there
    counts ("ചായ ഇരുപത്", "breakfast sixty", "रोटी बीस") from 10 up, and "100+300+190" is one
    sum. Elsewhere (bank SMS, statements) a lone word still needs rupees named."""
    if entry:
        text = _SUM.sub(_added, text.translate(_DIGITS))
    tokens = _tokens(text)
    found: list[int] = []
    index = 0
    while index < len(tokens):
        if not _is_amount_token(tokens[index]):
            index += 1
            continue
        end = index
        while end < len(tokens) and _is_amount_token(tokens[end]):
            end += 1
        run = tokens[index:end]
        near_currency = (index > 0 and tokens[index - 1] in CURRENCY) or (
            end < len(tokens) and tokens[end] in CURRENCY
        )
        # A lone small word ("एक दुकान", "do") is usually not money unless rupees are named.
        lone_word = (
            len(run) == 1
            and run[0] in WORDS
            and not _NUMBER.fullmatch(run[0])
            and not near_currency
        )
        said_after_item = entry and lone_word and _after_item(tokens, index, end)
        value = None if lone_word and not said_after_item else _value(run)
        if said_after_item and value is not None and value < _SMALLEST_SAID:
            value = None  # "ചായ രണ്ട്" is two teas, not ₹2
        paise = None if value is None else value * 100
        if (
            value is not None
            and paise is not None
            and paise.denominator == 1
            and 0 < value <= MAX_RUPEES
            and int(paise) not in found
        ):
            found.append(int(paise))
        index = end
    return found


def words_and_amounts(text: str) -> list[str | Fraction]:
    """The text as its words, with each amount as one value: "sent 2.5k AED" is ["sent", 2500,
    "aed"]. Two numbers written side by side stay two, and one that can't be read is "?"."""
    tokens = _tokens(text)
    out: list[str | Fraction] = []
    index = 0
    while index < len(tokens):
        if not _is_amount_token(tokens[index]):
            out.append(tokens[index])
            index += 1
            continue
        end = index + 1
        while (
            end < len(tokens)
            and _is_amount_token(tokens[end])
            and not (_NUMBER.fullmatch(tokens[end]) and _NUMBER.fullmatch(tokens[end - 1]))
        ):
            end += 1
        value = _value(tokens[index:end])
        out.append("?" if value is None else value)
        index = end
    return out


def parse_amount(text: str, *, entry: bool = False) -> int | None:
    """Exactly one stated amount in paise, or None when absent or ambiguous."""
    amounts = find_amounts(text, entry=entry)
    return amounts[0] if len(amounts) == 1 else None


# A diary entry's amount said in words comes after its item and is at least this many rupees;
# a smaller word right after an item is usually a count ("ചായ രണ്ട്", two teas).
_SMALLEST_SAID = 10
# Digits joined by plus signs: "kuri 100+250+50+20" is one amount, ₹420.
_SUM = re.compile(r"(?<![\d.])\d+(?:\.\d{1,2})?(?:\s*\+\s*\d+(?:\.\d{1,2})?)+(?![\d.])")


def has_sum(text: str) -> bool:
    """Whether the text adds digits with plus signs, as a diary entry may: "100+300+190"."""
    return any(_total(found) >= _SMALLEST_SAID for found in _SUM.finditer(text.translate(_DIGITS)))


def _total(found: re.Match[str]) -> Decimal:
    return sum((Decimal(part) for part in re.split(r"\s*\+\s*", found[0])), Decimal(0))


def _added(found: re.Match[str]) -> str:
    total = _total(found)
    return format(total, "f") if total >= _SMALLEST_SAID else found[0]  # "2+1 offer" counts


def _after_item(tokens: list[str], start: int, end: int) -> bool:
    """A lone number word that follows the item and ends the entry, perhaps with rupees, "only"
    or a paid/got word after it: "ചായ ഇരുപത്", "salary twenty got"; never "do chai"."""
    if start == 0 or _is_amount_token(tokens[start - 1]):
        return False
    return all(
        token in CURRENCY or token in _ONLY or token in _AFTER_AMOUNT for token in tokens[end:]
    )


# Words that can stand next to a bare answer to "how many rupees?" without changing it.
_ONLY = {_norm(word) for word in ("only", "just", "सिर्फ़", "बस", "मात्र", "മാത്രം")}
# Words that can end an entry after its amount: paid, spent, got or received.
_AFTER_AMOUNT = {
    _norm(word)
    for word in (
        "paid",
        "spent",
        "gave",
        "given",
        "got",
        "received",
        "दिए",
        "दिये",
        "दिया",
        "खर्च",
        "मिले",
        "मिला",
        "मिली",
        "കൊടുത്തു",
        "കൊടുത്ത്",
        "ചെലവായി",
        "അടച്ചു",
        "കിട്ടി",
    )
}


def only_amount(text: str, *, verbs: bool = True) -> int | None:
    """The amount when a message says nothing else ("700", "₹700", "पचास", "എഴുനൂറ് രൂപ").

    It answers "how many rupees?", so a lone small number word counts here, unlike in a sentence.
    `verbs` lets a paid or got word stand beside it ("paid 700").
    """
    spare = CURRENCY | _ONLY if verbs else CURRENCY
    tokens = [token for token in _tokens(text) if token not in spare]
    if not tokens or not all(_is_amount_token(token) for token in tokens):
        return None
    if len(tokens) == 1 and WORDS.get(tokens[0], Fraction(1)).denominator != 1:
        return None  # "डेढ़" or "ഒന്നര" alone is not an amount
    value = _value(tokens)
    if value is None or not 0 < value <= MAX_RUPEES or (value * 100).denominator != 1:
        return None
    return int(value * 100)
