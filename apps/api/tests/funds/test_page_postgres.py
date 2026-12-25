"""The Home Fund's page (docs/home-fund-round/contract.md): the same figures as the chat, and
nothing the payer may not see, not even in the data behind the page."""

import json
from contextlib import contextmanager
from datetime import date, timedelta
from io import BytesIO
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from finboy.api import deps
from finboy.core.clock import today_ist
from finboy.db.models.ledger import Transaction
from finboy.main import create_app
from finboy.services.billing import mandates
from finboy.services.funds import members, topups, totals
from finboy.services.ux.privacy import export_records
from sqlalchemy import select

from .test_fund_postgres import add
from .test_views_postgres import paying, share

pytestmark = pytest.mark.integration

FUND = "/api/v1/fund"
NUMBER = "919000000099"


@contextmanager
def site(world, user, **changes):
    """The website, signed in as one person."""
    settings = world.settings.model_copy(update={"whatsapp_public_number": NUMBER, **changes})
    app = create_app(settings)
    app.dependency_overrides[deps.current_user_id] = lambda: user
    with TestClient(app) as client:
        yield client


MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def workbook(data: bytes) -> dict[str, list[list[str]]]:
    """Every sheet's cells as text, by its name. The project has no Excel reader."""
    with ZipFile(BytesIO(data)) as book:
        shared = [
            "".join(part.text or "" for part in item.iter(f"{MAIN}t"))
            for item in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))
        ]
        names = [
            item.get("name")
            for item in ElementTree.fromstring(book.read("xl/workbook.xml")).iter(f"{MAIN}sheet")
        ]
        sheets = {}
        for number, name in enumerate(names, start=1):
            tree = ElementTree.fromstring(book.read(f"xl/worksheets/sheet{number}.xml"))
            assert not list(tree.iter(f"{MAIN}f")), "no formulas"
            sheets[name] = [
                [
                    shared[int(cell.findtext(f"{MAIN}v"))]
                    if cell.get("t") == "s"
                    else cell.findtext(f"{MAIN}v") or ""
                    for cell in row
                ]
                for row in tree.iter(f"{MAIN}row")
            ]
        return sheets


@pytest.fixture
def pair(world):
    payer, home = world.person("Arjun"), world.person("Amma")
    return world, payer, home, world.fund(payer, home)


def test_starting_inviting_and_joining_from_the_page(world):
    payer = world.person()
    with site(world, payer) as web:
        assert web.get(FUND).json() == {"fund": None, "ended": None, "can_invite": True}
        assert web.post(FUND, json={"role": "payer", "name": "tea 20"}).status_code == 422
        page = web.post(FUND, json={"role": "payer", "name": "  Arjun  "}).json()
        fund = page["fund"]
        assert (fund["role"], fund["my_name"], fund["joined"]) == ("payer", "Arjun", False)
        again = web.post(FUND, json={"role": "home", "name": "Arjun"})
        assert (again.status_code, again.json()["error"]["code"]) == (409, "in_a_fund")
        sent = web.post(FUND + "/invite", json={"language": "ml"}).json()
        message = parse_qs(urlsplit(sent["url"]).query)["text"][0]
        assert message == sent["message"] and message.startswith("🏠 ഞാൻ FinBoy-ൽ ഒരു ഹോം ഫണ്ട്")
        assert f"https://wa.me/{NUMBER}?text=" in message
        code = members.read_code(unquote(message.rsplit("text=", 1)[1]))
        assert sent["expires_on"] == (today_ist() + timedelta(days=7)).isoformat()
        assert web.get(FUND).json()["fund"]["invite"] is not None
        assert code not in web.get(FUND).text, "only the answer to the tap ever has it"
        assert web.post(FUND + "/invite/cancel").json()["fund"]["invite"] is None
    home = world.person()
    with world.pg() as session:
        assert members.find(session, world.settings, code, home).state == "gone"


def test_the_page_shows_the_chats_figures_to_both(pair):
    world, payer, home, fund = pair
    add(world, payer, 50_000)
    world.spend(home, 30_000, fund=fund, category="rent")
    world.spend(home, 20_000, fund=fund)
    pages = []
    for user in (payer, home):
        with site(world, user) as web:
            pages.append(web.get(FUND).json()["fund"])
    for page in pages:
        assert page["balance"] == {
            "added_minor": 5_000_000,
            "spent_minor": 5_000_000,
            "left_minor": 0,
            "known": True,
        }
        assert page["period"]["spent_minor"] == 5_000_000
        assert [m["added_minor"] for m in page["months"]][-1] == 5_000_000
        assert len(page["months"]) == 6
    with world.pg() as session:
        assert totals.balance(session, fund).left_minor == 0


