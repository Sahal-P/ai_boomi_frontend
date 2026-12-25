"""Tells the owner when FinBoy stops working (docs/safety-net-round/contract.md).

`python -m finboy.services.watch` runs every 10 minutes (deploy/finboy-watch.timer) and checks
whether messages get replies, how long the WhatsApp token lasts, whether the 8 pm job ran, whether
last night's backup left the server and how many places are left. Which provider heard voice notes
and read entries is noted as messages come in (`saw`). Each result is a row in `watch_checks`,
which admin System shows. A new problem is emailed to WARNING_EMAIL at once, a lasting one once a
day, and its end once. Emails, rows and logs carry counts, times and fixed words only: never a name,
number, message, amount or token.
"""

import json
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx
from pydantic import BaseModel, ValidationError
from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from finboy.core.clock import IST
from finboy.core.config import Settings
from finboy.core.logging import configure_logging
from finboy.db.models.watch import WatchCheck
from finboy.db.models.whatsapp import WhatsAppEveningSend, WhatsAppReceipt
from finboy.db.session import build_engine
from finboy.services.accounts import households
from finboy.services.outbound_email import resend, templates
from finboy.services.standby import Job, Outcome, Seen
from finboy.services.whatsapp.config import ChannelUnavailable, channel_config

logger = logging.getLogger(__name__)

State = Literal["ok", "soon", "urgent", "failing"]
Name = Literal["replies", "token", "evening", "fund", "backup", "voice", "entries", "places"]

IN_A_ROW = 2  # one unanswered message may be a hiccup
LOOK_BACK = 50  # the newest messages and sends read to count them
STUCK = timedelta(minutes=10)
# Endings of a message that got no reply. Any other error code, like `amount_unclear`, is an answer.
UNANSWERED = ("provider_unavailable", "processing_failed")
TOKEN_EVERY = timedelta(hours=6)
SOON, URGENT = timedelta(days=14), timedelta(days=3)
EVENING, GRACE, EARLY = time(20), timedelta(minutes=75), timedelta(minutes=5)
COPY_EVERY = timedelta(hours=26)
FUND_EVERY = timedelta(hours=3)  # the Home Fund's job runs every hour
AGAIN = timedelta(hours=24)
FEW_PLACES = 50


@dataclass(frozen=True)
class Finding:
    state: State
    since: datetime | None = None  # when the problem began, if known
    last_ok_at: datetime | None = None
    expires_at: datetime | None = None
    failures: int | None = None


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def replies(session: Session, now: datetime) -> Finding:
    """Failing once the two newest messages, replies or evening sends, got nowhere. There is no
    time limit: nobody may write for days, and it isn't over until something gets through."""
    received = session.execute(
        select(WhatsAppReceipt.received_at, WhatsAppReceipt.state, WhatsAppReceipt.error_code)
        .where(
            or_(
                WhatsAppReceipt.state.in_(("completed", "failed", "interrupted")),
                and_(
                    WhatsAppReceipt.state.in_(("admitted", "processing")),
                    WhatsAppReceipt.received_at < now - STUCK,
                ),
            )
        )
        .order_by(WhatsAppReceipt.received_at.desc())
        .limit(LOOK_BACK)
    ).all()
    sends = session.execute(
        select(WhatsAppEveningSend.created_at, WhatsAppEveningSend.state)
        .where(WhatsAppEveningSend.state.in_(("sent", "failed")))
        .order_by(WhatsAppEveningSend.created_at.desc())
        .limit(LOOK_BACK)
    ).all()
    tried = [
        (_aware(at), state == "completed" or (state == "failed" and code not in UNANSWERED))
        for at, state, code in received
    ]
    tried += [(_aware(at), state == "sent") for at, state in sends]
    tried.sort(reverse=True)
    lost = next((n for n, (_, ok) in enumerate(tried) if ok), len(tried))
    last_ok = tried[lost][0] if lost < len(tried) else None
    if lost < IN_A_ROW:
        return Finding("ok", last_ok_at=last_ok)
    return Finding("failing", since=tried[lost - 1][0], last_ok_at=last_ok, failures=lost)


