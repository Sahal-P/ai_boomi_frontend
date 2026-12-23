import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from finboy.api.deps import CurrentUser
from finboy.db.session import get_session
from finboy.services.money.http import MoneyRoute
from finboy.services.ux import export

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/exports", tags=["exports"], route_class=MoneyRoute)
DB = Annotated[Session, Depends(get_session)]


@router.get("", response_class=Response)
def exports(
    session: DB, user_id: CurrentUser, query: Annotated[export.ExportQuery, Query()]
) -> Response:
    """The records the Transactions page's filters show, as a file. Nothing is stored."""
    made = export.make(session, user_id=user_id, query=query)
    logger.info("records.exported", extra={"stage": query.format, "count": made.count})
    return Response(
        content=made.data,
        media_type=made.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{made.filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
