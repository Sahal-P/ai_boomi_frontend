import type { HealthRow, SystemStatus } from "@/lib/api/admin";
import { formatDay, formatDayTime } from "./dates.ts";

// Words for admin System's Health card (docs/safety-net-round/contract.md).

type Line = { title: string; detail: string; badge: string; tone: "positive" | "warning" | "destructive" | "default" };

const titles: Record<HealthRow["name"], string> = {
  replies: "Answering on WhatsApp",
  token: "WhatsApp token",
  evening: "8 pm job",
  fund: "Home Fund job",
  backup: "Backup off the server",
  voice: "Hearing voice notes",
  entries: "Reading entries",
  places: "Places for new households",
};

const badges: Record<HealthRow["state"], Pick<Line, "badge" | "tone">> = {
  ok: { badge: "Working", tone: "positive" },
  soon: { badge: "Renew soon", tone: "warning" },
  urgent: { badge: "Renew now", tone: "destructive" },
  failing: { badge: "Not working", tone: "destructive" },
  off: { badge: "Off", tone: "default" },
};
// "Soon" and "urgent" mean something else for these than for the token.
const own: Partial<Record<HealthRow["name"], Partial<typeof badges>>> = {
  voice: { soon: { badge: "On the backup", tone: "warning" } },
  entries: { soon: { badge: "On the backup", tone: "warning" } },
  places: {
    ok: { badge: "Open", tone: "positive" },
    soon: { badge: "Nearly full", tone: "warning" },
    urgent: { badge: "Full", tone: "destructive" },
  },
};

const at = (value: string | null) => (value ? formatDayTime(value) : null);

function detail(row: HealthRow): string {
  const last = at(row.last_ok_at);
  const since = at(row.since);
  const ends = row.expires_at ? formatDay(row.expires_at) : null;
  if (row.state === "off") {
    if (row.name === "backup") return "Not set up yet";
    if (row.name === "voice") return "Waiting for the first voice note";
    return row.name === "entries" ? "Waiting for the first entry" : "Switched off, or not checked yet";
  }
  const failing = row.state === "failing";
  switch (row.name) {
    case "replies":
      if (failing) return `The last ${row.failures ?? 2} messages got no reply, since ${since}`;
      return last ? `A message last got through on ${last}` : "No messages yet";
    case "token":
      if (failing) return "Meta refuses it, so nothing can be sent";
      if (row.state !== "ok") return `Stops working on ${ends}`;
      return ends ? `Works until ${ends}` : "Works, with no end date";
    case "evening":
    case "fund":
      if (failing) return `Didn't run when due, on ${since}`;
      return last ? `Last ran on ${last}` : "Waiting for its first run";
    case "backup":
      return failing ? `No new copy since ${last}` : `Last copy on ${last}`;
    case "voice":
    case "entries":
      if (failing) return `Neither the usual provider nor OpenAI has answered since ${since}`;
      if (row.state === "soon") return `The usual provider stopped answering. OpenAI has taken over since ${since}`;
      return last ? `Last known to work on ${last}` : "Works";
    case "places":
      return row.state === "urgent" ? "New people go on the waiting list" : `${row.left ?? 0} left before the waiting list`;
  }
}

export function healthLine(row: HealthRow): Line {
  return { title: titles[row.name], detail: detail(row), ...(own[row.name]?.[row.state] ?? badges[row.state]) };
}

/** Whether these results are fresh, and whether a problem reaches anyone. */
export function watchNote(status: Pick<SystemStatus, "watch_running" | "warnings_by_email">): string {
  if (!status.watch_running) return "The watch job hasn't looked in the last half hour, so this may be out of date.";
  return status.warnings_by_email
    ? "Checked every 10 minutes. You get an email when something stops working."
    : "Checked every 10 minutes. Set WARNING_EMAIL to be told when something stops working.";
}