class _TokenFacts(BaseModel):
    is_valid: bool
    expires_at: int = 0


class _TokenReply(BaseModel):
    data: _TokenFacts


def token(
    settings: Settings, now: datetime, *, transport: httpx.BaseTransport | None = None
) -> Finding | None:
    """What Meta says about the WhatsApp token, or None when Meta can't be asked right now."""
    config = channel_config(settings)
    url = f"https://graph.facebook.com/{config.version}/debug_token"
    app = f"{settings.whatsapp_app_id}|{config.app_secret}"
    try:
        with httpx.Client(
            timeout=15, follow_redirects=False, trust_env=False, transport=transport
        ) as client:
            response = client.get(
                url, params={"input_token": config.access_token, "access_token": app}
            )
        if response.status_code != 200:
            return None
        facts = _TokenReply.model_validate_json(response.content).data
    except httpx.HTTPError, ValidationError:
        return None
    ends = datetime.fromtimestamp(facts.expires_at, UTC) if facts.expires_at else None
    if not facts.is_valid or (ends is not None and ends <= now):
        return Finding("failing", since=ends if ends and ends <= now else None, expires_at=ends)
    if ends is None or ends - now > SOON:
        return Finding("ok", expires_at=ends)
    return Finding("urgent" if ends - now <= URGENT else "soon", expires_at=ends)


def evening(row: WatchCheck | None, now: datetime) -> Finding:
    """Whether the 8 pm job ran when it was last due. It marks its own runs (`beat`); before the
    first one, the count starts from this job's first look."""
    local = now.astimezone(IST)
    due = datetime.combine(local.date(), EVENING, IST)
    if local < due + GRACE:
        due -= timedelta(days=1)
    ran = _aware(row.last_ok_at) if row and row.last_ok_at else None
    from_when = ran or (_aware(row.since) if row else now)
    late = from_when < due - EARLY
    return Finding("failing" if late else "ok", since=due if late else None, last_ok_at=ran)


def fund(row: WatchCheck | None, now: datetime) -> Finding:
    """Whether the Home Fund's hourly job still runs. It marks its own runs, like the 8 pm one."""
    ran = _aware(row.last_ok_at) if row and row.last_ok_at else None
    from_when = ran or (_aware(row.since) if row else now)
    late = now - from_when > FUND_EVERY
    return Finding("failing" if late else "ok", since=from_when if late else None, last_ok_at=ran)


def backup(row: WatchCheck, now: datetime) -> Finding:
    """Whether a copy left the server in the last day. The row exists from the first copy on."""
    made = _aware(row.last_ok_at) if row.last_ok_at else _aware(row.since)
    late = now - made > COPY_EVERY
    return Finding(
        "failing" if late else "ok", since=made + COPY_EVERY if late else None, last_ok_at=made
    )


def places(session: Session, settings: Settings) -> Finding:
    """Few places left is told once, and a full list once more (SCRUM-91)."""
    left = households.places_left(session, settings)
    return Finding("urgent" if left == 0 else "soon" if left <= FEW_PLACES else "ok")


NOTE_EVERY = timedelta(minutes=10)
_noted: dict[Job, tuple[Outcome, datetime]] = {}
_worked: dict[Job, datetime] = {}  # exact, for the email; the row is up to 10 minutes behind


def note(factory: sessionmaker[Session], found: Seen, now: datetime) -> None:
    """After a message: keep which provider did what. Ordinary answers are written once in ten
    minutes at most. Never raises: the message itself is already answered."""
    for job, outcome in list(found.items()):
        last, at = _noted.get(job, (None, now))
        if outcome == "first":
            _worked[job] = now
            if last == "first" and now - at < NOTE_EVERY:
                continue
        try:
            with factory() as session:
                saw(session, job, outcome, now, worked=_worked.get(job))
            _noted[job] = (outcome, now)
        except Exception:
            logger.error("watch.note_failed", extra={"stage": job, "outcome": "unavailable"})


