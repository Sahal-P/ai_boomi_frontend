#!/bin/sh
# Every night: a dump kept on this server for seven days, then one encrypted copy outside it
# (docs/safety-net-round/contract.md). The copy also holds the production settings, because a
# restored database can't read phone numbers without their keys. It is encrypted to the owner's
# public key, so neither this server nor the storage can open it.
set -eu
umask 077
dir="${FINBOY_BACKUP_DIR:-/var/backups/finboy}"
settings="${FINBOY_SETTINGS:-/etc/finboy/production.env}"
key="${FINBOY_BACKUP_KEY:-/etc/finboy/backup-cert.pem}"
app="${FINBOY_APP:-/opt/finboy/current}"

install -d -m 700 "$dir"
rm -rf "$dir"/copy.??????  # left behind only if the server stopped mid-copy
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
snapshot="$dir/$stamp.dump"
runuser -u postgres -- pg_dump --format=custom --dbname=finboy_prod > "$snapshot.partial"
pg_restore --list "$snapshot.partial" > /dev/null
mv "$snapshot.partial" "$snapshot"
find "$dir" -name '*.dump' -type f -mtime +6 -delete

if [ ! -f "$key" ]; then
  echo "No copy outside the server: there is no key at $key."
  exit 0
fi
work="$(mktemp -d "$dir/copy.XXXXXX")"
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
cp "$snapshot" "$work/finboy.dump"
cp "$settings" "$work/production.env"
tar -C "$work" -cf "$work/copy.tar" finboy.dump production.env
openssl cms -encrypt -binary -stream -aes-256-cbc -outform DER -recip "$key" \
  -keyopt rsa_padding_mode:oaep -keyopt rsa_oaep_md:sha256 \
  -in "$work/copy.tar" -out "$work/copy.cms"
systemd-run --quiet --pipe --wait --collect -p User=finboy -p Group=finboy \
  -p EnvironmentFile="$settings" -p WorkingDirectory="$app" \
  "$app/.venv/bin/python" -m finboy.services.backup_copy upload "$stamp" < "$work/copy.cms"
