"""A household's own categories: names it gave ("kuri"), each counted under one main category.

docs/personal-categories/contract.md. A name is created on WhatsApp, when the household types it in
the category list, and renamed, regrouped or removed on the website. Every record keeps one of the
main categories (the name's group), so reports, budgets and Ask are unchanged. Names are household
data: never logged, never shown in admin, erased with the household. Callers commit.
"""

import unicodedata
from typing import get_args
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from finboy.core.clock import now_ist
from finboy.db.models.ledger import Transaction
from finboy.db.models.money import MerchantCategory, PersonalCategory
from finboy.services.ingestion.types import Category
from finboy.services.ledger.reconcile import correct_transaction, revision

MAX_NAMES = 10
NAME_LENGTH = 24  # a WhatsApp list row title holds at most 24 characters
MAX_WORDS = 3

# Malayalam written with legacy chillus (consonant + virama + zero-width joiner) and with atomic
# chillus looks the same; NFC does not join them, so names are compared with atomic chillus.
_CHILLUS = {
    "\u0d23\u0d4d\u200d": "\u0d7a",
    "\u0d28\u0d4d\u200d": "\u0d7b",
    "\u0d30\u0d4d\u200d": "\u0d7c",
    "\u0d32\u0d4d\u200d": "\u0d7d",
    "\u0d33\u0d4d\u200d": "\u0d7e",
    "\u0d15\u0d4d\u200d": "\u0d7f",
}


_JOINERS = str.maketrans("", "", "\u200d\u200c")  # zero-width joiner and non-joiner


def atomic_chillus(text: str) -> str:
    """Malayalam legacy chillus (consonant, virama, zero-width joiner) as the atomic ones."""
    for sequence, chillu in _CHILLUS.items():
        text = text.replace(sequence, chillu)
    return text


def key(text: str) -> str:
    """The form names are compared in: NFC, atomic chillus, no joiners, case-folded, single
    spaces."""
    clean = atomic_chillus(unicodedata.normalize("NFC", text)).translate(_JOINERS)
    return " ".join(clean.casefold().split())


# Replies people send in chat, in English, Hinglish, Manglish, Hindi and Malayalam: never a name.
STOPWORDS = frozenset(
    key(word)
    for word in (
        "hi",
        "hello",
        "ok",
        "okay",
        "thanks",
        "thank you",
        "stop",
        "help",
        "undo",
        "yes",
        "no",
        "cancel",
        "wrong",
        "sheri",
        "seri",
        "ശരി",
        "accha",
        "acha",
        "अच्छा",
        "haan",
        "हाँ",
        "हां",
        "hm",
        "hmm",
        "hmmm",
        "theek",
        "theek hai",
        "ठीक",
        "ठीक है",
        "nahi",
        "nahin",
        "नहीं",
        "venda",
        "വേണ്ട",
        "pinne",
        "പിന്നെ",
        "ruko",
        "रुको",
        "baad mein",
        "बाद में",
    )
)


def as_name(text: str) -> str | None:
    """`text` as a category name, or None: 1-3 words and at most 24 characters, with a letter,
    without digits or links, and not a chat reply such as "ok", "sheri" or "👍"."""
    name = " ".join(unicodedata.normalize("NFC", text).split()).strip(".!")
    if not name or len(name) > NAME_LENGTH or len(name.split()) > MAX_WORDS:
        return None
    if any(char.isdigit() for char in name) or any(mark in name for mark in "/@:"):
        return None
    if not any(unicodedata.category(char).startswith("L") for char in name):
        return None  # emoji or punctuation only
    if "http" in name.casefold() or "www." in name.casefold() or key(name) in STOPWORDS:
        return None
    return name


def names(session: Session, user_id: UUID) -> list[PersonalCategory]:
    """The household's names, most recently used first."""
    return list(
        session.scalars(
            select(PersonalCategory)
            .where(PersonalCategory.user_id == user_id)
            .order_by(PersonalCategory.last_used_at.desc(), PersonalCategory.number)
        )
    )


def get(session: Session, user_id: UUID, personal_id: UUID) -> PersonalCategory | None:
    return session.scalar(
        select(PersonalCategory).where(
            PersonalCategory.user_id == user_id, PersonalCategory.id == personal_id
        )
    )


def numbered(session: Session, user_id: UUID, number: int) -> PersonalCategory | None:
    return session.scalar(
        select(PersonalCategory).where(
            PersonalCategory.user_id == user_id, PersonalCategory.number == number
        )
    )