def saw(
    session: Session, name: Job, outcome: Outcome, now: datetime, *, worked: datetime | None = None
) -> None:
    """Which provider heard a voice note or read an entry (services/standby.py). One failure may be
    a hiccup, so only a second in a row is a problem: "soon" while the backup does the job,
    "failing" when nobody can. It lasts until the first provider answers again."""
    session.execute(
        insert(WatchCheck)
        .values(name=name, state="ok", since=now, checked_at=now)
        .on_conflict_do_nothing(index_elements=[WatchCheck.name])
    )
    row = session.get(WatchCheck, name, with_for_update=True, populate_existing=True)
    assert row is not None
    state: State = row.state  # type: ignore[assignment]
    row.last_ok_at = worked or row.last_ok_at
    if outcome == "first":
        state, row.failures, row.last_ok_at = "ok", None, now
    elif outcome == "resting":
        state = "soon" if state == "failing" else state
    else:
        row.failures = (row.failures or 0) + 1
        if row.failures >= IN_A_ROW:
            state = "soon" if outcome == "backup" else "failing"
    if state != row.state:
        logger.info("watch.changed", extra={"stage": name, "outcome": state})
        row.state, row.since = state, now
    row.checked_at = now
    session.commit()


def beat(session: Session, name: Name, now: datetime) -> None:
    """A job marks that it finished. This job tells the owner when the next mark is missing."""
    row = session.get(WatchCheck, name)
    if row is None:
        row = WatchCheck(name=name, state="ok", since=now, checked_at=now)
        session.add(row)
    row.last_ok_at = now
    session.commit()


def _record(
    session: Session, rows: dict[str, WatchCheck], name: Name, found: Finding, now: datetime
) -> None:
    row = rows.get(name)
    if row is None:
        row = rows[name] = WatchCheck(name=name, state=found.state, since=found.since or now)
        session.add(row)
    elif row.state != found.state:
        logger.info("watch.changed", extra={"stage": name, "outcome": found.state})
        row.state, row.since = found.state, found.since or now
    row.checked_at = now
    row.last_ok_at = found.last_ok_at or row.last_ok_at
    row.expires_at, row.failures = found.expires_at, found.failures


def _due(row: WatchCheck | None, now: datetime) -> bool:
    """A problem the owner hasn't heard of, or a lasting failure not mentioned for a day."""
    if row is None or row.state == "ok":
        return False
    if row.told != row.state:
        return True
    return row.state == "failing" and (row.told_at is None or now - _aware(row.told_at) >= AGAIN)


def tell(
    session: Session,
    settings: Settings,
    rows: dict[str, WatchCheck],
    now: datetime,
    send: Callable[..., None],
) -> int:
    """Emails what is new. An email Resend doesn't take is tried again on the next run."""
    if not settings.warning_email or not settings.resend_api_key:
        return 0
    refused, lost = rows.get("token"), rows.get("replies")
    # An expired token and the replies it stops are one problem: the second email names the first.
    together = (
        refused is not None
        and refused.state == "failing"
        and _due(refused, now)
        and _due(lost, now)
    )
    sent = 0
    for name in ("token", "replies", "voice", "entries", "evening", "fund", "backup", "places"):
        row = rows.get(name)
        if row is None:
            continue
        over = row.state == "ok" and row.told is not None
        if not over and not _due(row, now):
            continue
        if not (together and name == "token"):
            left = households.places_left(session, settings) if name == "places" else None
            message = (
                templates.watch_over(row, left=left)
                if over
                else _message(settings, rows, row, now, left=left)
            )
            try:
                send(settings, settings.warning_email, message, uuid4())
            except resend.EmailUnavailable, ValueError:
                logger.warning("watch.email_failed", extra={"stage": name})
                session.rollback()
                return sent
            logger.info("watch.emailed", extra={"stage": name, "outcome": row.state})
            sent += 1
        row.told, row.told_at = (None if over else row.state), now
        if not (together and name == "token"):
            session.commit()
    return sent


