"""The nightly backup and its encrypted copy outside the server (docs/safety-net-round/contract.md).
The real deploy scripts run with stand-ins for PostgreSQL, systemd, ssh and the storage, and with
real encryption."""

import hashlib
import io
import os
import re
import stat
import subprocess
import tarfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from finboy.services import backup_copy, watch
from finboy.services.conversations import r2

DEPLOY = Path(__file__).resolve().parents[4] / "deploy"
DUMP = b"PGDMP" + bytes(range(256)) * 200
SETTINGS = b"WHATSAPP_ACCESS_TOKEN=synthetic-token\nTOKEN_ENCRYPTION_KEY=synthetic-key\n"
STAMP = "20261224T021303Z"

RUNUSER = '#!/bin/sh\n[ -z "${DUMP_FAILS:-}" ] || exit 1\ncat "$FAKE/dump"\n'
PG_RESTORE = '#!/bin/sh\nfor last; do :; done\nhead -c 5 "$last" | grep -q PGDMP\n'
# Runs what would run as finboy: keeps the piped copy, or fails as the uploader would.
SYSTEMD_RUN = """#!/bin/sh
echo "$@" >> "$FAKE/asked"
[ -z "${UPLOAD_FAILS:-}" ] || exit 1
cat > "$FAKE/uploaded"
"""


def make_key(folder: Path, name: str) -> tuple[Path, Path]:
    key, cert = folder / f"{name}.pem", folder / f"{name}-cert.pem"
    command = ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=test"]
    subprocess.run([*command, "-keyout", key, "-out", cert], check=True, capture_output=True)
    return key, cert


@pytest.fixture
def server(tmp_path: Path) -> SimpleNamespace:
    tools, fake = tmp_path / "bin", tmp_path / "fake"
    tools.mkdir()
    fake.mkdir()
    for name, body in (
        ("runuser", RUNUSER),
        ("pg_restore", PG_RESTORE),
        ("systemd-run", SYSTEMD_RUN),
    ):
        (tools / name).write_text(body)
        (tools / name).chmod(0o755)
    (fake / "dump").write_bytes(DUMP)
    (tmp_path / "production.env").write_bytes(SETTINGS)
    key, cert = make_key(tmp_path, "owner")

    def run(**env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(DEPLOY / "finboy-backup.sh")],
            capture_output=True,
            text=True,
            env={
                "PATH": f"{tools}:{os.environ['PATH']}",
                "FAKE": str(fake),
                "FINBOY_BACKUP_DIR": str(tmp_path / "backups"),
                "FINBOY_SETTINGS": str(tmp_path / "production.env"),
                "FINBOY_BACKUP_KEY": str(cert),
                "FINBOY_APP": "/opt/finboy/current",
                "COPYFILE_DISABLE": "1",  # macOS tar would add its own files; the server's doesn't
                **env,
            },
        )

    return SimpleNamespace(
        run=run, key=key, cert=cert, fake=fake, backups=tmp_path / "backups", root=tmp_path
    )


def opened(copy: Path, key: Path) -> dict[str, bytes] | None:
    done = subprocess.run(
        ["openssl", "cms", "-decrypt", "-inform", "DER", "-binary", "-inkey", key, "-in", copy],
        capture_output=True,
    )
    if done.returncode != 0:
        return None
    try:
        with tarfile.open(fileobj=io.BytesIO(done.stdout)) as tar:
            return {item.name: tar.extractfile(item).read() for item in tar}  # type: ignore[union-attr]
    except tarfile.TarError:
        return None


def test_the_copy_holds_the_database_and_settings_for_the_owners_key_only(server) -> None:
    done = server.run()
    assert done.returncode == 0, done.stderr
    (dump,) = server.backups.glob("*.dump")
    assert dump.read_bytes() == DUMP and stat.S_IMODE(dump.stat().st_mode) == 0o600
    copy = server.fake / "uploaded"
    assert opened(copy, server.key) == {"finboy.dump": DUMP, "production.env": SETTINGS}
    other, _ = make_key(server.root, "other")
    assert opened(copy, other) is None
    sent = copy.read_bytes()
    assert b"PGDMP" not in sent and b"synthetic-token" not in sent
    asked = (server.fake / "asked").read_text()
    assert f"backup_copy upload {dump.stem}" in asked and "User=finboy" in asked
    # Nothing readable is left beside the dump, and the uploader takes it for a copy.
    assert sorted(path.name for path in server.backups.iterdir()) == [dump.name]
    assert backup_copy.ENVELOPED in sent[:32]


