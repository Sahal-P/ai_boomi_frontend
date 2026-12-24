# Put a new WhatsApp token into FinBoy's production settings.
#
# Run it from the repository on your computer:
#   ssh -t voxpay "$(cat deploy/renew-whatsapp-token.sh)"
#
# You paste the token at a hidden prompt. It is never shown, logged or put in a command line.
# Meta checks it first: if anything is wrong, nothing changes. A token that would expire within
# 50 days is first exchanged for Meta's 60-day one. Only finboy.service restarts.
set -euo pipefail
ENV=/etc/finboy/production.env; CUR=/opt/finboy/current
printf 'Paste the new WhatsApp token (it stays hidden), then press Return: '
IFS= read -rs TOKEN </dev/tty; echo
CHECK=$(cat <<'PY'
import logging, re, sys
from datetime import UTC, datetime
import httpx
from finboy.core.config import Settings
logging.disable(logging.CRITICAL)
s = Settings()
base = f"https://graph.facebook.com/{s.whatsapp_graph_api_version}"
app, secret = str(s.whatsapp_app_id), s.whatsapp_app_secret.get_secret_value()
def stop(why):
    print(why + " Nothing changed.", file=sys.stderr); sys.exit(1)
def get(path, **params):
    try:
        return httpx.get(f"{base}/{path}", params=params, timeout=20)
    except httpx.HTTPError:
        stop("Couldn't reach Meta.")
def about(token):
    return get("debug_token", input_token=token, access_token=f"{app}|{secret}").json().get("data", {})
token = re.sub(r"\x1b\[20[01]~", "", sys.stdin.read()).strip()
if len(token) < 50 or not token.isalnum():
    stop("That doesn't look like a WhatsApp token.")
found = about(token)
if not found.get("is_valid"):
    stop("Meta says this token isn't valid.")
if str(found.get("app_id")) != app:
    stop("This token belongs to another Meta app, not FinBoy's.")
missing = {"whatsapp_business_messaging", "whatsapp_business_management"} - set(found.get("scopes", []))
if missing:
    stop("This token lacks: " + ", ".join(sorted(missing)) + ".")
ends = found.get("expires_at") or 0
if ends and ends - datetime.now(UTC).timestamp() < 50 * 86400:
    longer = get("oauth/access_token", grant_type="fb_exchange_token", client_id=app, client_secret=secret, fb_exchange_token=token).json().get("access_token")
    if longer:
        token, found = longer, about(longer)
        ends = found.get("expires_at") or 0
    if ends and ends - datetime.now(UTC).timestamp() < 7 * 86400:
        stop("This token runs out within a week, and Meta would not extend it.")
phone = httpx.get(f"{base}/{s.whatsapp_phone_number_id.get_secret_value()}", params={"fields": "id"}, headers={"Authorization": "Bearer " + token}, timeout=20)
if phone.status_code != 200:
    stop("This token can't use FinBoy's WhatsApp number.")
print("Token accepted. It " + (f"expires on {datetime.fromtimestamp(ends, UTC):%d %B %Y}." if ends else "never expires."), file=sys.stderr)
print(token, end="")
PY
)
NEW=$(printf '%s' "$TOKEN" | systemd-run --quiet --pipe --wait --collect -p User=finboy -p Group=finboy -p EnvironmentFile=$ENV -p WorkingDirectory=$CUR $CUR/.venv/bin/python -I -c "$CHECK")
unset TOKEN
printf '%s' "$NEW" | python3 -I -c '
import os, re, sys
path = sys.argv[1]
new = sys.stdin.read()
with open(path) as f:
    text = f.read()
text, count = re.subn(r"(?m)^WHATSAPP_ACCESS_TOKEN=.*$", lambda _: "WHATSAPP_ACCESS_TOKEN=" + new, text)
if count != 1 or not new.isalnum():
    sys.exit("The settings file was not as expected. Nothing changed.")
was = os.stat(path)
part = os.open(path + ".new", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
os.write(part, text.encode())
os.fchown(part, was.st_uid, was.st_gid)
os.fchmod(part, was.st_mode & 0o777)
os.fsync(part)
os.close(part)
os.replace(path + ".new", path)' "$ENV"
unset NEW
systemctl restart finboy.service
for _ in $(seq 20); do
  sleep 1
  code=$(curl -s -o /dev/null -m 3 -w '%{http_code}' http://127.0.0.1:8020/api/v1/health || true)
  [ "$code" = 200 ] && break
done
[ "$code" = 200 ] && echo "Saved. FinBoy is running again and can answer on WhatsApp." || echo "Saved, but FinBoy's health is $code. Tell Claude."
