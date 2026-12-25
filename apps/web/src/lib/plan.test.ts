import assert from "node:assert/strict";
import { test } from "node:test";
import { type Plan, planSchema, startCheckout } from "./api/billing.ts";
import { sessionSchema } from "./api/auth.ts";
import { ApiError, requestJson } from "./api/http.ts";
import { FUND_PAY_WORDS, fundDescription, fundPrice, yearSaves } from "./fund-pay-copy.ts";
import { payDate } from "./pay-copy.ts";
import { daysLeft, homeNotice, premiumUntil, rupees, shortDate, startsLine, statusLine } from "./plan.ts";
import { onPremiumRequired } from "./premium-events.ts";
import { z } from "zod";

const NOW = new Date("2026-11-25T10:00:00+05:30");

function plan(overrides: Partial<Plan> = {}): Plan {
  return planSchema.parse({
    state: "trial",
    premium: true,
    trial_ends_at: "2026-12-02T00:00:00+05:30",
    paid_through: null,
    renewal: null,
    next_charge_on: null,
    grace_until: null,
    price_minor: 9900,
    can_pay: true,
    autopay_status: null,
    ...overrides,
  });
}

test("days left count calendar days in India, so the last day says 'ends today'", () => {
  assert.equal(daysLeft("2026-12-02T00:00:00+05:30", NOW), 7);
  assert.equal(daysLeft("2026-11-25T23:30:00+05:30", NOW), 0);
  // 20:00 UTC on 1 Dec is already 2 Dec in India.
  assert.equal(daysLeft("2026-12-01T20:00:00Z", NOW), 7);
  assert.equal(shortDate("2026-12-01T20:00:00Z"), "2 Dec");
  assert.equal(shortDate("2026-12-02"), "2 Dec");
  assert.equal(rupees(9900), "₹99");
});

test("the account menu names every plan state in a few words", () => {
  assert.equal(statusLine(plan(), NOW), "Trial · 7 days left");
  assert.equal(statusLine(plan({ trial_ends_at: "2026-11-26T09:00:00+05:30" }), NOW), "Trial · 1 day left");
  assert.equal(statusLine(plan({ trial_ends_at: "2026-11-25T18:00:00+05:30" }), NOW), "Trial · ends today");
  assert.equal(statusLine(plan({ state: "included" }), NOW), "Premium included");
  assert.equal(statusLine(plan({ state: "free", premium: false }), NOW), "Free plan");
  assert.equal(statusLine(plan({ state: "grace" }), NOW), "Payment didn't go through");
  assert.equal(
    statusLine(plan({ state: "active", paid_through: "2027-01-02T00:00:00+05:30", renewal: "autopay" }), NOW),
    "Premium · AutoPay on",
  );
  assert.equal(
    statusLine(plan({ state: "trial", paid_through: "2027-01-02T00:00:00+05:30", renewal: "manual" }), NOW),
    "Premium until 2 Jan",
    "paid during the trial: the paid month follows it",
  );
});

test("a Home Fund names itself, and the person at home is never told a price", () => {
  const fund = { pays_home: true, product: "home_fund", price_minor: 29900, renewal: "autopay", can_pay: false } as const;
  assert.equal(statusLine(plan({ ...fund, trial_ends_at: "2026-12-25T12:00:00+05:30" }), NOW), "Home Fund · 30 days free");
  assert.equal(
    statusLine(plan({ ...fund, state: "active", trial_ends_at: "2026-10-01T00:00:00+05:30", paid_through: "2026-12-24T00:00:00+05:30" }), NOW),
    "Home Fund · AutoPay on",
  );
  assert.equal(statusLine(plan({ ...fund, state: "free", premium: false, renewal: "off" }), NOW), "Home Fund paused");
  assert.equal(homeNotice(plan({ ...fund, state: "free", premium: false }), NOW), null, "the Home Fund card says so instead");
  assert.equal(homeNotice(plan({ ...fund, state: "grace" }), NOW)?.text, "Payment didn't go through");
  for (const state of ["included", "free"] as const) {
    const home = plan({ at_home: true, state, premium: state === "included", trial_ends_at: null, price_minor: null, can_pay: false });
    assert.equal(statusLine(home, NOW), "Free for you");
    assert.equal(homeNotice(home, NOW), null);
  }
});

