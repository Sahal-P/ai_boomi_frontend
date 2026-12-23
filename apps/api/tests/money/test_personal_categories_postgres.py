"""Personal categories on PostgreSQL (docs/personal-categories/contract.md): the real decision path
(a name moves its record to its group, a plain category takes it away, undo puts it back), the
website's API (list, rename, regroup, remove), the per-household limits and erasure."""

from uuid import UUID, uuid4

import pytest
from finboy.core.config import Settings
from finboy.db.models.ledger import Transaction, TransactionRevision
from finboy.db.models.money import MerchantCategory, PersonalCategory
from finboy.services.accounts import households
from finboy.services.money import personal_categories
from finboy.services.money.models import Correction
from finboy.services.ux import decisions
from finboy.services.ux.state import data_version
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

pytestmark = pytest.mark.integration


def _records(api, count: int) -> list[UUID]:
    """Open spending records with a payee the household can remember."""
    with api.factory() as session:
        return list(
            session.scalars(
                select(Transaction.id)
                .where(
                    Transaction.user_id == api.user_id,
                    Transaction.dataset == "household",
                    Transaction.direction == "out",
                    Transaction.status.in_(("confirmed", "needs_review")),
                    Transaction.merchant.not_ilike("unknown%"),
                )
                .order_by(Transaction.occurred_at, Transaction.id)
                .limit(count)
            )
        )


def _name(api, name: str, category: str) -> UUID:
    with api.factory() as session:
        item = personal_categories.create(session, api.user_id, name, category)
        session.commit()
        return item.id


def _decide(api, transaction_id: UUID, correction: Correction) -> decisions.DecisionResult:
    with api.factory() as session:
        return decisions.decide(
            session,
            user_id=api.user_id,
            transaction_id=transaction_id,
            request=decisions.DecisionRequest(
                action="correct",
                correction=correction,
                expected_version=data_version(session, api.user_id),
            ),
        )


def _state(api, transaction_id: UUID) -> tuple[str, UUID | None]:
    with api.factory() as session:
        row = session.get(Transaction, transaction_id)
        return row.category, row.personal_category_id


def test_a_name_moves_its_record_and_a_plain_category_takes_it_away(mailbox_api) -> None:
    api = mailbox_api
    (record,) = _records(api, 1)
    kuri = _name(api, "kuri", "investments")
    _decide(api, record, Correction(personal_category_id=kuri))
    assert _state(api, record) == ("investments", kuri)
    with api.factory() as session:
        merchant = session.get(Transaction, record).merchant
        payee = session.scalar(
            select(MerchantCategory).where(MerchantCategory.user_id == api.user_id)
        )
        assert payee is not None and payee.merchant_key == " ".join(merchant.casefold().split())
        assert (payee.category, payee.personal_category_id) == ("investments", kuri)
        fields = set(
            session.scalars(
                select(TransactionRevision.field).where(
                    TransactionRevision.transaction_id == record
                )
            )
        )
        assert {"category", "personal_category_id"} <= fields
    detail = api.client.get(f"/api/v1/transactions/{record}").json()
    assert detail["transaction"]["personal_category"] == {"id": str(kuri), "name": "kuri"}
    listed = api.client.get("/api/v1/transactions").json()
    assert next(row for row in listed if row["id"] == str(record))["personal_category"]["name"] == (
        "kuri"
    )

    plain = _decide(api, record, Correction(category="food_dining"))
    assert _state(api, record) == ("food_dining", None)
    with api.factory() as session:
        payee = session.scalar(
            select(MerchantCategory).where(MerchantCategory.user_id == api.user_id)
        )
        assert (payee.category, payee.personal_category_id) == ("food_dining", None)
    undone = api.client.post(
        f"/api/v1/transactions/{record}/decisions/{plain.decision_id}/undo",
        json={"expected_version": plain.data_version},
    )
    assert undone.status_code == 200
    assert _state(api, record) == ("investments", kuri)


def test_switching_names_is_one_step_in_the_history(mailbox_api) -> None:
    api = mailbox_api
    (record,) = _records(api, 1)
    kuri, maid = _name(api, "kuri", "investments"), _name(api, "maid", "wages")
    _decide(api, record, Correction(personal_category_id=kuri))
    _decide(api, record, Correction(personal_category_id=maid))
    assert _state(api, record) == ("wages", maid)
    with api.factory() as session:
        steps = session.execute(
            select(TransactionRevision.old_value, TransactionRevision.new_value)
            .where(
                TransactionRevision.transaction_id == record,
                TransactionRevision.field == "personal_category_id",
            )
            .order_by(TransactionRevision.changed_at)
        ).all()
    assert [tuple(step) for step in steps] == [(None, str(kuri)), (str(kuri), str(maid))]


def test_clearing_a_name_keeps_the_group(mailbox_api) -> None:
    api = mailbox_api
    (record,) = _records(api, 1)
    kuri = _name(api, "kuri", "investments")
    _decide(api, record, Correction(personal_category_id=kuri))
    _decide(api, record, Correction(personal_category_id=None))
    assert _state(api, record) == ("investments", None)
    with pytest.raises(decisions.TaskError):
        _decide(api, record, Correction(personal_category_id=uuid4()))


