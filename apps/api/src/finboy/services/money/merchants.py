"""Merchant memory: what a household chose for a payee (money-manager contract).

The category is learned when the household changes a record's category (WhatsApp or the website)
and applied when the same payee's next entry is saved. Since the advisor edits round a payee can
also keep the name the household gave it, so its next entries arrive under that name; a renamed
payee takes the new name's own category first, then the one remembered for the old name. Names are
compared case-folded; unknown or masked payees are never remembered.
"""

import unicodedata
from dataclasses import dataclass, field
from typing import get_args
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from finboy.db.models.money import MerchantCategory
from finboy.services.ingestion.types import Category


def shown(name: str | None) -> str | None:
    """A payee's name as the household sees it; None when the record only holds a placeholder."""
    if not name or "[address]" in name or name.casefold().startswith("unknown"):
        return None
    return name


def merchant_key(name: str | None) -> str | None:
    clean = " ".join(unicodedata.normalize("NFC", name or "").casefold().split())
    if not clean or clean.startswith("unknown") or "[" in clean or len(clean) > 80:
        return None
    return clean


@dataclass(frozen=True)
class Memory:
    """A household's remembered payees, for code that saves many entries at once."""

    categories: dict[str, str]
    names: dict[str, str]
    # The household's own category name per payee (services/money/personal_categories.py).
    personal: dict[str, UUID] = field(default_factory=dict)

    def name(self, merchant: str | None) -> str | None:
        """The name the household gave this payee, or None."""
        key = merchant_key(merchant)
        return self.names.get(key) if key is not None else None

    def _source(self, merchant: str | None) -> str | None:
        """The key whose category applies: a renamed payee's new name first."""
        key = merchant_key(merchant)
        if key is None:
            return None
        renamed = merchant_key(self.names.get(key))
        return renamed if renamed and renamed in self.categories else key

    def category(self, merchant: str | None) -> Category | None:
        key = self._source(merchant)
        found = self.categories.get(key) if key is not None else None
        return found if found in get_args(Category) else None  # type: ignore[return-value]

    def personal_category(self, merchant: str | None) -> UUID | None:
        """The household's own category name for this payee's entries, or None."""
        key = self._source(merchant)
        return self.personal.get(key) if key is not None else None


def memory(session: Session, user_id: UUID) -> Memory:
    rows = session.execute(
        select(
            MerchantCategory.merchant_key,
            MerchantCategory.category,
            MerchantCategory.display_name,
            MerchantCategory.personal_category_id,
        ).where(MerchantCategory.user_id == user_id)
    ).all()
    return Memory(
        categories={key: category for key, category, _, _ in rows if category is not None},
        names={key: name for key, _, name, _ in rows if name},
        personal={key: personal for key, _, _, personal in rows if personal is not None},
    )


def _for(session: Session, user_id: UUID, merchant: str | None) -> Memory:
    """Only the rows one payee needs: its own and, when renamed, its new name's."""
    key = merchant_key(merchant)
    if key is None:
        return Memory({}, {})
    own = session.execute(
        select(
            MerchantCategory.category,
            MerchantCategory.display_name,
            MerchantCategory.personal_category_id,
        ).where(MerchantCategory.user_id == user_id, MerchantCategory.merchant_key == key)
    ).first()
    categories = {key: own.category} if own and own.category else {}
    names = {key: own.display_name} if own and own.display_name else {}
    personal = {key: own.personal_category_id} if own and own.personal_category_id else {}
    renamed = merchant_key(names.get(key))
    if renamed and renamed != key:
        other = session.execute(
            select(MerchantCategory.category, MerchantCategory.personal_category_id).where(
                MerchantCategory.user_id == user_id, MerchantCategory.merchant_key == renamed
            )
        ).first()
        if other and other.category:
            categories[renamed] = other.category
            if other.personal_category_id:
                personal[renamed] = other.personal_category_id
    return Memory(categories, names, personal)


def remembered(session: Session, user_id: UUID, merchant: str | None) -> Category | None:
    return _for(session, user_id, merchant).category(merchant)


def remembered_name(session: Session, user_id: UUID, merchant: str | None) -> str | None:
    return _for(session, user_id, merchant).name(merchant)


def remembered_personal(session: Session, user_id: UUID, merchant: str | None) -> UUID | None:
    return _for(session, user_id, merchant).personal_category(merchant)


def learn(
    session: Session,
    user_id: UUID,
    merchant: str | None,
    category: Category,
    *,
    personal_category_id: UUID | None = None,
) -> None:
    """Remember (or replace) a payee's category and household name, keeping any remembered
    payee name; a main category alone forgets the household name. The caller commits."""
    key = merchant_key(merchant)
    if key is None or category not in get_args(Category):
        return
    session.execute(
        insert(MerchantCategory)
        .values(
            user_id=user_id,
            merchant_key=key,
            category=category,
            personal_category_id=personal_category_id,
        )
        .on_conflict_do_update(
            index_elements=[MerchantCategory.user_id, MerchantCategory.merchant_key],
            set_={
                "category": category,
                "personal_category_id": personal_category_id,
                "updated_at": func.now(),
            },
        )
    )