def test_nothing_private_is_in_any_answer_the_payer_can_get(pair):
    world, payer, home, fund = pair
    add(world, payer, 1_000)
    world.spend(home, 200, fund=fund, merchant="Corner shop")
    secret = world.spend(home, 777, fund=None, merchant="Secret Clinic", category="health")
    share(world, home, shares_entries=True)
    with site(world, payer) as web:
        answers = [
            web.get(FUND).text,
            web.get(FUND + "?period=month&year=2026&month=1").text,
            web.get("/api/v1/transactions/page?scope=all").text,
            web.get("/api/v1/money/summary").text,
        ]
        answers.append(str(workbook(web.get(FUND + "/export").content)))
        assert "Corner shop" in answers[0] and "Corner shop" in answers[-1]
        for text in answers:
            for hidden in ("Secret", "777", "health", "Health", str(secret), str(home)):
                assert hidden not in text
        # Nor can the payer touch the family's entries by their IDs.
        for method, path, body in (
            ("PATCH", f"{FUND}/entries/{secret}", {"private": False}),
            ("GET", f"/api/v1/transactions/{secret}", None),
        ):
            assert web.request(method, path, json=body).status_code == 404
    with world.pg() as session:
        assert session.get(Transaction, secret).fund_id is None


def test_the_file_has_the_pages_totals(pair):
    world, payer, home, fund = pair
    add(world, payer, 50_000)
    world.spend(home, 30_000, fund=fund, category="rent")
    world.spend(home, 1_234, fund=fund)
    with site(world, payer) as web:
        page = web.get(FUND).json()["fund"]
        answer = web.get(FUND + "/export")
        assert answer.headers["content-disposition"].endswith(f'-{today_ist():%Y-%m}.xlsx"')
        book = workbook(answer.content)
    rows = {row[0]: float(row[1]) for row in book["Home Fund"][1:] if row[1] != "Rupees"}
    assert rows["Added this month"] * 100 == page["period"]["added_minor"]
    assert rows["Spent this month"] * 100 == page["period"]["spent_minor"]
    assert rows["Left now"] * 100 == page["balance"]["left_minor"]
    assert rows["Rent"] == 30_000 and "Spending" not in book
    share(world, home, shares_categories=False)
    with site(world, payer) as web:
        assert "Rent" not in str(workbook(web.get(FUND + "/export").content))


def test_money_added_fixed_taken_out_and_put_back(pair):
    world, payer, home, _ = pair
    today = today_ist().isoformat()
    with site(world, payer) as web:
        body = {"amount_minor": 4_600_000, "day": today}
        added = web.post(
            FUND + "/topups", json=body | {"foreign_amount": "2000", "foreign_currency": "AED"}
        ).json()
        assert added["same_as"] is None
        assert added["page"]["fund"]["topups"][0]["foreign"] == "2,000 AED"
        one = f"{FUND}/topups/{added['topup_id']}"
        fixed = web.patch(one, json={"amount_minor": 4_500_000}).json()["fund"]
        assert fixed["balance"]["left_minor"] == 4_500_000
        gone = web.patch(one, json={"action": "remove"}).json()["fund"]
        assert gone["topups"] == [] and gone["balance"]["known"] is False
        assert web.patch(one, json={"action": "remove"}).status_code == 409
        back = web.patch(one, json={"action": "restore"}).json()["fund"]
        assert back["balance"]["left_minor"] == 4_500_000
        for bad in (
            {"amount_minor": 0, "day": today},
            {"amount_minor": 1.5, "day": today},
            {"amount_minor": 100, "day": (today_ist() + timedelta(days=1)).isoformat()},
            {"amount_minor": 100, "day": today, "foreign_amount": "5"},
            {"amount_minor": 100, "day": today, "foreign_amount": "5", "foreign_currency": "XYZ"},
        ):
            assert web.post(FUND + "/topups", json=bad).status_code == 422, bad
    # The family can see it but not change it.
    with site(world, home) as web:
        assert web.patch(one, json={"action": "remove"}).status_code == 404
        assert web.get(FUND).json()["fund"]["topups"][0]["mine"] is False


@pytest.mark.parametrize("action,left", [("same", 4_600_000), ("both", 9_200_000)])
def test_the_same_transfer_from_both_is_asked_about(pair, action, left):
    world, payer, home, _ = pair
    body = {"amount_minor": 4_600_000, "day": today_ist().isoformat()}
    with site(world, home) as web:
        assert web.post(FUND + "/topups", json=body).json()["same_as"] is None
    with site(world, payer) as web:
        added = web.post(FUND + "/topups", json=body).json()
        assert added["same_as"] == {"day": body["day"], "amount_minor": 4_600_000}
        assert added["page"]["fund"]["balance"]["left_minor"] == 4_600_000, "not counted yet"
        page = web.patch(f"{FUND}/topups/{added['topup_id']}", json={"action": action}).json()
        assert page["fund"]["balance"]["left_minor"] == left


