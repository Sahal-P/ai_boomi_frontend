"""Reading "sent 50000 home", ATM cash, "personal" and "home fund" by rules, in English, Hindi
and Malayalam and in English letters. Synthetic names and amounts."""

from datetime import date

import pytest
from finboy.services.funds import said
from finboy.services.whatsapp import fund_english, fund_hindi, fund_malayalam

TODAY = date(2026, 12, 25)
UAE, INDIA = "971500000001", "919000000001"


def payer(text, names=("Amma",), number=UAE):
    return said.sent(text, TODAY, role="payer", names=names, number=number)


def home(text, names=("Arjun", "അർജുൻ", "अर्जुन")):
    return said.sent(text, TODAY, role="home", names=names, number=INDIA)


@pytest.mark.parametrize(
    "text",
    [
        "sent 50000 home",
        "Sent 50,000 home.",
        "sent home 50000",
        "sent 50000",
        "50k transferred home",
        "i have sent 50000 home today via gpay",
        "sent 50,000 home for monthly expenses",
        "sent 50000 to amma",
        "sent amma 50000",
        "sent 50000 to home fund",
        "added 50000 to home fund",
        "home fund 50000",
        "+50000",
        "घर 50000 भेजे",
        "घर पर पचास हज़ार भेज दिए",
        "माँ को 50000 भेजे",
        "ghar 50000 bheje",
        "maine ghar 50000 bhej diye",
        "വീട്ടിലേക്ക് 50000 അയച്ചു",
        "നാട്ടിലേക്ക് അമ്പതിനായിരം അയച്ചു",
        "അമ്മയ്ക്ക് 50000 അയച്ചു",
        "ഹോം ഫണ്ടിൽ 50000 ചേർത്തു",
        "veettilekku 50000 ayachu",
        "ammakku 50000 ayachu",
    ],
)
def test_money_the_payer_sent_home(text):
    found = payer(text)
    assert found is not None and found.amount_minor == 5_000_000 and found.day == TODAY
    assert found.foreign is None


@pytest.mark.parametrize(
    ("text", "rupees", "amount", "currency"),
    [
        ("sent 2000 AED (₹46,000)", 46_000, "2000", "AED"),
        ("₹46,000 (2000 AED) sent", 46_000, "2000", "AED"),
        ("sent AED 2000 = 46000 home", 46_000, "2000", "AED"),
        ("sent 2000 dirhams", None, "2000", "AED"),
        ("sent 2.5k usd home", None, "2500", "USD"),
        ("sent 199.50 pounds home, 21000 rupees", 21_000, "199.5", "GBP"),
        ("രണ്ടായിരം ദിർഹം അയച്ചു", None, "2000", "AED"),
        ("2000 ദിർഹം നാട്ടിലേക്ക് അയച്ചു 46000 രൂപ", 46_000, "2000", "AED"),
        ("घर 2000 दिरहम भेजे", None, "2000", "AED"),
        ("sent 1500 saudi riyal home", None, "1500", "SAR"),
    ],
)
def test_foreign_money_is_a_note_and_never_turned_into_rupees(text, rupees, amount, currency):
    found = payer(text)
    assert found.amount_minor == (rupees * 100 if rupees else None)
    assert (str(found.foreign.amount), found.foreign.currency) == (amount, currency)


@pytest.mark.parametrize(
    ("number", "currency"),
    [("974550000001", "QAR"), ("968900000001", "OMR"), ("966500000001", "SAR"), (INDIA, "SAR")],
)
def test_a_riyal_is_the_one_of_the_senders_country(number, currency):
    assert payer("sent 1500 riyal", number=number).foreign.currency == currency


@pytest.mark.parametrize(
    "text",
    [
        "sent 500 to the home tutor",
        "sent 2000 for home loan",
        "sent 500 to rahul",
        "sent 5000 to amma and 200 to rahul",
        "sent 50000 home, tea 20",
        "Amma sent 5000",
        "അമ്മ 5000 അയച്ചു",
        "अम्मा ने 5000 भेजे",
        "got 5000",
        "gave 500",
        "paid 5000 rent",
        "home delivery 300",
        "home 500",
        "mutual fund sip",
        "salary 50000",
        "tea 20",
        "how much did i send home?",
        "അച്ഛന് 5000 അയച്ചു",  # another relative than the one at home: FinBoy asks
        "sent flowers home 500",
    ],
)
def test_other_payments_are_left_to_the_diary(text):
    assert payer(text) is None


def test_a_date_and_a_missing_amount():
    assert payer("sent 50000 home yesterday").day == date(2026, 12, 24)
    assert payer("sent 50000 home on 3 january").day == date(2026, 1, 3)
    assert payer("sent money home").amount_minor is None
    assert payer("വീട്ടിലേക്ക് പണം അയച്ചു").amount_minor is None
    assert payer("home fund") is None and payer("sent") is None


