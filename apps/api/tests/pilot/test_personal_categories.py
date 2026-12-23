"""Personal categories on WhatsApp (docs/personal-categories/contract.md): names a household
types in the category list, the group each counts under, the cap of ten, and the chat replies that
never become names. SQLite unit doubles with the recording decision fake; the real decision, API
and erasure paths run on PostgreSQL in tests/money/test_personal_categories_postgres.py."""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from finboy.core.clock import now_ist
from finboy.core.config import Settings
from finboy.db.models.ledger import Transaction
from finboy.db.models.money import PersonalCategory
from finboy.db.models.whatsapp import WhatsAppPrompt
from finboy.main import create_app
from finboy.services.money import merchants, personal_categories
from finboy.services.whatsapp import categories, hindi, pilot
from finboy.services.whatsapp.statement import Statement
from sqlalchemy import select

from .conftest import Household
from .test_money_manager import captured, listing, said, spent

# A legacy chillu (consonant, virama, zero-width joiner) written with chr() so no invisible
# characters sit in this file: "പാല്‍" and the atomic "പാൽ" are the same word.
LEGACY_PAL = "പാ" + chr(0x0D32) + chr(0x0D4D) + chr(0x200D)
CHAT_REPLIES = [
    "ok",
    "cancel",
    "wrong",
    "sheri",
    "seri",
    "ശരി",
    "accha",
    "अच्छा",
    "haan",
    "हाँ",
    "hmm",
    "theek",
    "theek hai",
    "ठीक",
    "nahi",
    "नहीं",
    "venda",
    "വേണ്ട",
    "pinne",
    "പിന്നെ",
    "ruko",
    "रुको",
    "baad mein",
    "बाद में",
    "👍",
    "🙏",
    "👌",
    "❌",
]


def enabled(household: Household) -> Household:
    household.settings = household.settings.model_copy(update={"personal_categories_enabled": True})
    return household


def opened(household: Household, monkeypatch) -> Transaction:
    """A saved ₹500 groceries entry with its category list open; later messages read as chat."""
    said(monkeypatch, spent(50000, "दूधवाला", "groceries"))
    (record,) = captured(household.started(), monkeypatch, [50000])
    household.say("दूधवाले को 500 दिए")
    household.tap("category")
    monkeypatch.setattr(pilot.statement, "read_statements", lambda *_args: [Statement("unclear")])
    return household.session.get(Transaction, record)


def names(household: Household) -> list[PersonalCategory]:
    return list(
        household.session.scalars(
            select(PersonalCategory).where(PersonalCategory.user_id == household.user_id)
        )
    )


def make(household: Household, *labels: str, category: str = "other") -> list[PersonalCategory]:
    """Names in order of use: each later one was used more recently."""
    made = []
    for index, label in enumerate(labels):
        item = personal_categories.create(household.session, household.user_id, label, category)
        item.last_used_at = now_ist() - timedelta(minutes=len(labels) - index)
        made.append(item)
    household.session.commit()
    return made


def row_key(household: Household, choice: str) -> str:
    return next(key for key, _ in listing(household) if key.endswith(":" + choice))


def test_a_typed_name_is_saved_at_once_and_asks_its_group(household, monkeypatch) -> None:
    record = opened(enabled(household), monkeypatch)
    assert household.say("kuri") is None
    (kuri,) = names(household)
    assert (kuri.name, kuri.category) == ("kuri", "groceries")
    assert household.decided[-1].correction.personal_category_id == kuri.id
    assert household.session.get(Transaction, record.id).personal_category_id == kuri.id
    text = household.texts()[-1]
    assert text.startswith(hindi.personal_saved("kuri", hindi.CATEGORY["groceries"]))
    assert hindi.PERSONAL_TIP in text and text.endswith(hindi.group_ask("kuri"))
    rows = listing(household)
    choices = [key.rsplit(":", 1)[1] for key, _ in rows]
    assert len(rows) <= 10 and choices[-1] == "not_category"
    assert rows[-1][1] == hindi.NOT_A_CATEGORY
    assert {"investments", "loan_emi", "transfer", "remittance"} <= set(choices[:-1])
    assert len(set(choices)) == len(choices) and all(len(title) <= 24 for _, title in rows)


def test_choosing_a_group_moves_the_name_and_its_record(household, monkeypatch) -> None:
    record = opened(enabled(household), monkeypatch)
    household.say("kuri")
    assert household.tap("investments", button=row_key(household, "investments")) is None
    (kuri,) = names(household)
    assert kuri.category == "investments"
    assert household.session.get(Transaction, record.id).category == "investments"
    assert household.texts()[-1].startswith(hindi.group_set("kuri", hindi.CATEGORY["investments"]))
    assert "🏷️ kuri" in household.texts()[-1]


def test_not_a_category_removes_the_name_and_keeps_the_record(household, monkeypatch) -> None:
    record = opened(enabled(household), monkeypatch)
    household.say("kuri")
    assert household.tap("not_category", button=row_key(household, "not_category")) is None
    assert names(household) == []
    row = household.session.get(Transaction, record.id)
    assert row.personal_category_id is None and row.category == "groceries"
    expected = hindi.not_a_category("kuri", hindi.CATEGORY["groceries"])
    assert household.texts()[-1].startswith(expected)