def test_each_side_changes_only_its_own_settings(pair):
    world, payer, home, _ = pair
    with site(world, payer) as web:
        page = web.patch(
            FUND + "/settings", json={"low_alerts": False, "low_minor": 400_000}
        ).json()["fund"]
        assert page["messages"] == {"low": False, "weekly": True}
        assert page["low"] == {"limit_minor": 400_000, "automatic": False, "low": False}
        automatic = web.patch(FUND + "/settings", json={"low_automatic": True}).json()["fund"]
        assert automatic["low"]["automatic"] is True
        assert web.patch(FUND + "/settings", json={"shares_entries": True}).status_code == 404
        assert web.patch(FUND + "/settings", json={}).status_code == 404
    with site(world, home) as web:
        page = web.patch(FUND + "/settings", json={"shares_categories": False}).json()["fund"]
        assert page["shares"] == {"categories": False, "entries": False}
        assert page["messages"] is None and page["plan"] is None
        assert web.patch(FUND + "/settings", json={"weekly": False}).status_code == 404
        assert web.patch(FUND + "/name", json={"name": "Amma K"}).status_code == 200
    with site(world, payer) as web:
        fund = web.get(FUND).json()["fund"]
        assert fund["period"]["categories"] is None and fund["other_name"] == "Amma K"


@pytest.mark.parametrize("who", ["payer", "home"])
def test_leaving_ends_it_for_both_and_only_the_payer_hears_about_autopay(pair, monkeypatch, who):
    world, payer, home, fund = pair
    world.spend(home, 300, fund=fund)
    stopped = []
    monkeypatch.setattr(mandates, "stop_fund", lambda _s, _c, user: stopped.append(user) or True)
    leaver, other = (payer, home) if who == "payer" else (home, payer)
    with site(world, leaver) as web:
        left = web.post(FUND + "/leave").json()
        assert left["autopay"] == ("off" if who == "payer" else None)
        assert left["page"] == {"fund": None, "ended": None, "can_invite": True}
        again = web.post(FUND + "/leave")
        assert (again.status_code, again.json()["error"]["code"]) == (409, "fund_closed")
    assert stopped == [payer], "whoever leaves"
    with site(world, other) as web:
        page = web.get(FUND).json()
        assert page["fund"] is None
        assert page["ended"] == {
            "on": today_ist().isoformat(),
            "by_payer": who == "payer",
            "by_finboy": False,
        }
    with site(world, home) as web:
        assert len(web.get("/api/v1/transactions/page?scope=all").json()["items"]) == 1


def test_a_paused_payer_sees_only_what_they_added(pair):
    world, payer, home, fund = pair
    add(world, payer, 5_000)
    for _ in range(6):
        world.spend(home, 100, fund=fund)
    with world.pg() as session:
        members.seat(session, payer).fund.week_told_at = members.datetime.now(members.UTC)
        session.commit()
    settings = paying(world)
    with site(world, payer, billing_enabled=True, billing_owner_included=False) as web:
        assert settings.billing_enabled
        page = web.get(FUND).json()["fund"]
        assert page["paused"] and page["balance"] is None and page["period"] is None
        assert page["months"] == [] and len(page["topups"]) == 1
        assert web.get(FUND + "/export").status_code == 402


def test_an_entry_can_be_private_from_quick_add_and_afterwards(pair):
    world, payer, home, _ = pair
    add(world, payer, 1_000)
    entry = {
        "kind": "spent",
        "amount_minor": 20_000,
        "counterparty": "Corner shop",
        "category": "groceries",
        "day": today_ist().isoformat(),
    }
    with site(world, home) as web:
        shared = web.post("/api/v1/entries", json=entry).json()["transaction_id"]
        kept = web.post("/api/v1/entries", json=entry | {"amount_minor": 30_000, "private": True})
        hidden = kept.json()["transaction_id"]
        rows = web.get("/api/v1/transactions/page?scope=all").json()["items"]
        assert {row["id"]: row["home_fund"] for row in rows} == {shared: "paid", hidden: "private"}
        assert web.get(FUND).json()["fund"]["balance"]["left_minor"] == 80_000
        web.patch(f"{FUND}/entries/{hidden}", json={"private": False})
        assert web.get(FUND).json()["fund"]["balance"]["left_minor"] == 50_000
        answer = web.patch(f"{FUND}/entries/{shared}", json={"private": True})
        assert answer.json() == {"home_fund": "private"}
        assert web.get(FUND).json()["fund"]["balance"]["left_minor"] == 70_000
        assert web.patch(f"{FUND}/entries/{uuid4()}", json={"private": True}).status_code == 404


