#!/bin/sh
# Checks that the newest backup outside the server opens with your key and holds the whole
# database:
#
#   sh deploy/open-backup.sh
#
# The copy is opened in memory, so nobody's data is written to this computer.
set -eu
umask 077
key="${FINBOY_KEY_DIR:-$HOME/.config/finboy}/backup-key.pem"
server="${FINBOY_SERVER:-voxpay}"
if [ ! -f "$key" ]; then
  echo "There is no key at $key. Make one with: sh deploy/make-backup-key.sh"
  exit 1
fi
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
ssh "$server" 'systemd-run --quiet --pipe --wait --collect -p User=finboy -p Group=finboy \
  -p EnvironmentFile=/etc/finboy/production.env -p WorkingDirectory=/opt/finboy/current \
  /opt/finboy/current/.venv/bin/python -m finboy.services.backup_copy link' > "$work/link" || {
  echo "The server has no copy to offer yet."
  exit 1
}
stamp="$(sed -n 1p "$work/link")"
sed -n '2s/.*/url = "&"/p' "$work/link" > "$work/curl"  # a short-lived address, kept off the screen
curl --fail --silent --show-error --config "$work/curl" --output "$work/copy.cms"
made="$(echo "$stamp" | sed 's/^\(....\)\(..\)\(..\)T\(..\)\(..\).*/\1-\2-\3 at \4:\5 UTC/')"
echo "The newest copy is from $made. Type your passphrase to open it."
openssl cms -decrypt -inform DER -binary -inkey "$key" -in "$work/copy.cms" 2>/dev/null | python3 -I -c '
import hashlib, sys, tarfile
with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as copy:
    for item in copy:
        inside, digest = copy.extractfile(item), hashlib.sha256()
        while part := inside.read(1 << 20):
            digest.update(part)
        print(item.name, digest.hexdigest(), item.size)
' > "$work/found" 2>/dev/null || {
  echo "It did not open. Check the passphrase, and that the key is the one the server has."
  exit 1
}
inside="$(sed -n 's/^finboy\.dump \([0-9a-f]*\) .*/\1/p' "$work/found")"
size="$(sed -n 's/^finboy\.dump [0-9a-f]* \([0-9]*\)$/\1/p' "$work/found")"
kept="$(ssh "$server" "sha256sum /var/backups/finboy/$stamp.dump" | cut -d ' ' -f 1)"
if [ -z "$inside" ] || [ "$inside" != "$kept" ]; then
  echo "It opened, but its database is not the one the server saved that night. Tell Claude."
  exit 1
fi
grep -q '^production\.env ' "$work/found" || { echo "It opened, but the settings are missing."; exit 1; }
echo "It opens, and the database in it is exactly the one the server saved ($size bytes)."
echo "The production settings are in it too. Nothing was kept on this computer."
