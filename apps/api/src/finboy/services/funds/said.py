"""What people say about a Home Fund, read by rules in English, Hindi and Malayalam, also in
English letters (docs/home-fund-round/contract.md).

"sent 50000 home", "ATM 10000" and "how much is left?" count only when every word of the message
is one of the words listed here. Anything else ("sent 500 to the home tutor", "atm charge 25")
goes to the diary's reader as before, so nothing is taken for money sent home by a guess. Only
someone in a fund reaches these rules, apart from the words "home fund" themselves.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from finboy.services.funds.members import Role
from finboy.services.funds.names import same
from finboy.services.funds.topups import MAX_MINOR, Foreign
from finboy.services.ingestion import dates, durations
from finboy.services.ingestion.hindi_numbers import CURRENCY, _norm, words_and_amounts
from finboy.services.ingestion.malayalam_numbers import plain

LONGEST = 18  # words; a longer message says more than these rules know


def fold(word: str) -> str:
    """One spelling per word: no nukta, chillus and a final ു as FinBoy's number reader has them."""
    return plain(_norm(word))


def _set(*lines: str) -> frozenset[str]:
    return frozenset(fold(word) for line in lines for word in line.split())


RUPEES = frozenset(fold(word) for word in CURRENCY) | _set("rupiya rupaya roopaye രൂപയാണ് രൂപക്ക്")

# --- Money sent home ----------------------------------------------------------------------------