@pytest.mark.parametrize(
    "text",
    [
        "Arjun sent 46000",
        "got 46000 from Arjun",
        "received 46000 from arjun",
        "Arjun transferred 46000 to home fund",
        "46000 added to home fund",
        "അർജുൻ 46000 അയച്ചു",
        "അർജുൻ 46000 തന്നു",
        "arjun 46000 ayachu",
        "अर्जुन ने 46000 भेजे",
        "अर्जुन से 46000 मिले",
        "അർജുനിൽ നിന്ന് 46000 കിട്ടി",
    ],
)
def test_money_the_home_got_from_the_payer(text):
    assert home(text).amount_minor == 4_600_000


@pytest.mark.parametrize(
    "text",
    [
        "അർജുൻ 46000 അയച്ചു",
        "അർജുൻ 46000 അയച്ചു തന്നു",
        "അർജുനിൽ നിന്ന് 46000 കിട്ടി",
        "അർജുന്റെ കയ്യിൽ നിന്ന് 46000 കിട്ടി",
        "അർജുൻ ഇന്ന് 46000 ഇട്ടു",
        "अर्जुन से 46000 मिले",
        "अर्जुन ने आज 46000 भेजे हैं",
        "arjun ayachu 46000",
    ],
)
def test_a_name_typed_in_english_is_heard_in_any_script(text):
    """The person abroad typed "Arjun"; a Malayalam voice note never has English letters."""
    assert home(text, names=("Arjun",)).amount_minor == 4_600_000
    for someone_else in ("Suresh", "Rajan", "Arun"):
        assert home(text, names=(someone_else,)) is None


@pytest.mark.parametrize(
    "text",
    [
        "got 46000",  # from anyone: FinBoy asks
        "46000 കിട്ടി",
        "sent arjun 500",
        "sent 500 to arjun",
        "gave arjun 500",
        "Arjun got 500",
        "അർജുന് 500 അയച്ചു",
        "अर्जुन को 500 भेजे",
        "sent 5000 home",
    ],
)
def test_money_going_the_other_way_or_from_anyone_is_not_the_payers(text):
    assert home(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "atm withdrawal 10000",
        "withdrew 10000 from atm",
        "ATM 10000",
        "took 10000 from the ATM yesterday",
        "10000 cash withdrawal",
        "ATM-ൽ നിന്ന് 10000 എടുത്തു",
        "എടിഎമ്മിൽ നിന്ന് പതിനായിരം എടുത്തു",
        "atm il ninnu 5000 eduthu",
        "ATM se 10000 nikale",
        "एटीएम से 10000 निकाले",
    ],
)
def test_cash_from_an_atm(text):
    assert said.cash_out(text, TODAY)


@pytest.mark.parametrize(
    "text",
    ["atm charge 25", "took auto 50", "atm 10000, fish 500", "cash 500", "got 500", "tea 20"],
)
def test_spending_near_an_atm_is_still_spending(text):
    assert not said.cash_out(text, TODAY)


@pytest.mark.parametrize(
    ("text", "rest"),
    [
        ("sneakers 4500 personal", "sneakers 4500"),
        ("personal sneakers 4500", "sneakers 4500"),
        ("shoes 2000 (private)", "shoes 2000"),
        ("personal: shoes 2000", "shoes 2000"),
        ("जूते 500 निजी", "जूते 500"),
        ("ചെരുപ്പ് 500 സ്വകാര്യം", "ചെരുപ്പ് 500"),
        ("ചെരുപ്പ് 500 പേഴ്സണൽ", "ചെരുപ്പ് 500"),
    ],
)
def test_personal_is_taken_out_before_the_reader_sees_it(text, rest):
    assert said.private(text) == rest and not said.only_private(text)


@pytest.mark.parametrize(
    "text",
    [
        "personal loan 5000",
        "private bus 20",
        "private school fees 3000",
        "tea 20",
        "പേഴ്സണൽ ലോൺ 5000",
    ],
)
def test_a_personal_loan_is_not_private(text):
    assert said.private(text) is None


@pytest.mark.parametrize("text", ["personal", "Private.", "that was personal", "यह निजी है"])
def test_personal_on_its_own_is_about_the_last_entry(text):
    assert said.only_private(text)
    assert not said.only_private("shoes " + text)


@pytest.mark.parametrize(
    ("text", "what"),
    [
        ("home fund", "open"),
        ("What is home fund?", "open"),
        ("start home fund", "open"),
        ("Hi FinBoy, Home Fund", "open"),
        ("ഹോം ഫണ്ട് തുടങ്ങണം", "open"),
        ("होम फ़ंड शुरू करो", "open"),
        ("home fund balance", "left"),
        ("how much is left in the home fund?", "left"),
        ("ഹോം ഫണ്ടിൽ എത്ര ബാക്കിയുണ്ട്", "left"),
        ("होम फंड में कितना बचा है", "left"),
        ("leave home fund", "leave"),
        ("ഹോം ഫണ്ട് നിർത്തണം", "leave"),
        ("होम फंड बंद करो", "leave"),
        ("home fund settings", "settings"),
        ("home fund invite link", "invite"),
        ("home fund limit 5000", "limit"),
    ],
)
def test_what_a_message_about_the_home_fund_wants(text, what):
    assert said.asked(text).what == what


