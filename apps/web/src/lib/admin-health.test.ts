import assert from "node:assert/strict";
import { test } from "node:test";
import { healthLine, watchNote } from "./admin-health.ts";

const row = (changes: object) => ({
  name: "replies" as const,
  state: "ok" as const,
  since: "2026-12-23T10:32:16Z",
  checked_at: "2026-12-23T10:44:00Z",
  last_ok_at: "2026-12-22T15:09:00Z",
  expires_at: null,
  failures: null,
  left: null,
  ...changes,
});

test("each check says what is wrong, and since when, in India time", () => {
  assert.match(healthLine(row({ state: "failing", failures: 4 })).detail, /^The last 4 messages got no reply, since 23 Dec 2026, 4:02/);
  assert.equal(healthLine(row({ state: "failing" })).badge, "Not working");
  assert.match(healthLine(row({ name: "evening", state: "failing" })).detail, /^Didn't run when due, on 23 Dec 2026/);
  assert.match(healthLine(row({ name: "fund", state: "failing" })).detail, /^Didn't run when due, on 23 Dec 2026/);
  assert.match(healthLine(row({ name: "backup", state: "failing" })).detail, /^No new copy since 22 Dec 2026, 8:39/);
  assert.equal(healthLine(row({ name: "token", state: "failing" })).detail, "Meta refuses it, so nothing can be sent");
});

test("a token that ends soon names the day", () => {
  const token = { name: "token" as const, expires_at: "2027-02-21T05:00:00Z", last_ok_at: null };
  assert.equal(healthLine(row(token)).detail, "Works until 21 Feb 2027");
  assert.equal(healthLine(row({ ...token, state: "soon" })).detail, "Stops working on 21 Feb 2027");
  assert.equal(healthLine(row({ ...token, state: "soon" })).badge, "Renew soon");
  assert.equal(healthLine(row({ ...token, state: "urgent" })).tone, "destructive");
  assert.equal(healthLine(row({ ...token, expires_at: null })).detail, "Works, with no end date");
});

test("a provider on the backup is a warning, and nobody answering is a failure", () => {
  const voice = { name: "voice" as const };
  assert.match(healthLine(row(voice)).detail, /^Last known to work on 22 Dec 2026/);
  assert.equal(healthLine(row({ ...voice, state: "soon" })).badge, "On the backup");
  assert.match(healthLine(row({ ...voice, state: "soon" })).detail, /OpenAI has taken over since 23 Dec 2026, 4:02/);
  assert.equal(healthLine(row({ name: "entries", state: "failing" })).tone, "destructive");
  assert.equal(healthLine(row({ ...voice, state: "off" })).detail, "Waiting for the first voice note");
});

test("places say how many are left, then that the list is full", () => {
  const places = { name: "places" as const, last_ok_at: null };
  assert.equal(healthLine(row({ ...places, left: 802 })).detail, "802 left before the waiting list");
  assert.equal(healthLine(row({ ...places, left: 802 })).badge, "Open");
  assert.equal(healthLine(row({ ...places, left: 50, state: "soon" })).badge, "Nearly full");
  assert.deepEqual(
    [healthLine(row({ ...places, left: 0, state: "urgent" }))].map((line) => [line.badge, line.detail]),
    [["Full", "New people go on the waiting list"]],
  );
});

test("what is off or new never claims to work", () => {
  assert.equal(healthLine(row({ name: "backup", state: "off", last_ok_at: null })).detail, "Not set up yet");
  assert.equal(healthLine(row({ state: "off", last_ok_at: null })).badge, "Off");
  assert.equal(healthLine(row({ last_ok_at: null })).detail, "No messages yet");
  assert.equal(healthLine(row({ name: "evening", last_ok_at: null })).detail, "Waiting for its first run");
});

test("the card says when its results are old, or reach nobody", () => {
  assert.match(watchNote({ watch_running: false, warnings_by_email: true }), /out of date/);
  assert.match(watchNote({ watch_running: true, warnings_by_email: false }), /WARNING_EMAIL/);
  assert.match(watchNote({ watch_running: true, warnings_by_email: true }), /You get an email/);
});