# Verbs that say enough on their own ("sent 50000"), and ones that need to say where to.
SENT = _set(
    "sent send sended transferred transfered remitted remit transfer remittance",
    "भेजे भेजा भेजी भेज भेजें ट्रांसफर bheje bheja bheji bhej bhejdiya bhejdiye bhejde",
    "അയച്ചു അയച്ച് അയച്ചൂ അയച്ചിട്ടുണ്ട് അയച്ചിട്ടുണ്ടേ അയച്ചിരുന്നു അയച്ചുകൊടുത്തു അയച്ചുകൊടുത്തിട്ടുണ്ട്",
    "അയച്ചേ അയച്ചതാണ് ട്രാൻസ്ഫർ",
    "ayachu ayachoo ayach ayachitund ayachittund ayachittundu ayachitundu ayachirunnu",
    "ayachukoduthu",
)
PUT = _set(
    "added add deposited deposit gave given put credited",
    "दिए दिये दिया दी दे डाले डाला डाल किए किये किया कर जोड़े जोड़ा जोड़ो जमा जमाकर",
    "diye diya di de daale dale dala daala dal kiye kiya kar jode joda jama",
    "കൊടുത്തു കൊടുത്തിട്ടുണ്ട് ഇട്ടു ഇട്ടിട്ടുണ്ട് വിട്ടു ചെയ്തു ചെയ്തിട്ടുണ്ട് ചേർക്കൂ ചേർത്തു ചേർക്കുക നൽകി",
    "koduthu koduthittund ittu ittittund vittu cheythu cheythittund cherkku cherthu nalki",
    "തന്നു തന്നിട്ടുണ്ട് thannu thannittund",
)
GOT = _set(
    "got get received recieved receive came come reached arrived",
    "मिले मिला मिली मिल आए आये आया आ गए गये गया पहुंचे पहुंचा",
    "mile mila mili mil aaye aaya aa gaye gaya pahunche pahuncha",
    "കിട്ടി കിട്ടിയിട്ടുണ്ട് വന്നു വന്നിട്ടുണ്ട് ലഭിച്ചു എത്തി",
    "kitti kittiyittund vannu vannittund labhichu ethi",
)
HOME = _set(
    "home house family hometown native naad",
    "घर घरवालों घरवाले वालों वाले परिवार गांव मायके",
    "ghar gharwalon gharwale gharwaalon parivar gaon gaanv",
    "വീട്ടിലേക്ക് വീട്ടിലേയ്ക്ക് വീട്ടിലേക്കായി വീട്ടിൽ വീട്ടുകാർക്ക് വീട് വീട്ടിലോട്ട് നാട്ടിലേക്ക് നാട്ടിലേയ്ക്ക് നാട്ടിൽ",
    "നാട്ടിലോട്ട് കുടുംബത്തിന്",
    "veettilekku veetilekku veettilekk veetilekk veettilek veetilek veettil veetil veedu",
    "veettukarkku",
    "nattilekku naattilekku nattilekk naattilekk nattil naattil veettilottu nattilottu",
)
FUND = _set(
    "fund homefund funds फंड फण्ड fandu होमफंड ഫണ്ട് ഫണ്ടിൽ ഫണ്ടിലേക്ക് ഫണ്ടിലേയ്ക്ക് ഫണ്ടിന് ഫണ്ടിന്റെ ഹോംഫണ്ട്",
    "ഹോംഫണ്ടിൽ ഹോംഫണ്ടിലേക്ക് fundil fundilekku fundilekk",
)
HOM = _set("home ഹോം ഹോമ് होम")
MONEY = _set(
    "money cash amount salary पैसे पैसा रकम paise paisa rakam",
    "പണം കാശ് പൈസ തുക പൈസയും panam kashu kaashu kaash kash thuka",
)
# How it went or what it was for: true of any transfer home, so it changes nothing.
MANNER = _set(
    "via through by using online bank account gpay google pay phonepe upi exchange lulu western",
    "union wise remitly neft imps swift app expenses expense monthly month months this household",
    "kharcha kharche kharch mahine mahina is iss इस महीने महीना खर्च खर्चा खर्चे खर्चों बैंक खाते में",
    "ബാങ്ക് ബാങ്കിൽ അക്കൗണ്ടിൽ അക്കൗണ്ടിലേക്ക് വഴി ഈ മാസം മാസത്തെ മാസത്തേക്ക് ചെലവിന് ചെലവിനായി",
    "bankil accountil accountilekku vazhi ee masam maasam masathe chelavinu chelavu",
)
# "to them" and "from them": which way the money went.
TO = _set("to ko को")
SOURCE = _set("from se से ninnu ninnum നിന്ന് നിന്നും നിന്നു")
FILLER = _set(
    "i we my me our the a to for from in into on of is was have has had just now today already and",
    "please pls plz ok okay s back it this = + only you been fresh new again more",
    "मैंने मैने मैं ने को के की का लिए लिये से पर पे में है हैं हूं अभी आज और कृपया कुल फिर",
    "maine mene main ne ko ke ki ka liye se par pe me mein hai hain hu abhi aaj aur phir",
    "ഞാൻ എന്റെ ഞങ്ങൾ ഇന്ന് ഇപ്പോൾ ഇപ്പോ ഇപ്പൊ ആയി ആണ് ഉണ്ട് ദയവായി കൂടി വീണ്ടും",
    "കയ്യിൽ കൈയിൽ കൈയ്യിൽ അടുത്ത് അടുത്തു kayyil kaiyil aduthu",
    "njan njaan ente innu ippol ippo aayi aanu undu und koodi veendum",
)
# How a family member may be written, so "Amma" is found in "അമ്മയ്ക്ക് അയച്ചു".
RELATIONS = {
    "mother": _set(
        "amma ammachi ammakku ammaykku ammayku ammaykk ammakk ammachikku mother mom mum mummy maa",
        "mata umma ummakku ummaykku ummachi ammi अम्मा अम्मी मां मम्मी माता",
        "അമ്മ അമ്മയ്ക്ക് അമ്മക്ക് അമ്മച്ചി അമ്മച്ചിക്ക് ഉമ്മ ഉമ്മക്ക് ഉമ്മയ്ക്ക് ഉമ്മച്ചി ഉമ്മച്ചിക്ക് മമ്മി മമ്മിക്ക്",
    ),
    "father": _set(
        "achan achanu acchan achhan achhanu appa appakku appachan father dad daddy papa uppa",
        "uppakku uppaykku vappa vappakku baba abba पापा पिता पिताजी बाबूजी अब्बा अब्बू",
        "അച്ഛൻ അച്ഛന് അച്ചൻ അച്ചന് അപ്പ അപ്പന് അപ്പച്ചൻ അപ്പച്ചന് ഉപ്പ ഉപ്പക്ക് ഉപ്പയ്ക്ക് വാപ്പ വാപ്പക്ക് പപ്പ പപ്പക്ക്",
    ),
    "wife": _set(
        "wife bharya bharyakku bharyaykku biwi biwee patni पत्नी बीवी वाइफ",
        "ഭാര്യ ഭാര്യക്ക് ഭാര്യയ്ക്ക് വൈഫ് വൈഫിന്",
    ),
    "husband": _set("husband hubby bharthavu bharthavinu pati पति ഭർത്താവ് ഭർത്താവിന് ഹസ്ബൻഡ് ഹസ്ബന്റ്"),
    "son": _set("son makan makanu mon monu beta bete बेटा बेटे മകൻ മകന് മോൻ മോന്"),
    "daughter": _set("daughter makal makalkku mol molkku beti बेटी മകൾ മകൾക്ക് മോൾ മോൾക്ക്"),
    "brother": _set(
        "brother bro chettan chettanu aniyan aniyanu ikka ikkakku ikkaka bhai bhaiya भाई भैया",
        "ചേട്ടൻ ചേട്ടന് അനിയൻ അനിയന് ഇക്ക ഇക്കക്ക് ഇക്കാക്ക സഹോദരൻ",
    ),
    "sister": _set(
        "sister sis chechi chechikku aniyathi ithatha ithaathakku didi behan दीदी बहन",
        "ചേച്ചി ചേച്ചിക്ക് അനിയത്തി അനിയത്തിക്ക് ഇത്ത ഇത്താത്ത സഹോദരി",
    ),
}

