"""The export on PostgreSQL: the page's filters, own category names and other households."""

import csv
import io
from uuid import uuid4

import pytest
from finboy.db.models.core import User
from finboy.db.models.ledger import Transaction
from finboy.services.money import personal_categories
from sqlalchemy import select

pytestmark = pytest.mark.integration


def rows(api, params: str) -> list[dict[str, str]]:
    response = api.client.get(f"/api/v1/exports?format=csv&{params}")
    assert response.status_code == 200, response.text
    return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))


def test_the_file_holds_what_the_page_shows(mailbox_api) -> None:
    api = mailbox_api
    october = "period=month&year=2026&month=10"
    with api.factory() as session:
        record = session.scalar(
            select(Transaction).where(
                Transaction.user_id == api.user_id, Transaction.status == "confirmed"
            )
        )
        own = personal_categories.create(session, api.user_id, "kuri", record.category)
        session.flush()
        record.personal_category_id = own.id
        rejected = session.scalar(
            select(Transaction).where(
                Transaction.user_id == api.user_id, Transaction.id != record.id
            )
        )
        rejected.status = "rejected"
        other = User(id=uuid4(), display_name="Another synthetic household")
        session.add(other)
        session.commit()
        merchant, stranger = record.merchant, other.id
    for scope in ("scope=all", october):
        page = api.client.get(f"/api/v1/transactions/page?limit=200&{scope}").json()
        shown = [item for item in page["items"] if item["status"] in {"confirmed", "needs_review"}]
        found = rows(api, scope)
        assert len(found) == len(shown) > 0
        assert [row["Date"] for row in found] == sorted(row["Date"] for row in found)
        paid = sum(item["amount_minor"] for item in shown if item["direction"] == "out")
        assert round(sum(float(row["Money out"] or 0) for row in found) * 100) == paid
    named = [row for row in rows(api, "scope=all") if row["Category"].startswith("kuri (")]
    assert [row["Details"] for row in named] == [merchant]
    assert rows(api, "scope=all&status=rejected")[0]["Status"] == "Rejected"
    assert all(row["Status"] == "To review" for row in rows(api, "scope=unresolved"))

    excel = api.client.get(f"/api/v1/exports?{october}")
    assert excel.content.startswith(b"PK")
    assert excel.headers["content-disposition"] == 'attachment; filename="finboy-2026-10.xlsx"'
    with api.factory() as session:
        from finboy.services.ux import export

        empty = export.make(session, user_id=stranger, query=export.ExportQuery(scope="all"))
        assert empty.count == 0
        session.rollback()
        session.delete(session.get(User, stranger))
        session.commit()
