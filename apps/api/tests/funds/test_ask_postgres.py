"""Ask, for the two people in a Home Fund: what the model is given, and "how much is left?" with
no model at all. Nothing private can reach the payer's side (docs/home-fund-round/contract.md)."""

import json

import pytest
from finboy.core.clock import today_ist
from finboy.core.config import Settings
from finboy.services.advisor import service, snapshot, tools
from finboy.services.funds import members

from .test_fund_postgres import add

pytestmark = pytest.mark.integration


def advising(world) -> Settings:
    return world.settings.model_copy(
        update={
            "advisor_enabled": True,
            "openai_api_key": None,
            "openai_assistant_model": "synthetic-model",
        }
    )


def ask(world, user, text, style="en"):
    with world.pg() as session:
        return service.advise(
            session,
            user_id=user,
            text=text,
            display_style=style,
            channel="web",
            settings=advising(world),
        )


def told(world, user) -> str:
    """Everything the model starts with and can fetch about this person's money."""
    with world.pg() as session:
        box = tools.EngineToolbox(session, user, settings=advising(world))
        snap, _version, _waiting = snapshot.build(box, today_ist())
        ctx = tools.Context(today=today_ist(), fund="home_fund" in snap)
        whole = {"year": None, "month": None, "start_date": None, "end_date": None, "days": None}
        period = whole | {"kind": "last_n_months", "months": 6}
        found = [json.dumps(snap, ensure_ascii=False)]
        for name, extra in (
            ("home_fund", {}),
            (
                "find_payments",
                {"category": None, "payee": None, "direction": None, "limit": 20, "offset": 0},
            ),
            ("category_spending", {"category": None}),
        ):
            arguments = json.dumps({"period": period} | extra)
            found.append(tools.run(box, name, arguments, ctx, advising(world)).output)
        return "\n".join(found)


def test_the_payer_never_learns_a_private_entry_from_ask(world):
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 10_000)
    world.spend(home, 400, fund=fund, merchant="Corner shop")
    world.spend(home, 777, fund=None, merchant="Secret Clinic", category="health")
    with world.pg() as session:
        members.seat(session, home).me.shares_entries = True
        session.commit()
    seen = told(world, payer)
    assert "₹9,600" in seen and "Corner shop" in seen
    for hidden in ("Secret", "777", "health"):
        assert hidden not in seen
    ours = told(world, home)
    assert "₹9,600" in ours and "Secret Clinic" in ours, "it is their own record"


def test_the_payer_cannot_ask_for_a_single_day(world):
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 10_000)
    today = today_ist()
    world.spend(home, 850, fund=fund)
    world.spend(home, 400, fund=fund, day=today.replace(day=1 if today.day > 1 else 2))
    one = {"kind": "range", "year": None, "month": None, "months": None, "days": None}
    one |= {"start_date": today.isoformat(), "end_date": today.isoformat()}
    with world.pg() as session:
        box = tools.EngineToolbox(session, payer, settings=advising(world))
        ctx = tools.Context(today=today, fund=True)
        found = tools.run(box, "home_fund", json.dumps({"period": one}), ctx, advising(world))
    answer = json.loads(found.output)
    assert answer["spent"] == "₹1,250" and answer["period"].startswith(f"{today:%Y-%m}-01")
    assert answer["totals_cover"].startswith("whole months only")


@pytest.mark.parametrize(
    "style,question,expected",
    [
        ("en", "how much is left?", "🏠 Home Fund: ₹9,600 left"),
        ("hi", "कितना बचा है?", "🏠 होम फंड: ₹9,600 बचे हैं"),
        ("ml", "എത്ര ബാക്കിയുണ്ട്?", "🏠 ഹോം ഫണ്ട്: ₹9,600 ബാക്കി"),
    ],
)
def test_how_much_is_left_needs_no_model(world, style, question, expected):
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 10_000)
    world.spend(home, 400, fund=fund)
    for person in (payer, home):
        answer = ask(world, person, question, style)
        assert answer.display_text == expected
        assert answer.intent == "balance_query" and answer.speech_text


def test_a_total_from_their_own_records_ends_with_what_is_left(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    add(world, payer, 10_000)
    world.spend(home, 400, fund=fund)
    answer = ask(world, home, "total spending this month")
    assert "₹400" in answer.display_text
    assert answer.display_text.endswith("🏠 Home Fund: ₹9,600 left")


def test_someone_without_a_fund_sees_no_difference(world):
    person = world.person()
    world.spend(person, 400, fund=None)
    answer = ask(world, person, "how much is left?")
    assert "Home Fund" not in answer.display_text
    with world.pg() as session:
        box = tools.EngineToolbox(session, person, settings=advising(world))
        snap, _version, _waiting = snapshot.build(box, today_ist())
        assert "home_fund" not in snap