# --- Money abroad -------------------------------------------------------------------------------

_CODES = {
    "AED": _set("aed dhs dh dirham dirhams dirhm derham दिरहम ദിർഹം ദിർഹംസ് ദിർഹത്തിന് ദർഹം"),
    "SAR": _set("sar"),
    "QAR": _set("qar"),
    "KWD": _set("kwd kd"),
    "BHD": _set("bhd bd"),
    "OMR": _set("omr"),
    "USD": _set("usd $ us$"),
    "GBP": _set("gbp £ pound pounds quid पाउंड പൗണ്ട് പൌണ്ട്"),
    "EUR": _set("eur € euro euros यूरो യൂറോ"),
    "CAD": _set("cad"),
    "AUD": _set("aud"),
    "NZD": _set("nzd"),
    "SGD": _set("sgd"),
    "MYR": _set("myr ringgit ringit rm റിങ്കിറ്റ്"),
}
# Names several countries use: the nationality said beside it, else the number's country, decides.
_SHARED: tuple[tuple[frozenset[str], dict[str, str], str], ...] = (
    (
        _set("riyal riyals rial rials riyaal रियाल റിയാൽ റിയാലിന്"),
        {"966": "SAR", "974": "QAR", "968": "OMR"},
        "SAR",
    ),
    (_set("dinar dinars दीनार ദിനാർ ദിനാറിന്"), {"965": "KWD", "973": "BHD"}, "KWD"),
    (
        _set("dollar dollars डॉलर ഡോളർ ഡോളറിന്"),
        {"61": "AUD", "64": "NZD", "65": "SGD"},
        "USD",
    ),
)
_NATIONS = {
    fold(word): code
    for code, words in {
        "AED": "uae emirati",
        "SAR": "saudi",
        "QAR": "qatari qatar",
        "OMR": "omani oman",
        "KWD": "kuwaiti kuwait",
        "BHD": "bahraini bahrain",
        "USD": "us american",
        "CAD": "canadian canada",
        "AUD": "australian australia aussie",
        "NZD": "kiwi",
        "SGD": "singapore",
    }.items()
    for word in words.split()
}
# Longest first: 971 before 97 or 9.
COUNTRIES = ("971", "966", "974", "965", "968", "973", "44", "91", "61", "64", "65", "60", "1")


def country(number: str | None) -> str | None:
    """The country code a WhatsApp number starts with, when FinBoy knows it."""
    return next((code for code in COUNTRIES if (number or "").startswith(code)), None)


def _currency(word: str, near: list[str], where: str | None) -> str | None:
    code = next((code for code, words in _CODES.items() if word in words), None)
    if code is not None:
        return code
    for words, by_country, usual in _SHARED:
        if word in words:
            said = next((_NATIONS[item] for item in near if item in _NATIONS), None)
            return said or by_country.get(where or "", usual)
    return None


@dataclass(frozen=True)
class Sent:
    """Money sent home, from a message that says nothing else. No amount: the message has none, or
    only what was sent in foreign money, so FinBoy asks how many rupees arrived."""

    amount_minor: int | None
    day: date
    foreign: Foreign | None = None


