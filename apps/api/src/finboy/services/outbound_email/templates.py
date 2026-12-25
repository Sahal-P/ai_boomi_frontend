"""Email content passed to the Resend transport."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from html import escape
from typing import Protocol

from finboy.core.clock import IST


@dataclass(frozen=True)
class Message:
    subject: str
    text: str = field(repr=False)
    html: str = field(repr=False)


FEEDBACK_KINDS = {"problem": "a problem", "idea": "an idea", "other": "feedback"}


def feedback_received(*, kind: str, link: str | None, screenshot: bool) -> Message:
    """The owner's note about a new report: its type and where to read it, never its words, so
    what a household wrote stays in FinBoy (docs/feedback-round/contract.md)."""
    what = FEEDBACK_KINDS.get(kind, "feedback")
    extra = " It has a screenshot." if screenshot else ""
    where = f"Read it in the admin panel: {link}" if link else "Read it in the admin panel."
    text = f"A household sent {what} from the FinBoy app.{extra}\n\n{where}\n"
    anchor = f'<a href="{link}">Open it in the admin panel</a>' if link else "the admin panel"
    html = f"<p>A household sent {what} from the FinBoy app.{extra}</p><p>Read it in {anchor}.</p>"
    return Message(subject=f"FinBoy feedback: {what}", text=text, html=html)


class Watched(Protocol):
    """The parts of a `watch_checks` row its emails use."""

    name: str
    state: str
    since: datetime
    last_ok_at: datetime | None
    expires_at: datetime | None
    failures: int | None


NEW_TOKEN = (
    "Make a new token in Meta's Business settings and install it with "
    'deploy/renew-whatsapp-token.sh. The steps are under "WhatsApp token" in docs/production.md.'
)


def _local(moment: datetime) -> datetime:
    return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).astimezone(IST)


def _day(moment: datetime) -> str:
    local = _local(moment)
    return f"{local.day} {local:%B}"


def _at(moment: datetime) -> str:
    local = _local(moment)
    half = "am" if local.hour < 12 else "pm"
    return f"{local.hour % 12 or 12}:{local:%M} {half} on {_day(moment)}"


def _plain(subject: str, *lines: str, link: str | None = None) -> Message:
    text = "\n\n".join(lines) + (f"\n\nAdmin System: {link}" if link else "") + "\n"
    html = "".join(f"<p>{escape(line)}</p>" for line in lines)
    if link:
        html += f'<p><a href="{escape(link)}">Open admin System</a></p>'
    return Message(subject=subject, text=text, html=html)


JOBS = {
    "voice": ("hear voice notes", "Voice notes"),
    "entries": ("read entries", "Entries"),
}


def _job_problem(row: Watched, link: str | None) -> Message:
    """One provider down, with OpenAI doing its job, or nobody doing it."""
    job, things = JOBS[row.name]
    last = f" It last worked at {_at(row.last_ok_at)}." if row.last_ok_at else ""
    if row.state == "failing":
        return _plain(
            f"FinBoy can't {job}",
            f"Neither the usual provider nor OpenAI has answered since {_at(row.since)}. "
            "People are told it isn't working and asked to try again or type.",
            "Look at both providers' status pages and at the credit left on both accounts.",
            link=link,
        )
    return _plain(
        f"{things} have moved to the backup",
        f"The usual provider isn't answering, so OpenAI has taken over.{last} Nothing is lost.",
        "Look at the provider's status page and at the credit left on the account. FinBoy tries it "
        "again by itself, and you'll hear when it's back.",
        link=link,
    )


def watch_problem(
    row: Watched,
    *,
    token_refused: bool,
    link: str | None,
    now: datetime,
    left: int | None = None,
) -> Message:
    """The owner's warning (docs/safety-net-round/contract.md): what stopped, since when and what
    to do. Counts and times only, never who was affected."""
    if row.name == "replies":
        cause = (
            f"Meta refuses the WhatsApp token, so nothing can be sent. {NEW_TOKEN}"
            if token_refused
            else "The WhatsApp token isn't the cause, as far as Meta says. Admin System shows "
            "which parts of FinBoy still work."
        )
        return _plain(
            "FinBoy isn't answering on WhatsApp",
            f"The last {row.failures} messages got no reply, since {_at(row.since)}.",
            cause,
            "Once it's fixed, send FinBoy a message. This warning ends when a reply gets through.",
            link=link,
        )
    if row.name in JOBS:
        return _job_problem(row, link)
    if row.name == "places":
        full = row.state == "urgent"
        return _plain(
            "FinBoy is full" if full else f"FinBoy has {left} places left",
            "New people are told so and put on the waiting list."
            if full
            else "When they are gone, new people go on the waiting list.",
            "To make room, raise SIGNUP_LIMIT in the server's settings and restart finboy.service.",
            link=link,
        )
    if row.name == "token" and row.state == "failing":
        return _plain(
            "FinBoy's WhatsApp token has stopped working",
            "Meta refuses it, so FinBoy can't send anything on WhatsApp.",
            NEW_TOKEN,
            link=link,
        )
    if row.name == "token" and row.expires_at is not None:
        left = max((_local(row.expires_at).date() - _local(now).date()).days, 0)
        days = "today" if left == 0 else "tomorrow" if left == 1 else f"in {left} days"
        return _plain(
            f"FinBoy's WhatsApp token expires {days}",
            f"It ends at {_at(row.expires_at)}. After that, FinBoy can't send anything on "
            "WhatsApp until there is a new one.",
            NEW_TOKEN,
            link=link,
        )
    last = f" The last one was at {_at(row.last_ok_at)}." if row.last_ok_at else ""
    if row.name == "evening":
        return _plain(
            "FinBoy's 8 pm job didn't run",
            f"It was due at {_at(row.since)}, so nobody got an evening message.{last}",
            "On the server, look at finboy-evening.timer and finboy-evening.service.",
            link=link,
        )
    if row.name == "fund":
        return _plain(
            "FinBoy's Home Fund job isn't running",
            f"It should run every hour. Nobody hears that their Home Fund is low.{last}",
            "On the server, look at finboy-fund.timer and finboy-fund.service.",
            link=link,
        )
    return _plain(
        "FinBoy's backup didn't leave the server",
        f"There has been no new copy outside the server for over a day.{last}",
        "On the server, look at finboy-backup.service.",
        link=link,
    )


def watch_over(row: Watched, *, left: int | None = None) -> Message:
    if row.name == "places":
        return _plain("FinBoy has room again", f"There are {left} places left.")
    if row.name == "token":
        until = f"It lasts until {_day(row.expires_at)}." if row.expires_at else "It has no end."
        return _plain("FinBoy's WhatsApp token is fine again", until)
    subject = {
        "replies": "FinBoy is answering on WhatsApp again",
        "evening": "FinBoy's 8 pm job is running again",
        "fund": "FinBoy's Home Fund job is running again",
        "backup": "FinBoy's backup is leaving the server again",
        "voice": "Voice notes are back with the usual provider",
        "entries": "Entries are back with the usual provider",
    }[row.name]
    when = f"The last one worked at {_at(row.last_ok_at)}." if row.last_ok_at else "It works again."
    return _plain(subject, when)


DATABASE_DOWN = _plain(
    "FinBoy's database can't be reached",
    "FinBoy can't answer anyone or save anything until it is back.",
    "On the server, look at postgresql.service.",
)
