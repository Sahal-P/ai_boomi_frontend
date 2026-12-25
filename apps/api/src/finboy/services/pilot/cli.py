"""Operator CLI for the village pilot. Prints IDs and counts only, never household content.

uv run --package finboy-api python -m finboy.services.pilot.cli enroll
uv run --package finboy-api python -m finboy.services.pilot.cli owner on|off
uv run --package finboy-api python -m finboy.services.pilot.cli erase <household-uuid> --confirm
uv run --package finboy-api python -m finboy.services.pilot.cli remind
uv run --package finboy-api python -m finboy.services.pilot.cli checkin
uv run --package finboy-api python -m finboy.services.pilot.cli coach
uv run --package finboy-api python -m finboy.services.pilot.cli evening
uv run --package finboy-api python -m finboy.services.pilot.cli fund
uv run --package finboy-api python -m finboy.services.pilot.cli report [--weeks 4]
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import sessionmaker

from finboy.core.clock import today_ist
from finboy.core.config import Settings
from finboy.db.session import build_engine
from finboy.services import watch
from finboy.services.imports.locking import import_lock
from finboy.services.mail.security import MailError
from finboy.services.pilot import households, report
from finboy.services.whatsapp import checkin, coach, evening, fund_notices, reminders
from finboy.services.whatsapp.config import ChannelUnavailable, channel_config
from finboy.services.whatsapp.meta import MetaClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="finboy-pilot",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("enroll", help="create the next pilot household")
    owner = commands.add_parser("owner", help="switch the owner's dogfood pilot flows on or off")
    owner.add_argument("state", choices=["on", "off"])
    erase = commands.add_parser("erase", help="erase one pilot household on request")
    erase.add_argument("household", type=UUID)
    erase.add_argument("--confirm", action="store_true", help="required: erasure is permanent")
    commands.add_parser("remind", help="send due reminder templates (timer; 08:00-20:00 IST)")
    commands.add_parser(
        "checkin", help="send opted-in monthly check-ins (timer; 1st-3rd, 08:00-20:00 IST)"
    )
    commands.add_parser(
        "coach", help="send opted-in coach nudges, one a day at most (timer; 08:00-20:00 IST)"
    )
    commands.add_parser(
        "evening",
        help="send opted-in evening check-ins, one a day at most (timer; 19:00-21:00 IST)",
    )
    commands.add_parser(
        "fund",
        help="tell people who pay for a Home Fund when it runs low, and once a week (timer; "
        "their own evening, one a day at most)",
    )
    weekly = commands.add_parser("report", help="weekly counts per pilot household (no content)")
    weekly.add_argument("--weeks", type=int, choices=range(1, 13), default=4, metavar="1-12")
    args = parser.parse_args(argv)

    settings = Settings()
    engine = build_engine(settings)
    factory = sessionmaker(engine, expire_on_commit=False)
    try:
        if args.command == "enroll":
            with factory() as session:
                user = households.enroll(session)
            print(f"{user.display_name}: {user.id}")
            print(
                "Add the household's number privately to WHATSAPP_SENDER_ALLOWLIST_JSON with this "
                "ID, register it as a Meta test recipient, then restart FinBoy."
            )
        elif args.command == "owner":
            with factory() as session:
                households.set_owner_pilot(session, enabled=args.state == "on")
            print(f"Owner pilot flows: {args.state}")
        elif args.command == "remind":
            return _remind(settings, factory, job="remind")
        elif args.command == "checkin":
            return _remind(settings, factory, job="checkin")
        elif args.command == "coach":
            if not settings.coach_active:
                # A rollback switch, not an error: the timer may stay installed meanwhile.
                print("Nudges: off (COACH_ENABLED and ADVISOR_ENABLED are both needed).")
                return 0
            return _remind(settings, factory, job="coach")
        elif args.command == "evening":
            if not settings.evening_checkin_enabled:
                print("Evening check-ins: off (EVENING_CHECKIN_ENABLED).")
                return 0
            return _remind(settings, factory, job="evening")
        elif args.command == "fund":
            if not settings.home_fund_enabled:
                print("Home Fund messages: off (HOME_FUND_ENABLED).")
                return 0
            return _remind(settings, factory, job="fund")
        elif args.command == "report":
            with factory() as session:
                rows = report.weekly(session, today=today_ist(), weeks=args.weeks)
            for row in rows:
                print(json.dumps(row, sort_keys=True))
        else:
            if not args.confirm:
                print("Refused: add --confirm to erase this household permanently.")
                return 2
            with import_lock(engine, args.household), factory() as session:
                counts = households.erase(session, args.household, settings)
            print("Erased:", ", ".join(f"{name} {count}" for name, count in counts.items()))
    except households.PilotError as error:
        print(f"Refused: {error.code}")
        return 2
    except MailError:
        print("Refused: an import is running for this household; try again in a minute.")
        return 2
    finally:
        engine.dispose()
    return 0


def _remind(settings: Settings, factory: sessionmaker, *, job: str) -> int:
    try:
        config = channel_config(settings)
    except ChannelUnavailable:
        print("Refused: WhatsApp is not configured.")
        return 2
    client = MetaClient(config)
    try:
        send = {
            "remind": reminders.send_reminders,
            "checkin": checkin.send_checkins,
            "coach": coach.send_nudges,
            "evening": evening.send_evenings,
            "fund": fund_notices.send_due,
        }[job]
        now = datetime.now(UTC)
        counts = send(factory, settings, config, client, now)
    finally:
        client.close()
    if job in {"evening", "fund"}:
        with factory() as session:
            watch.beat(session, "evening" if job == "evening" else "fund", now)
    label = {
        "remind": "Reminders",
        "checkin": "Check-ins",
        "coach": "Nudges",
        "evening": "Evening check-ins",
        "fund": "Home Fund messages",
    }[job]
    print(f"{label}:", ", ".join(f"{name} {count}" for name, count in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