def _paise(value: Fraction) -> int | None:
    paise = value * 100
    return int(paise) if paise.denominator == 1 and 0 < paise <= MAX_MINOR else None


def _plain(text: str, today: date) -> tuple[str, date]:
    """The message without its date, and the day it means."""
    said = dates.read_date(text, today, "past")
    return durations.strip(dates.strip(text, said.spans)), said.day or today


def family(word: str) -> bool:
    """The home, or someone of the family, in the words of the person who sends the money."""
    word = fold(word)
    return word in HOME or any(word in forms for forms in RELATIONS.values())


def them(text: str, name: str | None, role: Role) -> str | None:
    """The other person, as a message names them: by their name, or by the payer as family."""
    for word in re.split(r"[\s,.:;!?()]+", _whole(text)):
        if name is not None and word and named(word, (name,)):
            return name
        if role == "payer" and family(word):
            return word
    return None


def just_them(text: str, today: date, name: str | None, role: Role) -> bool:
    """Only the other person and one amount, like "Arjun 50000": neither sent nor paid was said.
    "to Arjun" from the home, or "from Amma" from the payer, says that it is something else."""
    if _asks(text) or len(text.split()) > LONGEST:
        return False
    found = _split(words_and_amounts(_plain(_whole(text), today)[0]), None)
    if found is None or found[2] is not None or len(found[1]) != 1:
        return False
    words = found[0]
    folded = {fold(word) for word in words}
    if folded & (TO if role == "home" else SOURCE):
        return False
    if role == "home" and any(_dative(word) for word in words):
        return False
    rest = [word for word in words if fold(word) not in FILLER | MANNER]
    return bool(rest) and all(them(word, name, role) is not None for word in rest)


def _asks(text: str) -> bool:
    return "?" in text or "？" in text


# Sarvam writes an English word's Malayalam ending after a hyphen: "Home Fund-ൽ", "Arjun-ന്".
_TO_THEM = re.compile(r"(?<=[A-Za-z])[-–](?:ി?ന്|ി?നു|യ?്?ക്ക്|യ?്?ക്കു)(?![ഀ-ൿ])")
_ENDING = re.compile(r"(?<=[A-Za-z])[-–][ഀ-ൿऀ-ॿ]{1,8}(?![ഀ-ൿऀ-ॿ])")


def _whole(text: str) -> str:
    """The message without such endings. "To" someone keeps its meaning; the rest changes none."""
    return _ENDING.sub("", _TO_THEM.sub(" to", unicodedata.normalize("NFC", text)))


def _split(
    words: list[str | Fraction], where: str | None
) -> tuple[list[str], list[Fraction], Foreign | None] | None:
    """The words as written, the rupee amounts, and the amount in foreign money, or None when the
    message has two of those."""
    folded = [word if isinstance(word, Fraction) else fold(word) for word in words]
    foreign: Foreign | None = None
    used: set[int] = set()
    for index, word in enumerate(folded):
        if isinstance(word, Fraction):
            continue
        near = [item for item in folded[max(0, index - 2) : index + 3] if isinstance(item, str)]
        code = _currency(word, near, where)
        if code is None:
            continue
        beside = next(
            (
                at
                for at in (index - 1, index + 1, index - 2)
                if 0 <= at < len(folded) and isinstance(folded[at], Fraction) and at not in used
            ),
            None,
        )
        if foreign is not None or beside is None:
            return None
        value = folded[beside]
        assert isinstance(value, Fraction)
        if value * 100 != int(value * 100) or value <= 0 or value >= 10**9:
            return None
        foreign = Foreign(Decimal(int(value * 100)) / 100, code)
        used |= {index, beside}
    rest = [at for at in range(len(folded)) if at not in used]
    said = [
        str(words[at])
        for at in rest
        if isinstance(folded[at], str)
        and folded[at] not in RUPEES
        and not (foreign and folded[at] in _NATIONS)
    ]
    return said, [value for at in rest if isinstance(value := folded[at], Fraction)], foreign


_ZWJ = "\u200d"


def _dative(word: str) -> bool:
    """ "to Arjun" in one Malayalam word: അർജുന്, അമ്മയ്ക്ക്, ammakku. അർജുൻ, with its chillu, is
    Arjun himself."""
    word = word.replace("\u200c", "")
    return not word.endswith(_ZWJ) and word.endswith(
        ("ക്ക്", "ക്കു", "ന്", "നു", "kku", "kk", "inu", "unu", "anu", "ykk")
    )