@pytest.mark.parametrize(
    "text", ["home fund 500", "can i use my home fund for a car", "fund", "home loan", "tea 20"]
)
def test_other_messages_are_not_about_the_home_fund(text):
    assert said.asked(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "how much is left?",
        "what's left",
        "balance",
        "എത്ര ബാക്കിയുണ്ട്?",
        "कितना बचा है",
        "kitna paisa bacha hai",
    ],
)
def test_asking_what_is_left(text):
    assert said.asks_left(text)


@pytest.mark.parametrize("text", ["how much did i spend", "is there any milk left", "500 left"])
def test_other_questions_are_not(text):
    assert not said.asks_left(text)


def test_the_country_of_a_number():
    assert [
        said.country(n) for n in (UAE, INDIA, "447700900001", "15550000001", "33100000000")
    ] == [
        "971",
        "91",
        "44",
        "1",
        None,
    ]


def test_every_button_the_fund_sends_has_an_answer():
    """Each choice this module opens a card with is known to the prompts and handled by the chat."""
    import re
    from pathlib import Path

    from finboy.services.whatsapp import fund, fund_notices, pilot, prompts

    sent = set()
    for module in (fund, fund_notices):
        source = Path(module.__file__).read_text()
        sent |= set(re.findall(r'"(fund[a-z]+|private|usefund)"', source))
    choices = {choice for _, choice in pilot.HANDLERS}
    known = {item for item in sent if item in prompts.CHOICES}
    assert known == {
        item
        for item in prompts.CHOICES
        if item.startswith("fund") or item in {"private", "usefund"}
    }
    assert known <= choices, known - choices


@pytest.mark.parametrize(
    "text,role",
    [
        ("Arjun 50000", "home"),
        ("arjun 50,000 today", "home"),
        ("അർജുൻ 50000", "home"),
        ("from Arjun 50000", "home"),
        ("Amma 50000", "payer"),
        ("അമ്മയ്ക്ക് 50000 രൂപ", "payer"),
        ("home 50000", "payer"),
        ("to wife 50000", "payer"),
    ],
)
def test_only_the_other_person_and_an_amount(text, role):
    assert said.just_them(text, TODAY, "Arjun" if role == "home" else None, role)


@pytest.mark.parametrize(
    "text,role",
    [
        ("to Arjun 50000", "home"),
        ("അർജുന് 50000", "home"),
        ("अर्जुन को 50000", "home"),
        ("from Amma 50000", "payer"),
        ("അമ്മയിൽ നിന്ന് 50000", "payer"),
        ("Arjun shoes 50000", "home"),
        ("Arjun stores 50000", "home"),
        ("Arjun 50000?", "home"),
        ("Arjun 50000 20000", "home"),
        ("Amma medicine 50000", "payer"),
        ("50000", "home"),
        ("Rajan 50000", "home"),
    ],
)
def test_anything_more_or_the_other_way_round_is_left_to_the_reader(text, role):
    assert not said.just_them(text, TODAY, "Arjun" if role == "home" else None, role)


def test_an_ending_after_a_hyphen_as_a_voice_service_writes_it():
    assert said.asks_left("Home Fund-ൽ എത്ര ബാക്കിയുണ്ട്?")
    assert payer("Home Fund-ലേക്ക് 46000 അയച്ചു").amount_minor == 4_600_000
    assert payer("Amma-ക്ക് 46000 അയച്ചു").amount_minor == 4_600_000
    assert home("Arjun-ന്റെ കയ്യിൽ നിന്ന് 46000 കിട്ടി").amount_minor == 4_600_000
    assert home("Arjun-ന് 500 അയച്ചു") is None, "that went to Arjun"
    assert said.cash_out("ATM-ൽ നിന്ന് 10000 എടുത്തു", TODAY)


@pytest.mark.parametrize(
    "words,nothing,one",
    [
        (fund_english, "less than a day", "about 1 day"),
        (fund_hindi, "एक दिन से भी कम", "करीब 1 दिन"),
        (fund_malayalam, "ഒരു ദിവസത്തിൽ താഴെ", "ഏകദേശം 1 ദിവസം"),
    ],
)
def test_a_fund_that_is_nearly_empty_never_lasts_0_days(words, nothing, one):
    assert words.low_message(4_690_00, 0).endswith(nothing)
    assert words.low_message(4_690_00, 1).endswith(one)
    status, _ = words.status(
        added=1, spent=1, left=4_690_00, known=True, days=0, low=True, top=None
    )
    assert status.endswith(nothing) and " 0 " not in status
