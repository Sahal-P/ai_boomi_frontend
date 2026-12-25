"""What Ask knows about a Home Fund (docs/home-fund-round/contract.md).

It reads the same view as the chat and the website (services/funds/views.py), so the payer can't
learn from Ask what they can't see elsewhere: no private entry, and single entries or category
totals only when the family shares them. Everyone without a fund gets neither the tool nor a word
about it.
"""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from finboy.core.config import Settings
from finboy.core.languages import Language
from finboy.services.assistant.language import display_language, display_script, money
from finboy.services.assistant.models import AssistantAnswer
from finboy.services.funds import access, members, said, totals
from finboy.services.funds.views import FundView
from finboy.services.ux.state import data_version

SHOWN = 20

GUIDE = """HOME FUND
- They share a Home Fund with their family: one person sends money home, the other spends it and
  logs it. home_fund in the snapshot has what was added, spent and left; call the home_fund tool
  for another month. "How much is left", "is it enough" and "when should more be sent" are about it.
- Money sent home is not their spending, and money that came for the fund is not their income:
  never add it to either.
- Say only what home_fund shows. The family decides what to share: when something isn't there, say
  that they choose what is shown. Never guess what a payment was, single out an amount, hint that
  something is hidden or private, or suggest checking up on anyone. Warm words: "left at home",
  never "audit"."""
FOR_PAYER = """
- This person sends the money. Unless the family shares its entries, the totals cover whole months:
  asked about a day, a week or one purchase, give that month's total and say the family shares
  totals by month. Never name a day or say "yesterday" with an amount.
- A category that isn't listed had nothing from the Home Fund that month: say just that, without
  "I can't tell" or "they may have".
- If they ask what is hidden, private or suspicious, or what someone is really doing, answer in one
  warm sentence with no figures, like "I show what your family shares: what's added, spent and left.
  For anything else, they're the best people to ask." Never say you can't tell or don't know."""
FOR_HOME = """
- This person is at home and spends the fund. Their money_in is often zero, so go by what's left in
  the fund rather than estimated_left_over. Never mention paying for FinBoy, a plan or a price."""


def facts(view: FundView) -> dict[str, Any]:
    payer = view.role == "payer"
    out: dict[str, Any] = {
        "they_are": "the one who sends money home" if payer else "at home, spending the fund",
        "other_person": view.other_name
        or ("their family" if payer else "the person who sends the money"),
        "other_person_joined": view.joined,
    }
    if view.paused:
        return out | {
            "paused": True,
            "how_to_continue": "Open Home Fund on finboy.io or send *home fund* on WhatsApp",
        }
    assert view.balance is not None and view.period is not None
    left = view.balance.left_minor
    if not view.balance.known:
        out["left_now"] = "no money has been added yet"
    elif left < 0:
        out["more_spent_than_was_sent"] = money(-left)
    else:
        out["left_now"] = money(left)
        out["running_low"] = bool(view.low and view.low.low)
        if view.days_left is not None:
            out["may_last_about_days"] = view.days_left
    out["period"] = f"{view.period.start.isoformat()} to {view.period.end.isoformat()}"
    if payer and view.entries is None:
        out["totals_cover"] = "whole months only: the family shares totals, not days or purchases"
    out["added"] = money(view.period.added_minor)
    out["spent"] = money(view.period.spent_minor)
    out["spent_by_category"] = (
        "the family doesn't share this"
        if view.period.categories is None
        else [
            {"category": item.category, "amount": money(item.amount_minor)}
            for item in view.period.categories
            if item.amount_minor
        ]
    )
    out["months"] = [
        {
            "month": month.start.strftime("%Y-%m"),
            "added": money(month.added_minor),
            "spent": money(month.spent_minor),
        }
        for month in view.months
        if month.added_minor or month.spent_minor
    ]
    out["money_added"] = [
        {
            "day": item.day.isoformat(),
            "amount": money(item.amount_minor),
            "sent_as": item.foreign,
            "added_by": "them" if item.mine else "the other person",
        }
        for item in view.topups[:SHOWN]
        if not item.waiting
    ]
    if payer and view.entries is not None:
        out["entries_the_family_shares"] = [
            {
                "day": entry.day.isoformat(),
                "payee": entry.payee,
                "category": entry.category,
                "amount": money(entry.amount_minor),
                "money_back": entry.money_back,
            }
            for entry in view.entries[:SHOWN]
        ]
    return out


def guide(view_facts: dict[str, Any]) -> str:
    return GUIDE + (FOR_PAYER if view_facts["they_are"].startswith("the one") else FOR_HOME)


def _line(
    session: Session, settings: Settings, user_id: UUID, style: str
) -> tuple[str, str] | None:
    """What's left, in the words the chat uses; None for anyone who isn't in a fund."""
    from finboy.services.whatsapp import fund_english, fund_hindi, fund_malayalam

    seat = members.seat_for(session, settings, user_id)
    if seat is None:
        return None
    words = {"hi": fund_hindi, "ml": fund_malayalam}.get(style, fund_english)
    if seat.role == "payer" and not access.for_payer(session, settings, seat).open:
        return words.PAUSED, words.PAUSED
    found = totals.balance(session, seat.fund.id)
    return words.left_line(found.left_minor, found.spent_minor, found.known)


def with_left(
    session: Session, settings: Settings, user_id: UUID, answer: AssistantAnswer, style: str
) -> AssistantAnswer:
    """A total from their own records, with what's left in the fund under it."""
    line = _line(session, settings, user_id, style)
    if line is None:
        return answer
    return answer.model_copy(update={"display_text": f"{answer.display_text}\n{line[0]}"})


def left_answer(
    session: Session, settings: Settings, user_id: UUID, question: str, *, style: str, language: str
) -> AssistantAnswer | None:
    """ "How much is left?" on the website, for someone in a fund: the chat's own line, with no
    model."""
    if not said.asks_left(question):
        return None
    line = _line(session, settings, user_id, style)
    if line is None:
        return None
    text, spoken = line
    if style not in {"hi", "ml"}:
        language = "en"
    return AssistantAnswer(
        data_version=data_version(session, user_id),
        display_language=display_language(style),
        display_script=display_script(style),
        intent="balance_query",
        policy="answer",
        display_text=text,
        speech_text=spoken,
        speech_language=_language(language),
        facts=[],
        simulation=None,
        evidence_transactions=[],
        warnings=[],
    )


def _language(value: str) -> Language:
    return value if value in {"en", "hi", "ml"} else "en"  # type: ignore[return-value]