def named(word: str, names: tuple[str, ...]) -> bool:
    """Whether a word is one of these people: "Arjun", "arjuninu", "അർജുൻ", or "അമ്മയ്ക്ക്" for
    "Amma"."""
    folded = fold(word)
    for name in names:
        for part in (part for part in re.split(r"[\s.]+", name) if len(part) > 1):
            if folded == fold(part) or same(word, part):
                return True
            if any(fold(part) in forms and folded in forms for forms in RELATIONS.values()):
                return True
    return False


def sent(
    text: str,
    today: date,
    *,
    role: Role,
    names: tuple[str, ...] = (),
    number: str | None = None,
    answering: bool = False,
) -> Sent | None:
    """Money sent home, when that is all the message says; `names` are the other person's.
    `answering`: FinBoy just asked how much was sent, so "50000" or "2000 AED, 46000" is enough."""
    if _asks(text) or len(text.split()) > LONGEST:
        return None
    rest, day = _plain(_whole(text), today)
    found = _split(words_and_amounts(rest), country(number))
    if found is None:
        return None
    words, amounts, foreign = found
    if len(amounts) > 1:
        return None
    people = [at for at, word in enumerate(words) if named(word, names)]
    folded = [fold(word) for word in words]
    said = {word for at, word in enumerate(folded) if at not in people}
    if not said <= SENT | PUT | GOT | HOME | HOM | FUND | MONEY | MANNER | TO | SOURCE | FILLER:
        return None
    clear = _to_home if role == "payer" else _from_payer
    if not answering and not clear(words, folded, said, people):
        return None
    if not amounts and answering and foreign is None:
        return None
    if not amounts:
        # "sent money home": worth asking how much, unless it is only the fund's name.
        moved = role == "payer" and said & SENT and (said & (HOME | FUND) or people)
        return Sent(None, day, foreign) if foreign is not None or moved else None
    paise = _paise(amounts[0])
    return None if paise is None else Sent(paise, day, foreign)


def _to_home(words: list[str], folded: list[str], said: set[str], people: list[int]) -> bool:
    """The payer's words for money going home. "sent 50000" alone is enough for someone who has a
    Home Fund; "gave" isn't, and "Amma sent 5000" is money coming the other way."""
    if said & FUND:
        return True
    if said & GOT:
        return False
    if people:
        verbs = SENT | PUT
        return bool(said & verbs) and (
            bool(said & TO)
            or any(_dative(words[at]) for at in people)
            or any(at and folded[at - 1] in verbs for at in people)
        )
    return bool(said & SENT) or "+" in said or bool(said & PUT and said & HOME)


def _from_payer(words: list[str], folded: list[str], said: set[str], people: list[int]) -> bool:
    """The words at home for money that came from the payer. Money may come from anywhere, so
    only the payer's name or the fund itself makes it clear, and "sent Arjun 500" goes to them."""
    if said & FUND:
        return bool(said & (GOT | SENT | PUT))
    if not people or said & TO or any(_dative(words[at]) for at in people):
        return False
    if said & GOT:
        return bool(said & SOURCE)
    verb = next((at for at, word in enumerate(folded) if word in SENT | PUT), None)
    return verb is not None and people[0] < verb


# --- Cash from an ATM ---------------------------------------------------------------------------

ATM = _set("atm എടിഎം എടിഎമ്മിൽ എടിഎമ്മീന്ന് എടിഎമിൽ എടിഎമ്മിന് एटीएम atmil atmilninnu")
WITHDRAWN = _set(
    "withdraw withdrew withdrawn withdrawal withdrawl withdrawed withdrawing",
    "निकाले निकाला निकाली निकाल निकलवाए nikale nikala nikaale nikaala nikal nikalwaye",
    "പിൻവലിച്ചു പിൻവലിച്ചിട്ടുണ്ട് pinvalichu",
)
TAKEN = _set(
    "took taken take got get लिए लिया liye liya",
    "എടുത്തു എടുത്തിട്ടുണ്ട് എടുത്തത് eduthu eduthathu eduthittund",
)
FROM = _set(
    "നിന്ന് നിന്നും നിന്നു ninnu ninnum ninn out ൽ ന്ന് il machine counter नकद कैश nakad ക്യാഷ്",
    "bank account ബാങ്കിൽ बैंक खाते",
)


