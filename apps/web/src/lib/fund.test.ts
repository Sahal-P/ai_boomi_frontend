import assert from "node:assert/strict";
import { test } from "node:test";
import type { Fund } from "./api/fund.ts";
import { fundName, lowLine, mainFigure, otherPerson, shortLine } from "./fund.ts";

const fund = (changes: Partial<Fund> = {}): Fund => ({
  role: "payer",
  joined: true,
  paused: false,
  my_name: "Arjun",
  other_name: "Amma",
  started_on: "2026-12-01",
  balance: { added_minor: 5_000_000, spent_minor: 3_580_000, left_minor: 1_420_000, known: true },
  days_left: 5,
  low: { limit_minor: 1_000_000, automatic: true, low: false },
  period: null,
  months: [],
  topups: [],
  entries: null,
  shares: { categories: true, entries: false },
  messages: { low: true, weekly: true },
  invite: null,
  plan: { state: "trial", start_due: false },
  ...changes,
});
const balance = (left: number, known = true) => ({ added_minor: 0, spent_minor: 0, left_minor: left, known });

test("the main figure says what's left, and how long it may last", () => {
  assert.deepEqual(mainFigure(fund()), {
    label: "Left in the Home Fund",
    amount_minor: 1_420_000,
    note: "May last about 5 days.",
    tone: "fine",
  });
  assert.equal(mainFigure(fund({ days_left: 1 }))?.note, "May last about 1 day.");
  assert.equal(mainFigure(fund({ days_left: 0 }))?.note, "May last less than a day.");
  assert.equal(mainFigure(fund({ low: { limit_minor: 1, automatic: false, low: true } }))?.tone, "low");
});

test("below zero is said as more spent than sent, never as a minus", () => {
  const below = mainFigure(fund({ balance: balance(-120_000), days_left: null }));
  assert.deepEqual([below?.label, below?.amount_minor, below?.tone], ["More spent than was sent", 120_000, "below"]);
  assert.equal(shortLine(fund({ balance: balance(-120_000) })), "₹1,200 more spent than was sent");
});

test("before any money there is only what was spent", () => {
  const spent = { added_minor: 0, spent_minor: 50_000, left_minor: -50_000, known: false };
  assert.equal(mainFigure(fund({ balance: spent }))?.label, "Spent so far");
  assert.equal(shortLine(fund({ balance: spent })), "₹500 spent so far");
  assert.equal(mainFigure(fund({ balance: balance(0, false) }))?.label, "Nothing added yet");
  assert.equal(shortLine(fund({ balance: balance(0, false) })), "Nothing added yet");
  assert.equal(shortLine(fund({ balance: balance(0, false), joined: false })), "Your family hasn't joined yet");
});

test("Home's line, and a paused side that shows no figure", () => {
  assert.equal(shortLine(fund()), "₹14,200 left · about 5 days");
  assert.equal(mainFigure(fund({ balance: null, paused: true })), null);
  assert.equal(shortLine(fund({ balance: null, paused: true })), "Your side is paused. Nothing is deleted.");
});

test("the low limit, chosen by FinBoy or by the payer", () => {
  assert.equal(lowLine(fund()), "Under ₹10,000, a fifth of the last money added");
  assert.equal(lowLine(fund({ low: { limit_minor: 500_000, automatic: false, low: false } })), "Under ₹5,000");
  assert.equal(lowLine(fund({ low: { limit_minor: null, automatic: true, low: false } })), "Starts with the first money you add");
});

test("a name is a few letters in any script", () => {
  assert.equal(fundName("  Arjun  "), "Arjun");
  assert.equal(fundName("അമ്മ"), "അമ്മ");
  assert.equal(fundName("मम्मी जी"), "मम्मी जी");
  for (const bad of ["", "chai 20", "who?", "a b c d", "x".repeat(25), "..."]) assert.equal(fundName(bad), null, bad);
  assert.equal(otherPerson(fund({ other_name: null }), true), "Your family");
  assert.equal(otherPerson(fund({ role: "home", other_name: null })), "the person who sends money");
});
