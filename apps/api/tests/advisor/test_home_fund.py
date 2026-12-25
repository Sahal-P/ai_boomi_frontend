"""Ask and the Home Fund (docs/home-fund-round/contract.md): only someone in a fund gets the tool,
and it says what that person may see. Synthetic people and amounts only."""

import json
from datetime import date

import pytest
from finboy.services.advisor import home_fund, prompt, tools
from finboy.services.funds.views import (
    BalanceView,
    EntryView,
    FundView,
    LowView,
    MonthView,
    PeriodView,
    SharesView,
    TopupView,
)
from finboy.services.money.engine import CategoryTotal

from .support import FixtureToolbox, ask, call, make_settings, reply

TODAY = date(2026, 11, 7)
MONTH = {
    "kind": "this_month",
    "year": None,
    "month": None,
    "start_date": None,
    "end_date": None,
    "months": None,
    "days": None,
}


def fund(role: str = "payer", *, categories: bool = True, entries: bool = False, **changes):
    rows = [CategoryTotal(category="groceries", amount_minor=620_000, transaction_count=9)]
    shop = EntryView(
        day=TODAY, payee="Corner shop", category="groceries", amount_minor=40_000, money_back=False
    )
    values = {
        "role": role,
        "joined": True,
        "my_name": "Arjun" if role == "payer" else "Amma",
        "other_name": "Amma" if role == "payer" else "Arjun",
        "started_on": date(2026, 9, 1),
        "balance": BalanceView(
            added_minor=5_000_000, spent_minor=4_160_000, left_minor=840_000, known=True
        ),
        "days_left": 5,
        "low": LowView(limit_minor=1_000_000, automatic=True, low=True),
        "period": PeriodView(
            start=date(2026, 11, 1),
            end=TODAY,
            added_minor=5_000_000,
            spent_minor=620_000,
            categories=rows if categories else None,
        ),
        "months": [MonthView(start=date(2026, 11, 1), added_minor=5_000_000, spent_minor=620_000)],
        "topups": [
            TopupView(
                id="00000000-0000-4000-8000-0000000000aa",
                day=date(2026, 11, 2),
                amount_minor=5_000_000,
                foreign="2,150 AED",
                mine=role == "payer",
                waiting=False,
            )
        ],
        "entries": [shop] if entries else None,
        "shares": SharesView(categories=categories, entries=entries),
    }
    return FundView.model_validate(values | changes)


def names(**kwargs) -> list[str]:
    return [item["function"]["name"] for item in tools.definitions(make_settings(), **kwargs)]


def test_only_someone_in_a_fund_is_offered_the_tool(session, settings, scripted):
    assert "home_fund" not in names() and "home_fund" in names(fund=True)
    for box, expected in ((FixtureToolbox(), False), (FixtureToolbox(fund()), True)):
        model = scripted(reply("Hello."))
        ask(session, settings, box, "how can I save more?")
        (first,) = model.calls
        assert ("home_fund" in [t["function"]["name"] for t in first["tools"]]) == expected
        told = first["input"][1]["content"]
        assert ("HOME FUND" in told) == expected and ("Home Fund" in told) == expected
    # The cached instructions are the same for every household.
    assert "Home Fund" not in prompt.SYSTEM
    outside = tools.run(
        FixtureToolbox(),
        "home_fund",
        json.dumps({"period": MONTH}),
        tools.Context(today=TODAY),
        settings,
    )
    assert "unknown tool" in outside.output


def test_an_answer_about_the_fund_uses_its_own_figures(session, settings, scripted):
    box = FixtureToolbox(fund())
    scripted(
        [call("home_fund", {"period": MONTH})],
        reply("About *₹8,400* is left at home, enough for about 5 days."),
    )
    answer = ask(session, settings, box, "should I send money home this week?")
    assert "₹8,400" in answer.display_text and answer.intent == "advisor"
    assert "home_fund" in box.reads


def test_what_the_payer_is_told():
    seen = home_fund.facts(fund())
    assert (seen["left_now"], seen["running_low"], seen["may_last_about_days"]) == (
        "₹8,400",
        True,
        5,
    )
    assert seen["money_added"] == [
        {"day": "2026-11-02", "amount": "₹50,000", "sent_as": "2,150 AED", "added_by": "them"}
    ]
    assert seen["spent_by_category"] == [{"category": "groceries", "amount": "₹6,200"}]
    assert "entries_the_family_shares" not in seen
    shared = home_fund.facts(fund(entries=True))
    assert shared["entries_the_family_shares"][0]["payee"] == "Corner shop"
    hidden = home_fund.facts(fund(categories=False))
    assert hidden["spent_by_category"] == "the family doesn't share this"
    assert "groceries" not in json.dumps(hidden)


def test_below_zero_nothing_added_and_paused_are_said_plainly():
    def balance(**values) -> BalanceView:
        return BalanceView(
            **{"added_minor": 0, "spent_minor": 0, "left_minor": 0, "known": True} | values
        )

    short = home_fund.facts(fund(balance=balance(spent_minor=120_000, left_minor=-120_000)))
    assert short["more_spent_than_was_sent"] == "₹1,200" and "left_now" not in short
    empty = home_fund.facts(fund(balance=balance(spent_minor=5_000, known=False)))
    assert empty["left_now"] == "no money has been added yet"
    paused = home_fund.facts(
        fund(paused=True, balance=None, period=None, months=[], days_left=None, low=None)
    )
    assert paused["paused"] is True and "₹" not in json.dumps(paused)


@pytest.mark.parametrize("role", ["payer", "home"])
def test_nobody_at_home_hears_about_paying(role):
    guide = home_fund.guide(home_fund.facts(fund(role)))
    assert ("Never mention paying for FinBoy" in guide) == (role == "home")
    told = json.dumps(home_fund.facts(fund(role))).casefold()
    assert not any(word in told for word in ("299", "premium", "autopay", "trial", "plan"))