def cash_out(text: str, today: date) -> bool:
    """Taking cash from an ATM, when that is all the message says: it isn't spending yet."""
    if _asks(text) or len(text.split()) > LONGEST:
        return False
    rest, _day = _plain(_whole(text), today)
    words = words_and_amounts(rest)
    said = {fold(word) for word in words if isinstance(word, str)} - RUPEES
    if sum(isinstance(word, Fraction) for word in words) > 1:
        return False
    known = ATM | WITHDRAWN | TAKEN | FROM | MONEY | FILLER
    return bool(said & (ATM | WITHDRAWN)) and said <= known


# --- "personal" ---------------------------------------------------------------------------------

_LETTERS = r"\wऀ-ॿഀ-ൿ"
_PRIVATE = (
    r"personal|private|niji|swa?kaa?rya(?:m|maayi|mayi)?|निजी|पर्सनल|प्राइवेट"
    r"|സ്വകാര്യ(?:ം|മായി|മാണ്)?|പേഴ്സണൽ|പേഴ്‌സണൽ|പെഴ്സണൽ|പേർസണൽ|പ്രൈവറ്റ്"
)
# "personal loan" and "private bus" name what was paid for.
_NOT_PRIVATE = (
    r"loans?|care|train(?:er|ing)|hygiene|computer|accident|tax|finance|bank(?:er)?|assistant"
    r"|school|bus|hospital|clinic|tui?tion|taxi|cab|limited|ltd|college|coaching|lab|doctor|room"
    r"|company|लोन|ऋण|स्कूल|बस|अस्पताल|हॉस्पिटल|ट्यूशन|ലോൺ|വായ്പ|സ്കൂൾ|ബസ്|ആശുപത്രി|ഹോസ്പിറ്റൽ|ട്യൂഷൻ"
)
PRIVATE = re.compile(
    rf"[(\[]?(?<![{_LETTERS}])(?:{_PRIVATE})(?![{_LETTERS}])(?!\s+(?:{_NOT_PRIVATE})(?![{_LETTERS}]))"
    r"[)\]]?\s*[:\-–,]?",
    re.IGNORECASE,
)
_JUST_PRIVATE = _set(
    "this that it was is please pls keep make it's its for me my mark as entry one last",
    "यह ये था है रखो रखें रखिए कर दो yeh ye tha hai rakho kar do",
    "ഇത് അത് ആണ് ആയിരുന്നു ആക്കൂ ആക്കുക വയ്ക്കൂ ith ithu ath athu aanu aayirunnu aakku",
)


def private(text: str) -> str | None:
    """The message without "personal", or None when it doesn't say so."""
    text = unicodedata.normalize("NFC", text)
    rest, count = PRIVATE.subn(" ", text)
    return " ".join(rest.split()).strip(" ,-–") if count else None


def only_private(text: str) -> bool:
    """ "personal" on its own: about the entry just saved."""
    rest = private(text)
    if rest is None:
        return False
    return {fold(word) for word in re.split(r"[\s.!'’।]+", rest) if word} <= _JUST_PRIVATE


# --- The fund itself ----------------------------------------------------------------------------

