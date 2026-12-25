import assert from "node:assert/strict";
import { test } from "node:test";
import { fundExplained, fundSteps, inviteLine, messagesLine, sendersFrom, sharesLine } from "./admin-fund.ts";
import type { AdminFund, GrowthFunds } from "./api/admin.ts";

const person = (role: "payer" | "home", name: string) => ({
  household_id: `a1b2c3d4-0000-4000-8000-00000000000${role === "payer" ? 1 : 2}`,
  short_id: "a1b2c3d4",
  name,
  role,
  joined_at: "2026-12-20T09:00:00Z",
  left_at: null,
});
const fund = (values: Partial<AdminFund> = {}): AdminFund => ({
  role: "payer",
  state: "active",
  source: "chat",
  started_at: "2026-12-20T09:00:00Z",
  closed_at: null,
  closed_by: null,
  free: false,
  people: [person("payer", "Asha"), person("home", "Leela")],
  invites: [],
  shares_categories: true,
  shares_entries: false,
  low_messages: true,
  weekly_messages: true,
  last_weekly_at: null,
  ...values,
});
const invite = (state: AdminFund["invites"][number]["state"]) => ({
  state,
  created_at: "2026-12-20T09:00:00Z",
  until: "2026-12-27T09:00:00Z",
});

test("the panel says why someone can't see a fund, for every state", () => {
  const waiting = fund({ state: "waiting", people: [person("payer", "Asha")] });
  assert.match(fundExplained({ ...waiting, invites: [invite("open")] }), /works once, until 27 Dec 2026/);
  assert.match(fundExplained({ ...waiting, invites: [invite("expired")] }), /no invitation works any more/);
  assert.match(fundExplained(waiting), /hasn't been invited/);
  assert.match(fundExplained(fund({ state: "paused" })), /waits for AutoPay/);
  assert.match(fundExplained(fund({ state: "grace" })), /last payment failed/);
  assert.match(fundExplained(fund({ state: "preview" })), /Both can see it/);
  assert.match(fundExplained(fund({ state: "included", free: true })), /nobody is charged/);
  const closed = { state: "closed" as const, closed_at: "2026-12-25T09:00:00Z" };
  assert.match(fundExplained(fund({ ...closed, closed_by: "home" })), /^The person at home closed it on 25 Dec 2026/);
  assert.match(fundExplained(fund({ ...closed, closed_by: "admin" })), /^An admin closed it/);
});

test("invitations, what is shared and the messages, in a few words", () => {
  assert.equal(inviteLine(invite("open")), "Open until 27 Dec 2026");
  assert.equal(inviteLine(invite("used")), "Used, sent 20 Dec 2026");
  assert.equal(sharesLine(fund()), "Totals and categories");
  assert.equal(sharesLine(fund({ shares_categories: false })), "Totals only");
  assert.equal(sharesLine(fund({ shares_entries: true })), "Totals, categories and entries");
  assert.equal(sharesLine(fund({ shares_categories: null, shares_entries: null })), "Nobody at home yet");
  assert.equal(messagesLine(fund()), "Running low and weekly");
  assert.equal(messagesLine(fund({ low_messages: false, weekly_messages: false })), "None");
});

test("the Growth card's steps and where the senders came from", () => {
  const funds: GrowthFunds = {
    page_opened: 212,
    page_tapped: 31,
    started: 18,
    joined: 11,
    four_weeks_over: 5,
    still_logging: 3,
    set_up: 4,
    paid: 2,
    payers_from: { page: 7, chat: 3, offer: 0, invitation: 4 },
  };
  assert.deepEqual(
    fundSteps(funds).map((step) => [step.count, step.ofPrevious]),
    [
      [18, null],
      [11, "61%"],
      [4, "36%"],
      [2, "50%"],
    ],
  );
  assert.deepEqual(sendersFrom(funds), [
    { label: "The website", count: 7 },
    { label: "An invitation from home", count: 4 },
    { label: "The chat", count: 3 },
  ]);
});