def test_without_a_key_the_backup_stays_on_the_server(server) -> None:
    done = server.run(FINBOY_BACKUP_KEY=str(server.root / "missing.pem"))
    assert done.returncode == 0 and "No copy outside the server" in done.stdout
    assert len(list(server.backups.glob("*.dump"))) == 1 and not (server.fake / "asked").exists()


def test_a_failed_upload_fails_the_job_but_keeps_the_dump(server) -> None:
    assert server.run(UPLOAD_FAILS="1").returncode != 0
    assert [path.suffix for path in server.backups.iterdir()] == [".dump"]


def test_a_failed_dump_is_never_kept_or_copied(server) -> None:
    assert server.run(DUMP_FAILS="1").returncode != 0
    (server.fake / "dump").write_bytes(b"not a dump")
    assert server.run().returncode != 0
    assert not list(server.backups.glob("*.dump")) and not (server.fake / "asked").exists()


def test_a_copy_cut_short_by_a_crash_is_cleared_and_old_dumps_go(server) -> None:
    left = server.backups / "copy.Ab12Cd"
    left.mkdir(parents=True)
    (left / "production.env").write_bytes(SETTINGS)
    old = server.backups / "20261201T021303Z.dump"
    old.write_bytes(DUMP)
    week = (datetime.now(UTC) - timedelta(days=8)).timestamp()
    os.utime(old, (week, week))
    assert server.run().returncode == 0
    assert not left.exists() and not old.exists()


@pytest.fixture
def store(monkeypatch) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    monkeypatch.setattr(r2, "put_file", lambda _s, key, data: files.__setitem__(key, data))
    monkeypatch.setattr(
        r2, "listing", lambda _s, prefix: [k for k in files if k.startswith(prefix)]
    )
    monkeypatch.setattr(r2, "delete", lambda _s, key: files.pop(key))
    monkeypatch.setattr(r2, "link", lambda _s, key, seconds: f"https://store.test/{key}?{seconds}")
    return files


ENCRYPTED = b"\x30\x82\x01\x00" + backup_copy.ENVELOPED + b"\x00" * 64


def test_copies_last_seven_days_in_their_own_folder(settings, store) -> None:
    now = datetime(2026, 12, 24, 2, 14, tzinfo=UTC)
    folder = settings.backup_prefix
    store["finboy-conversations/keep.ogg"] = b"voice"
    store[f"{folder}notes.txt"] = b"not a copy"
    for days in (8, 7, 6, 1):
        store[f"{folder}{now - timedelta(days=days, minutes=1):%Y%m%dT%H%M%SZ}.cms"] = ENCRYPTED
    assert backup_copy.upload(settings, STAMP, ENCRYPTED, now) == 2
    kept = sorted(key for key in store if key.startswith(folder) and key.endswith(".cms"))
    assert len(kept) == 3 and kept[-1] == f"{folder}{STAMP}.cms"
    assert {"finboy-conversations/keep.ogg", f"{folder}notes.txt"} <= set(store)
    assert backup_copy.newest(settings) == (STAMP, f"https://store.test/{folder}{STAMP}.cms?300")


@pytest.mark.parametrize(
    ("stamp", "data"),
    [
        (STAMP, DUMP),
        (STAMP, SETTINGS),
        (STAMP, b""),
        ("../escape", ENCRYPTED),
        ("20261224", ENCRYPTED),
    ],
)
def test_only_an_encrypted_copy_with_a_real_time_leaves(settings, store, stamp, data) -> None:
    with pytest.raises(backup_copy.NotACopy):
        backup_copy.upload(settings, stamp, data, datetime.now(UTC))
    assert store == {}


def run_main(monkeypatch, settings, factory, *args: str, data: bytes = ENCRYPTED) -> int:
    monkeypatch.setattr(backup_copy, "Settings", lambda: settings)
    monkeypatch.setattr(backup_copy, "build_engine", lambda _s: SimpleNamespace(dispose=int))
    monkeypatch.setattr(backup_copy, "sessionmaker", lambda _engine: factory)
    monkeypatch.setattr("sys.stdin", SimpleNamespace(buffer=io.BytesIO(data)))
    return backup_copy.main(list(args))


