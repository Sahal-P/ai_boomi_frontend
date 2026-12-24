#!/bin/sh
# Makes the key that opens FinBoy's backups outside the server, once:
#
#   sh deploy/make-backup-key.sh
#
# You choose a passphrase. The key stays on this computer; the server gets only its public half,
# which can lock a copy but not open one. Keep the key file and the passphrase in your password
# manager: without both, no copy can ever be opened.
set -eu
umask 077
folder="${FINBOY_KEY_DIR:-$HOME/.config/finboy}"
server="${FINBOY_SERVER:-voxpay}"
if [ -e "$folder/backup-key.pem" ]; then
  echo "There is already a key at $folder/backup-key.pem. Nothing changed."
  exit 1
fi
mkdir -p "$folder"
echo "Choose a passphrase for the backup key. It stays hidden while you type."
openssl req -x509 -newkey rsa:4096 -sha256 -days 3650 -subj "/CN=FinBoy backup" \
  -keyout "$folder/backup-key.new" -out "$folder/backup-cert.pem" 2>"$folder/backup-key.log" || {
  rm -f "$folder/backup-key.new" "$folder/backup-key.log"
  echo "No key was made. The passphrase needs at least 4 characters, typed the same twice."
  exit 1
}
rm -f "$folder/backup-key.log"
mv "$folder/backup-key.new" "$folder/backup-key.pem"
ssh "$server" 'install -m 644 /dev/stdin /etc/finboy/backup-cert.pem' < "$folder/backup-cert.pem"
echo "Done. The server can now lock copies that only you can open."
echo "Now save $folder/backup-key.pem and your passphrase in your password manager."