def test_a_group_tap_after_a_day_changes_nothing(household, monkeypatch) -> None:
    record = opened(enabled(household), monkeypatch)
    household.say("kuri")
    savings = row_key(household, "investments")
    group = household.session.scalars(
        select(WhatsAppPrompt).where(WhatsAppPrompt.purpose == "pick_group")
    ).one()
    assert group.expires_at - group.created_at == timedelta(hours=24)
    group.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    household.session.commit()
    assert household.tap("investments", button=savings) == "prompt_expired"
    assert household.texts()[-1] == hindi.group_expired("kuri", hindi.CATEGORY["groceries"])
    assert household.session.get(Transaction, record.id).category == "groceries"
    assert [item.category for item in names(household)] == ["groceries"]


def test_the_list_shows_four_own_names_and_keeps_main_categories(household, monkeypatch) -> None:
    made = make(
        enabled(household), "kuri", "maid", "temple", "school van", "chitty", "tuition", "gas"
    )
    opened(household, monkeypatch)
    rows = listing(household)
    titles = [title for _, title in rows]
    assert titles[:4] == ["gas", "tuition", "chitty", "school van"]  # most recently used first
    assert len(rows) <= 10 and len(rows) - 4 >= 5 and titles[-1] == hindi.CATEGORY["other"]
    assert household.texts()[-1] == hindi.CATEGORY_ASK + "\n" + hindi.CATEGORY_OWN_HINT
    # An older name is not in the list, but typing it still works, in any case.
    assert household.say("Temple") is None
    temple = next(item for item in made if item.name == "temple")
    assert household.decided[-1].correction.personal_category_id == temple.id
    assert household.texts()[-1].startswith(hindi.personal_changed("temple", "दूधवाला"))


def test_tapping_an_own_name_applies_it(household, monkeypatch) -> None:
    (kuri,) = make(enabled(household), "kuri", category="investments")
    opened(household, monkeypatch)
    own = f"own_{kuri.number}"
    assert household.tap(own, button=row_key(household, own)) is None
    assert household.decided[-1].correction.personal_category_id == kuri.id
    assert household.texts()[-1].startswith(hindi.personal_changed("kuri", "दूधवाला"))


@pytest.mark.parametrize("reply", ["ok", "sheri", "हाँ", "baad mein", "👍", "❌"])
def test_chat_replies_in_the_open_list_never_become_names(household, monkeypatch, reply) -> None:
    opened(enabled(household), monkeypatch)
    household.say(reply)
    assert names(household) == []


@pytest.mark.parametrize("reply", CHAT_REPLIES)
def test_the_stoplist_and_emoji_are_not_names(reply: str) -> None:
    assert personal_categories.as_name(reply) is None


@pytest.mark.parametrize(
    "text", ["kuri 500", "a much longer name of four", "x" * 25, "http://pay.example", "", "  "]
)
def test_digits_long_text_and_links_are_not_names(text: str) -> None:
    assert personal_categories.as_name(text) is None


def test_names_ignore_case_and_chillu_forms(household) -> None:
    (milk,) = make(household, "പാൽ", category="groceries")
    found = personal_categories.find(household.session, household.user_id, LEGACY_PAL)
    assert found is not None and found.id == milk.id
    assert personal_categories.key("KURI") == personal_categories.key("kuri")
    assert personal_categories.key("ku" + chr(0x200D) + "ri") == "kuri"
    with pytest.raises(ValueError, match="name_taken"):
        personal_categories.create(household.session, household.user_id, LEGACY_PAL, "groceries")


def test_the_cap_offers_a_name_to_remove_and_adds_the_new_one(household, monkeypatch) -> None:
    made = make(enabled(household), *[f"name {letter}" for letter in "abcdefghij"])
    opened(household, monkeypatch)
    earlier = household.session.get(Transaction, household.record())
    earlier.personal_category_id = made[0].id
    household.session.commit()
    assert household.say("maid") is None
    assert household.texts()[-1] == hindi.cap_reached("maid")
    rows = listing(household)
    assert [title for _, title in rows] == [item.name for item in made]  # least recent first
    assert len(names(household)) == 10  # nothing changes until a tap
    first = f"own_{made[0].number}"
    assert household.tap(first, button=row_key(household, first)) is None
    left = {item.name for item in names(household)}
    assert "name a" not in left and "maid" in left and len(left) == 10
    earlier = household.session.get(Transaction, earlier.id)
    assert earlier.personal_category_id is None and earlier.category == "groceries"
    text = household.texts()[-1]
    assert text.startswith(hindi.dropped("name a"))
    assert hindi.personal_saved("maid", hindi.CATEGORY["groceries"]) in text
    assert hindi.PERSONAL_TIP not in text  # only with a household's first name