def test_the_session_says_which_side_they_are_on_and_everyone_else_sees_nothing(pair):
    world, payer, home, _ = pair
    other = world.person()
    world.spend(other, 100, fund=None)
    from finboy.api.v1 import auth as routes

    seen = {}
    for user in (payer, home, other):
        app = create_app(world.settings)
        with pytest.MonkeyPatch.context() as patch, TestClient(app) as web:
            patch.setattr(routes, "current_user_id", lambda *_args, user=user: user)
            seen[user] = web.get("/api/v1/auth/session").json()["home_fund"]
    assert [seen[user]["role"] for user in (payer, home, other)] == ["payer", "home", None]
    assert not any(value["offered"] for value in seen.values())
    with site(world, other) as web:
        rows = web.get("/api/v1/transactions/page?scope=all").json()["items"]
        assert [row["home_fund"] for row in rows] == [None]
    off = world.settings.model_copy(update={"home_fund_enabled": False})
    app = create_app(off)
    app.dependency_overrides[deps.current_user_id] = lambda: payer
    with TestClient(app) as web:
        assert web.get(FUND).status_code == 404
        assert web.post(FUND, json={"role": "payer", "name": "A"}).status_code == 404
        assert web.get("/api/v1/auth/session").json()["home_fund"] is None


def test_an_entry_from_before_they_joined_has_no_label(world):
    payer, home = world.person(), world.person()
    old = world.spend(home, 100, fund=None, day=date.today() - timedelta(days=3))
    world.fund(payer, home)
    with site(world, home) as web:
        rows = web.get("/api/v1/transactions/page?scope=all").json()["items"]
    assert [(row["id"], row["home_fund"]) for row in rows] == [(str(old), None)]
    with world.pg() as session:
        assert session.scalar(select(Transaction.fund_id).where(Transaction.id == old)) is None


def test_quick_add_knows_money_sent_home_cash_and_personal(pair, monkeypatch):
    from finboy.api.v1 import entries as routes
    from finboy.services.whatsapp.statement import Statement

    world, payer, home, _ = pair
    heard = []

    def reader(text, *_args):
        heard.append(text)
        return Statement("spent", 90_000, "Shoes", day=today_ist(), category="shopping")

    monkeypatch.setattr(routes.statement, "read_statement", reader)

    def preview(web, text):
        return web.post("/api/v1/entries/preview", json={"text": text}).json()

    with site(world, payer) as web:
        sent = preview(web, "sent 50000 home")
        assert (sent["kind"], sent["sent_home"]["amount_minor"]) == ("home_fund", 5_000_000)
        abroad = preview(web, "sent 2000 AED home (46000)")["sent_home"]
        assert (abroad["foreign_amount"], abroad["foreign_currency"]) == ("2000", "AED")
        assert abroad["amount_minor"] == 4_600_000
        assert heard == [], "read by rules"
        assert preview(web, "atm withdrawal 10000")["kind"] == "spent", "the payer's own cash"
        assert preview(web, "shoes 900 personal")["private"] is False
    heard.clear()
    with site(world, home) as web:
        assert preview(web, "atm withdrawal 10000")["kind"] == "cash" and heard == []
        kept = preview(web, "shoes 900 personal")
        assert (kept["kind"], kept["private"], heard) == ("spent", True, ["shoes 900"])
        assert preview(web, "shoes 900")["private"] is False
    with site(world, world.person()) as web:
        assert preview(web, "sent 50000 home")["kind"] == "spent", "nobody else sees a change"


def test_export_my_data_has_their_own_side_and_nothing_of_the_others(pair):
    world, payer, home, fund = pair
    add(world, payer, 54_321)
    with world.pg() as session:
        seat = members.seat(session, home)
        assert seat is not None
        topups.add(session, seat, amount_minor=1_234_00, day=today_ist())
        members.rename(seat, "Amma")
        session.commit()
    world.spend(home, 777, fund=fund, merchant="Secret Clinic")

    def copy(user):
        with world.pg() as session:
            return export_records(session, user_id=user)

    for step in ("open", "closed"):
        theirs, homes = copy(payer), copy(home)
        [sent] = theirs["home_funds"]
        assert (sent["role"], sent["left_at"] is None) == ("payer", step == "open")
        assert [row["amount_minor"] for row in sent["money_added"]] == [54_321_00]
        assert "shares" not in sent
        for hidden in ("Secret Clinic", "77700", "123400", "Amma"):
            assert hidden not in json.dumps(theirs)
        [kept] = homes["home_funds"]
        assert kept["name"] == "Amma"
        assert kept["shares"] == {"categories": True, "entries": False}
        assert [row["amount_minor"] for row in kept["money_added"]] == [1_234_00]
        assert "5432100" not in json.dumps(homes)
        with world.pg() as session:
            members.close(session, fund, "home")
            session.commit()
    # Someone who was never in one gets the file they always got.
    assert "home_funds" not in copy(world.person("Rema"))