NAMED = re.compile(
    r"\bhome\s*-?\s*fund\b|होम\s*-?\s*फ़?(?:ं|ण्)ड|ഹോം\s*-?\s*ഫണ്ട|\bhom\s*fund\b|\bhome\s*fandu\b",
    re.IGNORECASE,
)
_LEAVE = _set(
    "leave exit close end quit stop remove delete cancel off leaving closing",
    "छोड़ छोड़ो छोड़ना छोड़ें बंद हटाओ हटा हटाएं निकलना chhodo chodo chhod chod chhodna band hatao",
    "നിർത്തൂ നിർത്തുക നിർത്തണം നിർത്ത് വിടണം വിടുക ഒഴിവാക്കൂ ഒഴിവാക്കുക ഒഴിവാകണം അടയ്ക്കൂ ക്ലോസ്",
    "nirthu nirthoo nirthuka nirthanam vidanam ozhivakku ozhivakkuka",
)
_SETTINGS = _set("setting settings सेटिंग सेटिंग्स ക്രമീകരണം ക്രമീകരണങ്ങൾ സെറ്റിംഗ് സെറ്റിംഗ്സ്")
_INVITE = _set(
    "invite invitation link join न्योता लिंक nyota nyauta ക്ഷണം ക്ഷണിക്കൂ ലിങ്ക് kshanam",
)
_LIMIT = _set("limit low alert below लिमिट സീമ ലിമിറ്റ് പരിധി")
_ABOUT = _set(
    "what is the a an my our start begin create open show see view new make want need i to about",
    "how does work works do please pls help finboy hi hello status details info and me tell of for",
    "क्या है शुरू करो करें करना चाहिए दिखाओ दिखाएं बनाओ बनाना मेरा हमारा का की में बताओ",
    "kya hai shuru karo karna dikhao banao banana mera hamara ka ki me batao",
    "എന്താണ് എന്ത് തുടങ്ങൂ തുടങ്ങണം തുടങ്ങുക കാണിക്കൂ കാണിക്ക് കാണണം വേണം എന്റെ ഞങ്ങളുടെ ഒരു ഹായ്",
    "enthanu thudangu thudanganam thudangoo kaanikku kanikku venam ente oru",
    # The greeting FinBoy's own pages prefill, and its other spellings.
    "hey namaste namaskar namaskaram नमस्ते नमस्कार हैलो हाय നമസ്കാരം നമസ്തേ ഹലോ ഫിൻബോയ് फिनबॉय",
)
_LEFT = _set(
    "left remaining remains balance बचा बचे बची बाकी बैलेंस bacha bache bachi baki baaki balance",
    "ബാക്കി ബാക്കിയുണ്ട് ബാക്കിയുള്ളത് ബാലൻസ് മിച്ചം baakki bakki baakkiyund bakkiyund baakkiyundu",
)
_HOW_MUCH = _set(
    "how much many what whats is are the now still money cash at in home house for us do we have",
    "tell me show my our please rs rupees fund s there any हमारे पास अब कितना कितने कितनी पैसे पैसा",
    "है हैं घर में बताओ दिखाओ होम फंड रुपये kitna kitne kitni paise paisa hai hain ghar me mein ab",
    "batao dikhao എത്ര ഉണ്ട് ഇനി ഇപ്പോൾ ഇപ്പോ ഇപ്പൊ രൂപ പണം കാശ് പൈസ വീട്ടിൽ ആണ് ഹോം ഫണ്ട് ഫണ്ടിൽ എത്രയാണ്",
    "എത്രയുണ്ട് പറയൂ കാണിക്കൂ ethra ethrayund ethrayanu undu und ini ippo ippol panam kashu veettil parayu",
)

Command = Literal["open", "left", "leave", "settings", "invite", "limit"]


@dataclass(frozen=True)
class Asked:
    what: Command
    amount_minor: int | None = None


def asked(text: str) -> Asked | None:
    """What a message that names the Home Fund wants, or None when it says anything else."""
    text = _whole(text)
    if not NAMED.search(text) or len(text.split()) > LONGEST:
        return None
    words = words_and_amounts(text.replace("?", " ").replace("'", " ").replace("’", " "))
    amounts = [word for word in words if isinstance(word, Fraction)]
    said = {fold(word) for word in words if isinstance(word, str)} - RUPEES - FUND - HOM - {"hom"}
    if len(amounts) == 1 and said & _LIMIT and said <= _LIMIT | _ABOUT | FILLER:
        return Asked("limit", _paise(amounts[0]))
    if amounts:
        return None  # "home fund 500" is money, not a question
    for what, words_for in (("leave", _LEAVE), ("settings", _SETTINGS), ("invite", _INVITE)):
        if said & words_for and said <= words_for | _ABOUT | FILLER:
            return Asked(what)  # type: ignore[arg-type]
    if said & _LEFT and said <= _LEFT | _HOW_MUCH | _ABOUT | FILLER:
        return Asked("left")
    return Asked("open") if said <= _ABOUT | FILLER else None


def asks_left(text: str) -> bool:
    """ "how much is left?" from someone in a fund: the answer is the fund's."""
    if len(text.split()) > LONGEST:
        return False
    words = words_and_amounts(_whole(text).replace("?", " ").replace("'", " ").replace("’", " "))
    said = {fold(word) for word in words if isinstance(word, str)}
    return (
        not any(isinstance(word, Fraction) for word in words)
        and bool(said & _LEFT)
        and said <= _LEFT | _HOW_MUCH
    )