def test_undo_after_a_name_was_removed_keeps_the_group(mailbox_api) -> None:
    api = mailbox_api
    (record,) = _records(api, 1)
    kuri, chitty = _name(api, "kuri", "investments"), _name(api, "chitty", "investments")
    _decide(api, record, Correction(personal_category_id=kuri))
    moved = _decide(api, record, Correction(personal_category_id=chitty))
    with api.factory() as session:
        personal_categories.remove(session, api.user_id, kuri)
        session.commit()
    undone = api.client.post(
        f"/api/v1/transactions/{record}/decisions/{moved.decision_id}/undo",
        json={"expected_version": moved.data_version},
    )
    assert undone.status_code == 200
    assert _state(api, record) == ("investments", None)


def test_the_website_renames_regroups_and_removes_a_name(mailbox_api) -> None:
    api = mailbox_api
    first, second = _records(api, 2)
    kuri = _name(api, "kuri", "other")
    for record in (first, second):
        _decide(api, record, Correction(personal_category_id=kuri))
    listed = api.client.get("/api/v1/personal-categories")
    assert listed.status_code == 200 and listed.headers["cache-control"] == "no-store"
    assert listed.json() == {
        "enabled": False,
        "limit": 10,
        "items": [{"id": str(kuri), "name": "kuri", "category": "other"}],
    }

    moved = api.client.patch(
        f"/api/v1/personal-categories/{kuri}", json={"category": "investments"}
    )
    assert moved.status_code == 200 and moved.json()["category"] == "investments"
    assert {_state(api, record) for record in (first, second)} == {("investments", kuri)}
    with api.factory() as session:
        reasons = set(
            session.scalars(
                select(TransactionRevision.reason).where(
                    TransactionRevision.transaction_id.in_([first, second]),
                    TransactionRevision.field == "category",
                )
            )
        )
        assert "personal_category_regrouped" in reasons

    renamed = api.client.patch(f"/api/v1/personal-categories/{kuri}", json={"name": "Chitty fund"})
    assert renamed.status_code == 200 and renamed.json()["name"] == "Chitty fund"
    for body, code in (
        ({"name": "ok"}, "category_name_invalid"),
        ({"name": "kuri 500"}, "category_name_invalid"),
    ):
        refused = api.client.patch(f"/api/v1/personal-categories/{kuri}", json=body)
        assert refused.status_code == 422 and refused.json()["error"]["code"] == code
    assert api.client.patch(f"/api/v1/personal-categories/{kuri}", json={}).status_code == 422

    removed = api.client.delete(f"/api/v1/personal-categories/{kuri}")
    assert removed.status_code == 204
    assert {_state(api, record) for record in (first, second)} == {("investments", None)}
    assert api.client.get("/api/v1/personal-categories").json()["items"] == []
    again = api.client.delete(f"/api/v1/personal-categories/{kuri}")
    assert again.status_code == 404 and again.json()["error"]["code"] == "category_not_found"
    missing = api.client.patch(f"/api/v1/personal-categories/{uuid4()}", json={"name": "maid"})
    assert missing.status_code == 404


def test_a_second_name_with_the_same_spelling_is_refused(mailbox_api) -> None:
    api = mailbox_api
    kuri = _name(api, "kuri", "other")
    chitty = _name(api, "chitty", "other")
    taken = api.client.patch(f"/api/v1/personal-categories/{chitty}", json={"name": "KURI"})
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "category_name_taken"
    same = api.client.patch(f"/api/v1/personal-categories/{kuri}", json={"name": "Kuri"})
    assert same.status_code == 200 and same.json()["name"] == "Kuri"


def test_names_are_unique_and_capped_per_household(mailbox_api) -> None:
    api = mailbox_api
    with api.factory() as session:
        for letter in "abcdefghij":
            personal_categories.create(session, api.user_id, f"name {letter}", "other")
        session.commit()
        with pytest.raises(ValueError, match="full"):
            personal_categories.create(session, api.user_id, "maid", "other")
        session.rollback()
        for duplicate in (
            PersonalCategory(
                user_id=api.user_id, number=1, name="maid", name_key="maid", category="other"
            ),
            PersonalCategory(
                user_id=api.user_id, number=1, name="name a", name_key="name a", category="other"
            ),
            PersonalCategory(
                user_id=api.user_id, number=11, name="maid", name_key="maid", category="other"
            ),
        ):
            session.add(duplicate)
            with pytest.raises(IntegrityError):
                session.flush()
            session.rollback()


def test_erasure_removes_the_households_names(mailbox_api) -> None:
    api = mailbox_api
    (record,) = _records(api, 1)
    kuri = _name(api, "kuri", "investments")
    _decide(api, record, Correction(personal_category_id=kuri))
    with api.factory() as session:
        counts = households.remove_household_data(session, api.user_id, Settings())
        session.commit()
        assert counts["personal_categories"] == 1
        left = select(func.count()).select_from(PersonalCategory)
        assert session.scalar(left.where(PersonalCategory.user_id == api.user_id)) == 0