test("a year of the Home Fund paid at once saves money, in every language", () => {
  const offer = { token: "t", expires_at: "2026-11-25T12:00:00+05:30", free_month: true, first_charge_at: null, month_minor: 29900, year_minor: 299900 };
  assert.equal(yearSaves(offer), "₹589");
  assert.equal(fundDescription(offer, "fund_year"), "FinBoy Home Fund · ₹2,999/year");
  for (const words of Object.values(FUND_PAY_WORDS)) {
    assert.deepEqual(Object.keys(words).sort(), Object.keys(FUND_PAY_WORDS.en).sort());
    assert.ok(words.until.after.fund_month(fundPrice(offer, "fund_month")).includes("₹299"));
    assert.ok(words.approve.fund_year(fundPrice(offer, "fund_year")).includes("₹2,999"));
  }
});

test("Home stays quiet until the last week, then offers to keep Premium", () => {
  assert.equal(homeNotice(null, NOW), null, "billing off");
  assert.equal(homeNotice(plan({ state: "included" }), NOW), null);
  assert.equal(homeNotice(plan({ trial_ends_at: "2026-12-03T00:00:00+05:30" }), NOW), null, "8 days left");
  assert.deepEqual(homeNotice(plan(), NOW), {
    tone: "calm",
    text: "Premium trial · 7 days left",
    action: "Keep Premium",
  });
  const paid = { state: "active", trial_ends_at: "2026-10-28T00:00:00+05:30", paid_through: "2026-11-28T00:00:00+05:30" } as const;
  assert.deepEqual(homeNotice(plan({ ...paid, renewal: "manual" }), NOW), {
    tone: "calm",
    text: "Premium · 3 days left",
    action: "Keep Premium",
  });
  assert.equal(homeNotice(plan({ ...paid, renewal: "autopay" }), NOW), null, "AutoPay renews by itself");
  assert.equal(homeNotice(plan({ state: "grace" }), NOW)?.tone, "attention");
  assert.equal(homeNotice(plan({ state: "free", premium: false }), NOW)?.action, "Get Premium");
});

test("money paid during the trial starts counting when the trial ends", () => {
  assert.equal(premiumUntil(plan({ paid_through: "2027-01-02T00:00:00+05:30" })), "2027-01-02T00:00:00+05:30");
  assert.equal(
    startsLine(plan(), NOW),
    "Your free trial continues until 2 Dec. Your first ₹99 debit is due then.",
  );
  assert.equal(
    startsLine(plan({ state: "active", paid_through: "2026-12-20T00:00:00+05:30" }), NOW),
    "Your first ₹99 debit is due on 20 Dec, when your current coverage ends.",
  );
  assert.equal(startsLine(plan({ state: "free", trial_ends_at: "2026-11-01T00:00:00+05:30" }), NOW), null);
  assert.equal(payDate("2026-12-02T00:00:00+05:30", "en"), "2 Dec");
  assert.notEqual(payDate("2026-12-02T00:00:00+05:30", "hi"), "2 Dec", "Hindi months are written in Hindi");
});

test("older sessions without a plan still parse, as billing off", () => {
  const session = sessionSchema.parse({
    required: true,
    authenticated: true,
    household: { owner: false, joined_via: "whatsapp", whatsapp: "•••• 0071", google: null },
    sign_in: {
      whatsapp: true,
      whatsapp_number: "919000000099",
      google_client_id: null,
      password: false,
      signup_open: true,
      gmail: false,
    },
  });
  assert.equal(session.plan, null);
  assert.equal(sessionSchema.parse({ ...session, plan: plan() }).plan?.state, "trial");
});

test("checkout accepts Razorpay public identifiers", async (t) => {
  const reply = (key_id: string) => Response.json({
    checkout_id: "6f1f3c1e-8a59-4d55-9a4e-3f5d2a1b0c9d",
    key_id,
    subscription_id: "sub_sandbox",
    first_charge_at: null,
  });
  t.mock.method(globalThis, "fetch", async () => reply("rzp_test_demo"));
  assert.equal((await startCheckout()).subscription_id, "sub_sandbox");
  t.mock.method(globalThis, "fetch", async () => reply("incompatible"));
  await assert.rejects(startCheckout(), (error: unknown) => error instanceof ApiError);
});

test("a Premium answer opens the upgrade sheet wherever the person was", async (t) => {
  let opened = 0;
  const stop = onPremiumRequired(() => {
    opened += 1;
  });
  t.after(stop);
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ error: { code: "premium_required", message: "This is part of FinBoy Premium." } }, { status: 402 }),
  );
  await assert.rejects(requestJson("/api/v1/assistant/ask", z.object({})), (error: unknown) =>
    error instanceof ApiError && error.kind === "premium" && error.code === "premium_required");
  assert.equal(opened, 1);
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ error: { code: "already_paid", message: "Already paid." } }, { status: 409 }),
  );
  await assert.rejects(requestJson("/api/v1/billing/checkout", z.object({})));
  assert.equal(opened, 1, "other refusals don't open it");
});
