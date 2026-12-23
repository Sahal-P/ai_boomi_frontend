#!/bin/sh
# One compressed file a day of FinBoy's own log events, kept for 90 days (SCRUM-41).
# The server's journal keeps 7 days, and its settings are shared with other applications, so they
# stay as they are. Each run also fills in any earlier day the journal still holds in full.
set -eu
umask 077
dir="${FINBOY_LOG_DIR:-/var/log/finboy}"
mkdir -p "$dir"
now="$(date -u +%s)"
for back in 6 5 4 3 2 1; do
  day="$(date -u -d "@$((now - back * 86400))" +%F)"
  next="$(date -u -d "@$((now - (back - 1) * 86400))" +%F)"
  file="$dir/$day.jsonl.gz"
  [ ! -e "$file" ] || continue
  # Written in two steps, so a journal that can't be read never leaves a finished file.
  journalctl --unit='finboy*.service' --since="$day 00:00:00 UTC" --until="$next 00:00:00 UTC" \
    --output=cat --no-pager > "$file.raw"
  # Structured events only: systemd's own lines and the jobs' printed counts are left out.
  { grep '^{.*"event": ' "$file.raw" || true; } | gzip -9 > "$file.partial"
  rm "$file.raw"
  mv "$file.partial" "$file"
done
find "$dir" -name '*.jsonl.gz' -type f -mtime +89 -delete
