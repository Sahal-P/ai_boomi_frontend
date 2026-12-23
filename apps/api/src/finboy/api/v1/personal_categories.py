"""A household's own categories (docs/personal-categories/contract.md).

Names are created on WhatsApp; the website lists them and renames, regroups or removes them.
Removing one keeps its records under their group. Writes are PATCH and DELETE because the API's
CORS policy allows no PUT.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from finboy.api.deps import CurrentUser
from finboy.db.models.money import PersonalCategory
from finboy.db.session import get_session
from finboy.services.ingestion.types import Category
from finboy.services.money import personal_categories
from finboy.services.money.http import MoneyRoute
from finboy.services.ux.state import TaskError

router = APIRouter(prefix="/personal-categories", tags=["money"], route_class=MoneyRoute)
DB = Annotated[Session, Depends(get_session)]

ERRORS = {
    "not_found": "category_not_found",
    "invalid_name": "category_name_invalid",
    "name_taken": "category_name_taken",
}


class PersonalCategoryItem(BaseModel):
    id: UUID
    name: str
    category: Category  # the group it counts under


class PersonalCategories(BaseModel):
    enabled: bool
    limit: int = personal_categories.MAX_NAMES
    items: list[PersonalCategoryItem]


class PersonalCategoryChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=60, strict=True)
    category: Category | None = None

    @model_validator(mode="after")
    def changes_something(self) -> PersonalCategoryChange:
        if self.name is None and self.category is None:
            raise ValueError("Supply a new name or group")
        return self


def _item(found: PersonalCategory) -> PersonalCategoryItem:
    return PersonalCategoryItem(id=found.id, name=found.name, category=found.category)  # type: ignore[arg-type]


@router.get("")
def list_categories(request: Request, session: DB, user_id: CurrentUser) -> PersonalCategories:
    found = sorted(personal_categories.names(session, user_id), key=lambda item: item.name_key)
    return PersonalCategories(
        enabled=request.app.state.settings.personal_categories_enabled,
        items=[_item(item) for item in found],
    )


@router.patch("/{personal_id}")
def change_category(
    personal_id: UUID, body: PersonalCategoryChange, session: DB, user_id: CurrentUser
) -> PersonalCategoryItem:
    try:
        if body.name is not None:
            personal_categories.rename(session, user_id, personal_id, body.name)
        if body.category is not None:
            personal_categories.regroup(session, user_id, personal_id, body.category)
    except ValueError as exc:
        session.rollback()
        raise TaskError(ERRORS.get(str(exc), "invalid_decision")) from None
    found = personal_categories.get(session, user_id, personal_id)
    if found is None:
        session.rollback()
        raise TaskError("category_not_found")
    session.commit()
    return _item(found)


@router.delete("/{personal_id}", status_code=204, response_class=Response)
def remove_category(personal_id: UUID, session: DB, user_id: CurrentUser) -> Response:
    try:
        personal_categories.remove(session, user_id, personal_id)
    except ValueError:
        session.rollback()
        raise TaskError("category_not_found") from None
    session.commit()
    return Response(status_code=204)
