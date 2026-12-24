"""One encrypted backup a day outside the server (docs/safety-net-round/contract.md).

deploy/finboy-backup.sh encrypts the nightly dump and the production settings to the owner's public
key and pipes the result here, so nothing readable reaches this process or the storage:

    python -m finboy.services.backup_copy upload 20261224T021303Z < copy.cms
    python -m finboy.services.backup_copy link     # the newest copy, for deploy/open-backup.sh

Copies sit in a folder of their own in the private R2 bucket. A new one removes those older than
seven days, which is how long the privacy policy says backups last.
"""

import argparse
import json
import logging
import re
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import sessionmaker

from finboy.core.config import Settings
from finboy.core.logging import configure_logging
from finboy.db.session import build_engine
from finboy.services import watch
from finboy.services.conversations import r2

logger = logging.getLogger(__name__)

KEEP = timedelta(days=7)
LIMIT = 512 * 1024 * 1024
LINK_SECONDS = 300
STAMP = re.compile(r"[0-9]{8}T[0-9]{6}Z")
# The start of an encrypted message: a DER sequence naming pkcs7-envelopedData.
ENVELOPED = bytes.fromhex("06092a864886f70d010703")


class NotACopy(Exception):
    """The input is not an encrypted copy, so it stays on the server."""


def _made(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)


def _stamps(settings: Settings) -> dict[str, str]:
    """Each copy's time and where it is, oldest first."""
    found = {}
    for key in r2.listing(settings, settings.backup_prefix):
        stamp = key.removeprefix(settings.backup_prefix).removesuffix(".cms")
        if STAMP.fullmatch(stamp):
            found[stamp] = key
    return dict(sorted(found.items()))


def upload(settings: Settings, stamp: str, data: bytes, now: datetime) -> int:
    """Keeps this copy and drops those past their seven days. Returns how many went."""
    if not STAMP.fullmatch(stamp) or len(data) > LIMIT:
        raise NotACopy
    if data[:1] != b"\x30" or ENVELOPED not in data[:32]:
        raise NotACopy  # never a readable dump or settings file, whatever went wrong before this
    r2.put_file(settings, f"{settings.backup_prefix}{stamp}.cms", data)
    old = [key for made, key in _stamps(settings).items() if now - _made(made) > KEEP]
    for key in old:
        r2.delete(settings, key)
    return len(old)


def newest(settings: Settings) -> tuple[str, str] | None:
    """The latest copy's time, and an address that works for five minutes."""
    copies = _stamps(settings)
    if not copies:
        return None
    stamp, key = list(copies.items())[-1]
    return stamp, r2.link(settings, key, LINK_SECONDS)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="finboy-backup-copy")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("upload", help="keep the encrypted copy on stdin").add_argument("stamp")
    commands.add_parser("link", help="print the newest copy's time and a short-lived address")
    args = parser.parse_args(argv)
    settings = Settings()
    configure_logging(settings.log_level)
    try:
        if args.command == "link":
            found = newest(settings)
            if found is None:
                return 1
            print("\n".join(found))
            return 0
        now = datetime.now(UTC)
        removed = upload(settings, args.stamp, sys.stdin.buffer.read(LIMIT + 1), now)
    except (r2.StoreUnavailable, NotACopy) as error:
        logger.error("backup.copy_failed", extra={"error_type": type(error).__name__})
        return 1
    engine = build_engine(settings)
    try:
        with sessionmaker(engine)() as session:
            watch.beat(session, "backup", now)
    finally:
        engine.dispose()
    logger.info("backup.copied", extra={"count": removed})
    print(json.dumps({"copied": args.stamp, "removed": removed}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