def test_only_a_kept_copy_is_marked_for_the_watch_job(settings, store, monkeypatch, capsys) -> None:
    marked: list[str] = []
    monkeypatch.setattr(watch, "beat", lambda _session, name, _now: marked.append(name))

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

    assert run_main(monkeypatch, settings, Session, "link") == 1  # nothing to offer yet
    assert run_main(monkeypatch, settings, Session, "upload", STAMP, data=DUMP) == 1
    assert marked == [] and store == {}

    def refuse(*_args) -> None:
        raise r2.StoreUnavailable

    with monkeypatch.context() as broken:
        broken.setattr(r2, "put_file", refuse)
        assert run_main(broken, settings, Session, "upload", STAMP) == 1
    assert marked == []
    capsys.readouterr()
    assert run_main(monkeypatch, settings, Session, "upload", STAMP) == 0
    assert marked == ["backup"]
    assert f'{{"copied": "{STAMP}", "removed": 0}}' in capsys.readouterr().out


SSH = """#!/bin/sh
case "$2" in
  *backup_copy*) cat "$FAKE/link" ;;
  sha256sum*) cat "$FAKE/sum" ;;
  install*) cat > "$FAKE/installed" ;;
esac
"""


@pytest.fixture
def owner(server) -> SimpleNamespace:
    """The owner's computer: their key, an ssh that reaches the stand-in server, and one copy."""
    assert server.run().returncode == 0
    folder = server.root / "keys"
    folder.mkdir()
    (folder / "backup-key.pem").write_bytes(server.key.read_bytes())
    ssh = server.root / "bin" / "ssh"
    ssh.write_text(SSH)
    ssh.chmod(0o755)
    copy = server.fake / "uploaded"
    (server.fake / "link").write_text(f"{STAMP}\nfile://{copy}\n")
    (server.fake / "sum").write_text(f"{hashlib.sha256(DUMP).hexdigest()}  /x/{STAMP}.dump\n")
    temporary = server.root / "tmp"
    temporary.mkdir()

    def run(script: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(DEPLOY / script)],
            capture_output=True,
            text=True,
            env={
                "PATH": f"{server.root / 'bin'}:{os.environ['PATH']}",
                "FAKE": str(server.fake),
                "FINBOY_KEY_DIR": str(folder),
                "TMPDIR": str(temporary),
            },
        )

    return SimpleNamespace(run=run, folder=folder, fake=server.fake, temporary=temporary)


def test_the_owner_can_check_that_a_copy_opens(owner) -> None:
    done = owner.run("open-backup.sh")
    assert done.returncode == 0, done.stdout + done.stderr
    assert re.search(rf"exactly the one the server saved \({len(DUMP)} bytes\)", done.stdout)
    assert "The production settings are in it too" in done.stdout
    assert "file://" not in done.stdout + done.stderr  # the address stays off the screen
    assert list(owner.temporary.iterdir()) == []  # and nothing stays on this computer


def test_a_wrong_key_or_another_database_is_said_plainly(owner, tmp_path) -> None:
    (owner.fake / "sum").write_text(f"{'0' * 64}  /x/{STAMP}.dump\n")
    done = owner.run("open-backup.sh")
    assert done.returncode == 1 and "not the one the server saved" in done.stdout
    other, _ = make_key(tmp_path, "stranger")
    (owner.folder / "backup-key.pem").write_bytes(other.read_bytes())
    done = owner.run("open-backup.sh")
    assert done.returncode == 1 and "It did not open" in done.stdout
    (owner.folder / "backup-key.pem").unlink()
    done = owner.run("open-backup.sh")
    assert done.returncode == 1 and "Make one with" in done.stdout


def test_a_key_is_never_replaced(owner) -> None:
    before = (owner.folder / "backup-key.pem").read_bytes()
    done = owner.run("make-backup-key.sh")
    assert done.returncode == 1 and "Nothing changed" in done.stdout
    assert (owner.folder / "backup-key.pem").read_bytes() == before
    assert not (owner.fake / "installed").exists()