def find(session: Session, user_id: UUID, text: str) -> PersonalCategory | None:
    """The household's name that `text` spells, ignoring case and chillu forms."""
    return session.scalar(
        select(PersonalCategory).where(
            PersonalCategory.user_id == user_id, PersonalCategory.name_key == key(text)
        )
    )


def create(session: Session, user_id: UUID, name: str, category: str) -> PersonalCategory:
    """A new name under `category`. ValueError: "invalid_name", "name_taken" or "full" (ten)."""
    clean = as_name(name)
    if clean is None or category not in get_args(Category):
        raise ValueError("invalid_name")
    if find(session, user_id, clean) is not None:
        raise ValueError("name_taken")
    taken = set(
        session.scalars(select(PersonalCategory.number).where(PersonalCategory.user_id == user_id))
    )
    if len(taken) >= MAX_NAMES:
        raise ValueError("full")
    item = PersonalCategory(
        user_id=user_id,
        number=min(set(range(1, MAX_NAMES + 1)) - taken),
        name=clean,
        name_key=key(clean),
        category=category,
        last_used_at=now_ist(),
    )
    session.add(item)
    session.flush()
    return item


def rename(session: Session, user_id: UUID, personal_id: UUID, name: str) -> PersonalCategory:
    """ValueError: "not_found", "invalid_name" or "name_taken"."""
    item = get(session, user_id, personal_id)
    if item is None:
        raise ValueError("not_found")
    clean = as_name(name)
    if clean is None:
        raise ValueError("invalid_name")
    other = find(session, user_id, clean)
    if other is not None and other.id != item.id:
        raise ValueError("name_taken")
    item.name, item.name_key, item.updated_at = clean, key(clean), now_ist()
    session.flush()
    return item


def regroup(session: Session, user_id: UUID, personal_id: UUID, category: str) -> PersonalCategory:
    """Count a name under another group: its open records move with it, each change kept in the
    record's history, and so do the payees that remember it. ValueError: "not_found",
    "invalid_category"."""
    item = get(session, user_id, personal_id)
    if item is None:
        raise ValueError("not_found")
    if category not in get_args(Category):
        raise ValueError("invalid_category")
    if category == item.category:
        return item
    item.category, item.updated_at = category, now_ist()
    moving = session.scalars(
        select(Transaction.id).where(
            Transaction.user_id == user_id,
            Transaction.personal_category_id == item.id,
            Transaction.status.in_(("confirmed", "needs_review")),
        )
    ).all()
    for transaction_id in moving:
        correct_transaction(
            session,
            user_id=user_id,
            transaction_id=transaction_id,
            category=category,  # type: ignore[arg-type]
            reason="personal_category_regrouped",
            keep_personal=True,
        )
    session.execute(
        update(MerchantCategory)
        .where(
            MerchantCategory.user_id == user_id,
            MerchantCategory.personal_category_id == item.id,
        )
        .values(category=category, updated_at=func.now())
    )
    session.flush()
    return item


def remove(session: Session, user_id: UUID, personal_id: UUID) -> None:
    """Remove a name. Its records and payees keep their group: the database sets their link to
    null. ValueError: "not_found"."""
    item = get(session, user_id, personal_id)
    if item is None:
        raise ValueError("not_found")
    # The database would set these to null too; doing it here keeps loaded records current.
    for model in (Transaction, MerchantCategory):
        session.execute(
            update(model)
            .where(model.user_id == user_id, model.personal_category_id == item.id)
            .values(personal_category_id=None)
        )
    session.delete(item)
    session.flush()


def assign(
    session: Session, item: Transaction, personal: PersonalCategory | None, *, reason: str
) -> None:
    """Give a record a household name, whose group must already be its category, or take the name
    away. The change is kept in the record's history."""
    new = personal.id if personal is not None else None
    if personal is not None:
        personal.last_used_at = now_ist()
    if item.personal_category_id == new:
        session.flush()
        return
    old = item.personal_category_id
    revision(
        session,
        item,
        "personal_category_id",
        str(old) if old else None,
        str(new) if new else None,
        reason=reason,
        changed_by="user",
    )
    item.personal_category_id = new
    item.updated_at = now_ist()
    session.flush()


def by_id(session: Session, user_id: UUID, ids: set[UUID]) -> dict[UUID, PersonalCategory]:
    """The household's names for a page of records, in one query."""
    if not ids:
        return {}
    return {
        item.id: item
        for item in session.scalars(
            select(PersonalCategory).where(
                PersonalCategory.user_id == user_id, PersonalCategory.id.in_(ids)
            )
        )
    }