def test_a_name_forgotten_at_the_cap_is_asked_for_again(household, monkeypatch) -> None:
    made = make(enabled(household), *[f"name {letter}" for letter in "abcdefghij"])
    opened(household, monkeypatch)
    household.say("maid")
    monkeypatch.setattr(pilot.held_names, "take", lambda _prompt_id: None)  # a restart
    first = f"own_{made[0].number}"
    assert household.tap(first, button=row_key(household, first)) is None
    assert household.texts()[-1] == hindi.dropped_retype("name a")
    assert "maid" not in {item.name for item in names(household)}


def test_the_tip_comes_only_with_a_households_first_name(household, monkeypatch) -> None:
    make(enabled(household), "kuri")
    opened(household, monkeypatch)
    household.say("maid")
    assert hindi.PERSONAL_TIP not in household.texts()[-1]


def test_the_next_entry_from_the_payee_gets_the_name(household, monkeypatch) -> None:
    (kuri,) = make(enabled(household), "kuri", category="investments")
    merchants.learn(
        household.session,
        household.user_id,
        "दूधवाला",
        "investments",
        personal_category_id=kuri.id,
    )
    household.session.commit()
    said(monkeypatch, spent(50000, "दूधवाला"))
    captured(household, monkeypatch, [50000])
    household.say("दूधवाले को 500 दिए")
    (confirm,) = household.decided
    assert confirm.action == "confirm" and confirm.correction.personal_category_id == kuri.id
    assert "🏷️ kuri" in household.texts()[-1]


def test_memory_takes_the_name_from_the_payee_whose_category_applies() -> None:
    renamed, own = uuid4(), uuid4()
    memory = merchants.Memory(
        categories={"dudh": "groceries", "milkman": "investments"},
        names={"dudh": "Milkman"},
        personal={"milkman": renamed, "dudh": own},
    )
    assert memory.category("Dudh") == "investments"
    assert memory.personal_category("Dudh") == renamed
    assert merchants.Memory({"dudh": "groceries"}, {}).personal_category("dudh") is None


def test_a_typed_main_category_still_picks_it(household, monkeypatch) -> None:
    record = opened(enabled(household), monkeypatch)
    assert household.say("राशन") is None
    assert household.session.get(Transaction, record.id).category == "groceries"
    assert names(household) == []


def test_a_typed_entry_with_an_amount_is_still_a_new_entry(household, monkeypatch) -> None:
    opened(enabled(household), monkeypatch)
    read: list[str] = []
    monkeypatch.setattr(
        pilot.statement,
        "read_statements",
        lambda text, *_args: read.append(text) or [Statement("unclear")],
    )
    (entry,) = captured(household, monkeypatch, [50000])
    household.say("kuri 500")
    # The reader is asked, and the short money message is saved as an entry, not a name.
    assert read == ["kuri 500"] and names(household) == []
    assert household.session.get(Transaction, entry).status == "confirmed"


def test_with_the_flag_off_nothing_changes(household, monkeypatch) -> None:
    make(household, "kuri")
    opened(household, monkeypatch)
    assert household.texts()[-1] == hindi.CATEGORY_ASK
    assert all(not key.rsplit(":", 1)[1].startswith("own_") for key, _ in listing(household))
    household.say("maid")
    assert {item.name for item in names(household)} == {"kuri"}


def test_logs_carry_no_names(household, monkeypatch, caplog) -> None:
    opened(enabled(household), monkeypatch)
    with caplog.at_level(logging.INFO, logger="finboy.services.whatsapp.pilot"):
        household.say("kuri")
        household.tap("investments", button=row_key(household, "investments"))
    events = [record.msg for record in caplog.records]
    assert "category.personal_created" in events and "category.group_set" in events
    logged = " ".join(str(record.__dict__) for record in caplog.records)
    assert "kuri" not in logged


@pytest.mark.parametrize(
    ("word", "category"),
    [
        ("chaya", "food_dining"),
        ("chaaya", "food_dining"),
        ("chai", "food_dining"),
        ("meen", "groceries"),
        ("മീൻ", "groceries"),
        ("pachakkari", "groceries"),
        ("pachakari", "groceries"),
        ("sabzi", "groceries"),
        ("doodh", "groceries"),
        ("kirana", "groceries"),
    ],
)
def test_local_item_words_name_their_category(word: str, category: str) -> None:
    assert categories.named(f"{word} 20") == category


def test_a_legacy_chillu_item_word_still_names_its_category() -> None:
    legacy_fish = "മീ" + chr(0x0D28) + chr(0x0D4D) + chr(0x200D)
    assert categories.named(f"{legacy_fish} 300") == "groceries"


def test_personal_ids_never_collide_across_households(household) -> None:
    (mine,) = make(household, "kuri")
    other = UUID(int=mine.id.int ^ 1)
    assert personal_categories.get(household.session, household.user_id, other) is None


@pytest.mark.anyio
@pytest.mark.parametrize("enabled", [False, True])
async def test_the_session_says_whether_own_categories_are_on(enabled: bool) -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://test:test@127.0.0.1:1/finboy_test",
        personal_categories_enabled=enabled,
    )
    app = create_app(settings)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://test"
        ) as client:
            view = (await client.get("/api/v1/auth/session")).json()
    finally:
        app.state.engine.dispose()
    assert view["personal_categories"] is enabled
