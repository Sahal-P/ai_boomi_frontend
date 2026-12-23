"""deploy/finboy-logs.sh against a stand-in journal (SCRUM-41). It needs GNU or BusyBox
date, as on the server and in CI; macOS has its own."""

import gzip
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[4] / "deploy" / "finboy-logs.sh"
DATES = subprocess.run(["date", "-u", "-d", "@0", "+%F"], capture_output=True)
pytestmark = pytest.mark.skipif(DATES.returncode != 0, reason="needs GNU or BusyBox date")
JOURNAL = """#!/bin/sh
[ -z "${JOURNAL_FAILS:-}" ] || exit 1
echo "$@" >> "$JOURNAL_ASKED"
echo 'Starting finboy.service - FinBoy...'
echo '{"timestamp": "synthetic", "event": "whatsapp.processed", "stage": "audio"}'
echo '{"reconciled": 0, "failed": 0}'
"""


def run(tmp_path: Path, **env: str) -> subprocess.CompletedProcess[bytes]:
    tools = tmp_path / "bin"
    tools.mkdir(exist_ok=True)
    stub = tools / "journalctl"
    stub.write_text(JOURNAL)
    stub.chmod(0o755)
    return subprocess.run(
        ["sh", str(SCRIPT)],
        capture_output=True,
        env={
            "PATH": f"{tools}:{os.environ['PATH']}",
            "FINBOY_LOG_DIR": str(tmp_path / "logs"),
            "JOURNAL_ASKED": str(tmp_path / "asked"),
            **env,
        },
    )


def test_each_finished_day_is_kept_once_with_events_only(tmp_path) -> None:
    assert run(tmp_path).returncode == 0
    today = datetime.now(UTC).date()
    days = [f"{today - timedelta(days=back)}.jsonl.gz" for back in range(6, 0, -1)]
    logs = tmp_path / "logs"
    assert sorted(path.name for path in logs.iterdir()) == days
    lines = gzip.decompress((logs / days[-1]).read_bytes()).decode().splitlines()
    assert lines == ['{"timestamp": "synthetic", "event": "whatsapp.processed", "stage": "audio"}']
    assert all((logs / day).stat().st_mode & 0o077 == 0 for day in days)
    asked = (tmp_path / "asked").read_text().splitlines()
    assert len(asked) == 6 and "--unit=finboy*.service" in asked[0]
    assert run(tmp_path).returncode == 0  # a second run copies nothing again
    assert len((tmp_path / "asked").read_text().splitlines()) == 6


def test_files_go_after_ninety_days(tmp_path) -> None:
    logs = tmp_path / "logs"
    logs.mkdir()
    old, recent = logs / "2026-01-01.jsonl.gz", logs / "2026-01-02.jsonl.gz"
    for path, days in ((old, 91), (recent, 80)):
        path.write_bytes(b"")
        at = (datetime.now(UTC) - timedelta(days=days)).timestamp()
        os.utime(path, (at, at))
    assert run(tmp_path).returncode == 0
    assert not old.exists() and recent.exists()


def test_an_unreadable_journal_leaves_no_finished_file(tmp_path) -> None:
    assert run(tmp_path, JOURNAL_FAILS="1").returncode != 0
    assert not list((tmp_path / "logs").glob("*.jsonl.gz"))
