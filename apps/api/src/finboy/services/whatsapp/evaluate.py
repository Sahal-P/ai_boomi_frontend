"""The gate for the diary reader's dates and amounts (docs/whatsapp.md, "Dates and card replies").

Synthetic messages in English, Hindi, Malayalam, Hinglish and Manglish (fixtures/diary/cases.json)
go through `statement.read_statements` and `statement.as_entry`, the code the app uses, with the
configured entry-parser model, read as if today were 22 November 2026. A wrong date or amount
fails the run outright, and at least 95% of cases must be read exactly. `--check` needs no
network: it checks the code's own date reading, that no date or length of time ("last 7 days") is
ever read as an amount, and that a question naming only a length of time is read as one by code.
Output names cases by ID only.
"""

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any, Literal

from finboy.core.config import Settings
from finboy.core.errors import ProviderUnavailable
from finboy.services.ingestion import dates, durations
from finboy.services.ingestion.hindi_numbers import parse_amount
from finboy.services.whatsapp import holding, statement

FIXTURES = Path(__file__).resolve().parents[4] / "fixtures" / "diary" / "cases.json"
TODAY = date(2026, 11, 22)
PASS_RATE = 0.95
Case = dict[str, Any]
Verdict = Literal["ok", "miss", "wrong"]


def cases() -> list[Case]:
    return json.loads(FIXTURES.read_text())


def _direction(case: Case) -> dates.Direction:
    return "future" if case["kind"] == "due" else "past"


def check(case: Case) -> str | None:
    """Offline: the code reads the case's date (or the reason to ask), and no amount comes from
    a date or a length of time. The model's phrases are not involved."""
    said = dates.read_date(case["text"], TODAY, _direction(case))
    plain = durations.strip(dates.strip(case["text"], said.spans))
    if (
        case["kind"] == "question"
        and durations.spans(case["text"])
        and not statement.asks_about_a_length(case["text"], TODAY)
    ):
        return "length"
    if "date" in case:
        expected = date.fromisoformat(case["date"])
        if said.day != expected and not (said.day is None and expected == TODAY):
            return "date"
    if "ask" in case and said.problem != case["ask"]:
        return "ask"
    if "items" in case:
        # A list: whatever the code splits must be the case's own amounts (SCRUM-13).
        listed = statement.list_items(plain)
        wanted = sorted(item["amount"] for item in case["items"])
        if listed is not None and sorted(amount for _, amount in listed) != wanted:
            return "items"
        return None
    amount = parse_amount(plain, entry=True)
    if amount is not None and amount != case.get("amount"):
        return "amount"
    # Money in hand is read by code, except the wordings a case leaves to the model (SCRUM-84).
    held = holding.amount(case["text"])
    if case["kind"] != "holding":
        return "holding" if held is not None else None
    return None if case.get("model") or held == case["amount"] else "holding"


def judge(case: Case, read: list[statement.Statement]) -> tuple[Verdict, str]:
    """ok, a miss (asked or misread the kind: safe), or wrong (a wrong date or amount saved)."""
    first = read[0]
    kinds = case.get("kinds", [case["kind"]])
    if case["kind"] == "question":
        kinds = [*kinds, "unclear"]  # both go to the advisor
    if first.kind not in kinds:
        # Money in hand saved as income or spending is a false record, not a safe miss.
        saved = case["kind"] == "holding" and first.amount_minor is not None
        return ("wrong" if saved else "miss"), f"kind {first.kind}"
    if "items" in case:
        # Several items: every amount saved must be one the case expects, each only once.
        wanted = Counter((item["kind"], item["amount"]) for item in case["items"])
        got = Counter((item.kind, item.amount_minor) for item in read)
        if got == wanted:
            return "ok", ""
        saved = Counter({pair: count for pair, count in got.items() if pair[1] is not None})
        return ("wrong" if saved - wanted else "miss"), "items"
    if first.kind in {"holding", "question", "unclear"}:
        return "ok", ""  # nothing is saved
    if first.amount_minor != case.get("amount"):
        return ("wrong" if first.amount_minor is not None else "miss"), "amount"
    got = first.due_date if first.kind == "due" else first.day
    if "date" in case and got != date.fromisoformat(case["date"]):
        return ("wrong" if got is not None else "miss"), "date"
    if "ask" in case and got is not None:
        return "wrong", "date"
    if "ask" in case and first.date_problem != case["ask"]:
        return "miss", "ask"
    return "ok", ""


def _read(case: Case, settings: Settings) -> tuple[Verdict, str]:
    try:
        read = statement.read_statements(case["text"], settings, TODAY)
    except ProviderUnavailable:
        return "miss", "unavailable"
    entry = statement.as_entry(read[0], case["text"], TODAY)
    return judge(case, read if entry is None else [entry])


def alone(settings: Settings) -> Settings:
    """The configured reader by itself: OpenAI, its backup, must not help it through the gate."""
    if settings.entry_parser_provider == "openai":
        return settings
    return settings.model_copy(update={"openai_api_key": None})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="the code only, no network")
    options = parser.parse_args()
    found = cases()
    if options.check:
        failures = [(case["id"], reason) for case in found if (reason := check(case))]
        for case_id, reason in failures:
            print(f"FAIL {case_id}: {reason}")
        print(f"{len(found) - len(failures)}/{len(found)} cases read by code")
        return 1 if failures else 0
    settings = alone(Settings())
    provider = settings.entry_parser_provider
    if not settings.ai_key(provider) or not settings.ai_model(
        provider, settings.openai_assistant_model
    ):
        print(f"no key or model for {provider}: the live gate needs the model, not the rules")
        return 2
    with ThreadPoolExecutor(max_workers=8) as pool:
        verdicts = list(pool.map(lambda case: _read(case, settings), found))
    for case, (verdict, reason) in zip(found, verdicts, strict=True):
        if verdict != "ok":
            print(f"{verdict.upper()} {case['id']}: {reason}")
    right = sum(verdict == "ok" for verdict, _ in verdicts)
    wrong = sum(verdict == "wrong" for verdict, _ in verdicts)
    rate = right / len(found)
    print(
        f"provider {settings.entry_parser_provider}: {right}/{len(found)} exact ({rate:.0%}), "
        f"{wrong} wrong"
    )
    return 0 if wrong == 0 and rate >= PASS_RATE else 1


if __name__ == "__main__":
    sys.exit(main())