def _message(
    settings: Settings,
    rows: dict[str, WatchCheck],
    row: WatchCheck,
    now: datetime,
    *,
    left: int | None = None,
) -> templates.Message:
    refused = rows.get("token")
    origin = str(settings.web_app_url).rstrip("/") if settings.web_app_url else None
    return templates.watch_problem(
        row,
        token_refused=refused is not None and refused.state == "failing",
        link=f"{origin}/admin/system" if origin else None,
        now=now,
        left=left,
    )


def run(
    session: Session,
    settings: Settings,
    now: datetime,
    *,
    ask: Callable[[Settings, datetime], Finding | None] = token,
    send: Callable[..., None] = resend.send,
) -> dict[str, str]:
    """One look at everything. Returns each check's state."""
    rows = {row.name: row for row in session.scalars(select(WatchCheck))}
    evenings = settings.whatsapp_enabled and settings.evening_checkin_enabled
    funds = settings.whatsapp_enabled and settings.home_fund_enabled
    for name, on in (
        ("replies", settings.whatsapp_enabled),
        ("token", settings.whatsapp_enabled),
        ("evening", evenings),
        ("fund", funds),
        ("voice", settings.whatsapp_enabled),
        ("entries", settings.whatsapp_enabled),
        ("places", settings.signup_enabled),
    ):
        # What is switched off isn't watched, and starts afresh when it is switched on again.
        if not on and name in rows:
            session.delete(rows.pop(name))
    session.commit()
    found: dict[Name, Finding] = {}
    if settings.whatsapp_enabled:
        found["replies"] = replies(session, now)
        seen = rows.get("token")
        if (
            seen is None
            or "failing" in (seen.state, found["replies"].state)
            or now - _aware(seen.checked_at) >= TOKEN_EVERY
        ):
            session.rollback()  # hold no connection while Meta answers
            try:
                answer = ask(settings, now)
            except ChannelUnavailable:
                answer = None
            if answer is not None:
                found["token"] = answer
    if evenings:
        found["evening"] = evening(rows.get("evening"), now)
    if funds:
        found["fund"] = fund(rows.get("fund"), now)
    if "backup" in rows:
        found["backup"] = backup(rows["backup"], now)
    if settings.signup_enabled:
        found["places"] = places(session, settings)
    for name, finding in found.items():
        _record(session, rows, name, finding, now)
    session.commit()
    tell(session, settings, rows, now, send)
    return {name: row.state for name, row in sorted(rows.items())}


def database_down(
    settings: Settings, marker: Path, now: datetime, send: Callable[..., None] = resend.send
) -> None:
    """The checks live in the database, so its own outage is noted in a file beside them."""
    if not settings.warning_email or not settings.resend_api_key:
        return
    try:
        told = datetime.fromtimestamp(marker.stat().st_mtime, UTC)
    except FileNotFoundError:
        told = None
    if told is not None and now - told < AGAIN:
        return
    try:
        send(settings, settings.warning_email, templates.DATABASE_DOWN, uuid4())
    except resend.EmailUnavailable, ValueError:
        logger.warning("watch.email_failed", extra={"stage": "database"})
        return
    marker.touch()
    os.utime(marker, (now.timestamp(), now.timestamp()))


def main() -> int:
    settings = Settings()
    configure_logging(settings.log_level)
    marker = Path(os.environ.get("FINBOY_STATE_DIR", "/var/lib/finboy")) / "watch-database-down"
    now, engine = datetime.now(UTC), build_engine(settings)
    try:
        with sessionmaker(engine, expire_on_commit=False)() as session:
            states = run(session, settings, now)
    except OperationalError:
        logger.error("watch.database_unavailable")
        database_down(settings, marker, now)
        return 1
    finally:
        engine.dispose()
    marker.unlink(missing_ok=True)
    print(json.dumps(states, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
