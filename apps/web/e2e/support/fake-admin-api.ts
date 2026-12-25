/**
 * TEST-ONLY in-memory double of the admin API (docs/admin-round/contract.md). Synthetic data
 * only: invented households, numbers and admins. It drives browser journeys; it proves nothing
 * about the real API, which has its own unit and database tests.
 */
import { readFileSync } from "node:fs";
import type { FakeRequest, FakeResponse } from "./fake-api.ts";

type Json = Record<string, unknown>;
type Kind = "owner" | "pilot" | "self_serve" | "pending" | "former_pilot";
type Status = "active" | "suspended" | "deleted";
type Plan = "included" | "trial" | "active" | "grace" | "free";
type Action =
  | "sign_out"
  | "suspend"
  | "restore"
  | "erase"
  | "premium"
  | "autopay_cancel"
  | "pay_link"
  | "fund_invites_cancel"
  | "fund_include"
  | "fund_exclude"
  | "fund_member_remove"
  | "fund_close";
type FundState = "waiting" | "preview" | "active" | "paused" | "included" | "closed";

export type AdminScenario = {
  /** A browser that already holds an admin session. */
  signedIn?: boolean;
  /** The admin signed in with a temporary password. */
  mustChange?: boolean;
  /** Extra self-serve households, to page through. */
  bulk?: number;
  /** The Home Fund is on: Asha sends money, and Leela is at home once she has joined. */
  fund?: "waiting" | "joined" | "paused";
};

export const ADMIN_EMAIL = "admin@example.test";
export const ADMIN_PASSWORD = "synthetic-admin-password";
export const TEMPORARY_PASSWORD = "temporary-synthetic-password";
/** The one synthetic number the double recognises (stored as a hash by the real API). */
export const PHONE = "9812345670";
const NOW = "2026-11-05T09:30:00+05:30";
const DAY = 86_400_000;
const at = (daysAgo: number) => new Date(Date.parse(NOW) - daysAgo * DAY).toISOString();
const uuid = (prefix: string, index: number) => `${prefix}-0000-4000-8000-${index.toString(16).padStart(12, "0")}`;

const addDays = (day: string, days: number) => {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
};

/**
 * Synthetic growth (docs/admin-growth/contract.md) for the double's today, 5 November 2026 IST.
 * The first self-serve household agreed on Monday 12 October, so earlier periods are left out,
 * as the real API leaves them out.
 */
function growthFor(asked: string | null, withFunds: boolean) {
  const period = asked === "12w" || asked === "12m" ? asked : "30d";
  const today = "2026-11-05";
  const unit = period === "12w" ? "week" : period === "12m" ? "month" : "day";
  const starts =
    unit === "day"
      ? Array.from({ length: 25 }, (_, index) => addDays("2026-10-12", index))
      : unit === "week"
        ? ["2026-10-12", "2026-10-19", "2026-10-26", "2026-11-02"]
        : ["2026-10-01", "2026-11-01"];
  const ends = starts.map((start) =>
    unit === "day" ? start : unit === "week" ? addDays(start, 6) : start.startsWith("2026-10") ? "2026-10-31" : "2026-11-30",
  );
  const joinedBy = unit === "day" ? starts.map((_, index) => (index === 10 ? 3 : index % 3 === 0 ? 1 : 0)) : unit === "week" ? [3, 5, 2, 1] : [9, 2];
  const leftBy = unit === "day" ? starts.map((_, index) => (index === 15 ? 1 : 0)) : unit === "week" ? [0, 0, 1, 0] : [1, 0];
  let households = 0;
  const points = starts.map((start, index) => {
    households += (joinedBy[index] ?? 0) - (leftBy[index] ?? 0);
    const active = Math.max(0, Math.min(households, Math.round(households * 0.6) - (index % 4 === 0 ? 1 : 0)));
    return {
      start,
      end: ends[index] ?? start,
      partial: start <= today && today <= (ends[index] ?? start),
      joined: joinedBy[index] ?? 0,
      left: leftBy[index] ?? 0,
      households,
      active,
      records: active * 3 + (index % 5),
      recording: active,
    };
  });
  const joined = joinedBy.reduce((sum, value) => sum + value, 0);
  const left = leftBy.reduce((sum, value) => sum + value, 0);
  return {
    period,
    unit,
    cohort_unit: unit === "month" ? "month" : "week",
    today,
    summary: {
      joined,
      joined_before: 0,
      left,
      households,
      active_week: 6,
      activated: 6,
      minutes_to_record: 4.5,
      first_day_over: 5,
      came_back: 2,
    },
    points,
    funnel: {
      opened: 363,
      tapped: 48,
      signed_up: 15,
      agreed: 11,
      first_record: 6,
      direct_signed_up: 2,
      direct_agreed: 2,
      direct_first_record: 1,
    },
    trial_setup:
      unit === "month"
        ? { sent: 0, opened: 0, started: 0, tried: 0, finished: 0, in_app: 0, reasons: {}, failures: {} }
        : {
            sent: 87,
            opened: 40,
            started: 14,
            tried: 5,
            finished: 3,
            in_app: 9,
            reasons: { app: 6, amount: 2, later: 3 },
            failures: { timed_out: 1, declined: 1 },
          },
    funds: withFunds
      ? unit === "month"
        ? { page_opened: 0, page_tapped: 0, started: 0, joined: 0, four_weeks_over: 0, still_logging: 0, set_up: 0, paid: 0, payers_from: {} }
        : {
            page_opened: 212,
            page_tapped: 31,
            started: 18,
            joined: 11,
            four_weeks_over: 5,
            still_logging: 3,
            set_up: 4,
            paid: 2,
            payers_from: { page: 7, chat: 3, offer: 0, invitation: 4 },
          }
      : null,
    cohorts:
      unit === "month"
        ? [
            { start: "2026-10-01", households: 9, active: [9, 5] },
            { start: "2026-11-01", households: 2, active: [2] },
          ]
        : [
            { start: "2026-10-12", households: 3, active: [3, 2, 1, 1] },
            { start: "2026-10-19", households: 5, active: [5, 3, 2] },
            { start: "2026-10-26", households: 2, active: [2, 1] },
            { start: "2026-11-02", households: 1, active: [1] },
          ],
  };
}

export const adminIds = {
  family: uuid("a1b2c3d4", 1),
  pending: uuid("b2c3d4e5", 2),
  pilot: uuid("c3d4e5f6", 3),
  paused: uuid("d4e5f6a7", 4),
  home: uuid("e5f6a7b8", 5),
  owner: "00000000-0000-0000-0000-000000000001",
  payment: uuid("60000000", 1),
  me: uuid("70000000", 1),
  colleague: uuid("70000000", 2),
  voice: uuid("90000000", 1),
  photo: uuid("90000000", 2),
};

/** Asha Menon's kept WhatsApp conversation (docs/conversation-round/contract.md), newest first. */
const message = (index: number, values: Json) => ({
  id: uuid("90000000", index),
  at: at(3 - index / 24),
  channel: "whatsapp",
  text: null,
  transcript: null,
  language: "en",
  choices: [],
  media: null,
  media_bytes: null,
  status: null,
  outcome: null,
  ...values,
});
const MESSAGES = [
  message(7, { direction: "out", kind: "template", text: "finboy_due_reminder: Milk · ₹500 · 25 Nov 2026", status: "delivered" }),
  message(6, { direction: "in", kind: "tap", choices: ["undo"] }),
  message(5, { direction: "out", kind: "text", channel: "web", text: "You kept about ₹6,200 a month lately." }),
  message(4, { direction: "in", kind: "text", channel: "web", text: "can i afford a bike this year?" }),
  message(3, { direction: "out", kind: "buttons", text: "✅ Saved ₹500 · Milkman", choices: ["↩️ Undo", "✏️ Amount"], status: "read" }),
  message(2, { direction: "in", kind: "photo", media: "image", media_bytes: 68 }),
  message(1, { direction: "in", kind: "voice", transcript: "Paid the milkman 500 rupees", media: "audio", media_bytes: 2048 }),
  message(0, { direction: "in", kind: "text", text: "chai 20, auto 50" }),
];
// A 1×1 synthetic PNG, so the photo button has a real image to open.
const PIXEL = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
  "base64",
);

type Household = {
  id: string;
  kind: Kind;
  status: Status;
  plan: Plan;
  renewal: "manual" | "autopay" | "off" | null;
  paidThrough: string | null;
  whatsapp: boolean;
  google: boolean;
  joined: string;
  lastActive: string | null;
  language: "en" | "hi" | "ml" | null;
  suspendedAt: string | null;
  deletedAt: string | null;
  phone: string | null;
  name: string | null;
};

const envelope = (status: number, code: string): FakeResponse => ({
  status,
  body: { error: { code, message: "The requested task could not be completed.", request_id: uuid("80000000", status) } },
});
const ok = (body: unknown): FakeResponse => ({ status: 200, body });
const short = (id: string) => id.replace(/-/g, "").slice(0, 8);
const PASSWORD_ROUTES = new Set(["/api/v1/admin/session", "/api/v1/admin/password", "/api/v1/admin/logout"]);

function allowed(house: Household): Action[] {
  if (house.kind === "owner" || house.kind === "former_pilot" || house.status === "deleted") return [];
  if (house.kind === "pending") return ["erase"];
  if (house.status === "suspended") return ["restore", "erase"];
  const actions: Action[] = ["suspend", "erase"];
  if (house.kind === "self_serve") {
    actions.unshift("sign_out");
    actions.push("premium", "pay_link");
    if (house.renewal === "autopay") actions.push("autopay_cancel");
  }
  return actions;
}

export class FakeAdminApi {
  signedIn: boolean;
  mustChange: boolean;
  households: Household[];
  payments: Json[];
  admins: Json[];
  sessions: Json[];
  audit: Json[] = [];
  stalePending = 2;
  fund: { state: FundState; invite: "open" | "used" | "cancelled"; closedBy: "payer" | "home" | "admin" | null } | null;

  constructor(scenario: AdminScenario = {}) {
    this.fund = scenario.fund
      ? {
          state: scenario.fund === "joined" ? "active" : scenario.fund,
          invite: scenario.fund === "waiting" ? "open" : "used",
          closedBy: null,
        }
      : null;
    this.signedIn = scenario.signedIn ?? true;
    this.mustChange = scenario.mustChange ?? false;
    const house = (values: Partial<Household> & Pick<Household, "id" | "kind">): Household => ({
      status: "active",
      plan: "trial",
      renewal: null,
      paidThrough: null,
      whatsapp: true,
      google: false,
      joined: at(10),
      lastActive: at(1),
      language: "hi",
      suspendedAt: null,
      deletedAt: null,
      phone: null,
      name: "Synthetic Household",
      ...values,
    });
    this.households = [
      house({ id: adminIds.family, kind: "self_serve", google: true, plan: "active", renewal: "autopay", paidThrough: at(-20), phone: `91${PHONE}`, name: "Asha Menon" }),
      house({ id: adminIds.pending, kind: "pending", lastActive: null, language: null, joined: at(2), name: null }),
      house({ id: adminIds.pilot, kind: "pilot", plan: "included", joined: at(40), name: "Pilot household 1" }),
      house({ id: adminIds.paused, kind: "self_serve", status: "suspended", plan: "free", suspendedAt: at(3), joined: at(50), lastActive: at(20), name: "Ravi Kumar" }),
      house({ id: adminIds.owner, kind: "owner", plan: "included", whatsapp: true, joined: at(60), language: "en", name: "Arun" }),
      ...(this.fund && this.fund.state !== "waiting"
        ? [house({ id: adminIds.home, kind: "self_serve", plan: "included", joined: at(7), language: "ml", name: "Leela" })]
        : []),
      ...Array.from({ length: scenario.bulk ?? 0 }, (_, index) =>
        house({ id: uuid("e0000000", index + 1), kind: "self_serve", joined: at(5 + (index % 20)), lastActive: at(index % 40), name: `Synthetic ${index + 1}` }),
      ),
    ];
    const family = { household_id: adminIds.family, short_id: short(adminIds.family), household_name: "Asha Menon" };
    this.payments = [
      { id: adminIds.payment, ...family, created_at: at(0.2), amount_minor: 9900, status: "pending", kind: "checkout", mode: "UPI", txnid: "FBSYNTH0001", provider_reference: null, error_code: null, covers_to: null },
      { id: uuid("60000000", 2), ...family, created_at: at(12), amount_minor: 9900, status: "paid", kind: "checkout", mode: "CC", txnid: "FBSYNTH0002", provider_reference: "403993715500000002", error_code: null, covers_to: at(-20) },
    ];
    this.admins = [
      { id: adminIds.me, email: ADMIN_EMAIL, active: true, must_change_password: this.mustChange, last_login_at: at(0), created_at: at(30), you: true },
      { id: adminIds.colleague, email: "colleague@example.test", active: true, must_change_password: false, last_login_at: at(2), created_at: at(20), you: false },
    ];
    this.sessions = [
      { id: uuid("90000000", 1), device: "Chrome · macOS", created_at: at(0.1), last_seen_at: at(0), expires_at: at(-0.3), current: true },
      { id: uuid("90000000", 2), device: "Safari · iPhone", created_at: at(1), last_seen_at: at(0.9), expires_at: at(0.7), current: false },
    ];
    this.record("login", null);
  }

  private record(action: string, household: string | null, detail: Json = {}) {
    this.audit.unshift({
      id: uuid("91000000", this.audit.length + 1),
      created_at: new Date(Date.parse(NOW) + this.audit.length * 60_000).toISOString(),
      action,
      admin_email: ADMIN_EMAIL,
      household_id: household,
      short_id: household ? short(household) : null,
      household_name: household ? (this.find(household)?.name ?? null) : null,
      detail,
    });
  }

  private row(house: Household) {
    return {
      id: house.id,
      short_id: short(house.id),
      name: house.name,
      phone: house.phone,
      kind: house.kind,
      status: house.status,
      whatsapp: house.whatsapp,
      google: house.google,
      joined_at: house.joined,
      agreed_at: house.kind === "pending" ? null : house.joined,
      last_active_at: house.lastActive,
      plan: house.plan,
      language: house.language,
    };
  }

  private detail(house: Household) {
    return {
      ...this.row(house),
      suspended_at: house.suspendedAt,
      deleted_at: house.deletedAt,
      last_message_at: house.lastActive,
      last_record_at: house.lastActive,
      google_email: house.google ? "asha.menon@example.test" : null,
      payer_email: house.plan === "active" ? "asha.pay@example.test" : null,
      payer_phone: null,
      plan_detail: {
        state: house.plan,
        trial_ends_at: house.plan === "trial" ? at(-20) : null,
        paid_through: house.paidThrough,
        renewal: house.renewal,
        next_charge_on: house.renewal === "autopay" && house.paidThrough ? house.paidThrough.slice(0, 10) : null,
        grace_until: null,
        product: house.id === adminIds.family && this.fund && this.fund.state !== "waiting" ? "home_fund" : "premium",
        at_home: house.id === adminIds.home,
      },
      home_fund_on: this.fund !== null,
      fund: this.fundOf(house),
      payments: this.payments.filter((payment) => payment.household_id === house.id),
      usage: { ai: 3, voice: 9, ai_limit: 20, voice_limit: 10 },
      records: house.kind === "pending" || house.status === "deleted" ? {} : { confirmed: 12, needs_review: 2 },
      dues: house.status === "deleted" ? {} : { upcoming: 1 },
      budgets: house.status === "deleted" ? 0 : 2,
      goal_set: house.kind === "self_serve" && house.status !== "deleted",
      imports: house.kind === "self_serve" ? [{ mode: "gmail", status: "completed", error_code: null, started_at: at(4), finished_at: at(4) }] : [],
      statements: [],
      gmail: null,
      whatsapp_state: house.whatsapp && house.status !== "deleted"
        ? { replies_on: house.id !== adminIds.paused, agreed_at: null, reminders: true, checkins: false, language: house.language, last_message_at: house.lastActive }
        : null,
      messages: house.id === adminIds.family
        ? { kept_from: at(4), declined_at: null, count: MESSAGES.length }
        : { kept_from: null, declined_at: house.id === adminIds.pilot ? at(2) : null, count: 0 },
      actions: [...allowed(house), ...this.fundActions(house)],
    };
  }

  private fundOf(house: Household) {
    const role = house.id === adminIds.family ? "payer" : house.id === adminIds.home ? "home" : null;
    if (!this.fund || !role) return null;
    const closed = this.fund.state === "closed" ? at(0) : null;
    const person = (id: string, name: string, side: "payer" | "home", joined: string) => ({
      household_id: id,
      short_id: short(id),
      name,
      role: side,
      joined_at: joined,
      left_at: closed,
    });
    const together = this.households.some((item) => item.id === adminIds.home);
    return {
      role,
      state: this.fund.state,
      source: "page",
      started_at: at(8),
      closed_at: closed,
      closed_by: this.fund.closedBy,
      free: this.fund.state === "included",
      people: [
        person(adminIds.family, "Asha Menon", "payer", at(8)),
        ...(together ? [person(adminIds.home, "Leela", "home", at(7))] : []),
      ],
      invites: [{ state: this.fund.invite, created_at: at(1), until: at(-6) }],
      shares_categories: together ? true : null,
      shares_entries: together ? false : null,
      low_messages: true,
      weekly_messages: true,
      last_weekly_at: together ? at(4) : null,
    };
  }

  private fundActions(house: Household): Action[] {
    const fund = this.fundOf(house);
    if (!fund || fund.state === "closed" || house.status !== "active") return [];
    return [
      ...(this.fund?.invite === "open" ? (["fund_invites_cancel"] as const) : []),
      fund.free ? "fund_exclude" : "fund_include",
      "fund_member_remove",
      "fund_close",
    ];
  }

  private actOnFund(house: Household, name: Action): FakeResponse {
    const fund = this.fund;
    if (!fund || !this.fundActions(house).includes(name)) return envelope(409, "action_not_allowed");
    if (name === "fund_invites_cancel") {
      fund.invite = "cancelled";
      this.record("fund_invites_cancelled", house.id);
    } else if (name === "fund_include" || name === "fund_exclude") {
      fund.state = name === "fund_include" ? "included" : "active";
      this.record("fund_included", house.id, { outcome: name === "fund_include" ? "on" : "off" });
    } else {
      const removed = name === "fund_member_remove";
      fund.state = "closed";
      fund.closedBy = removed ? (house.id === adminIds.home ? "home" : "payer") : "admin";
      this.record(removed ? "fund_member_removed" : "fund_closed", house.id);
    }
    return ok(this.detail(house));
  }

  private find(id: string) {
    return this.households.find((house) => house.id === id) ?? null;
  }

  private search(query: URLSearchParams) {
    const text = (query.get("q") ?? "").trim().toLowerCase();
    const digits = text.replace(/[\s+()-]/g, "");
    let found = this.households;
    if (text) {
      if (/^\d{10,}$/.test(digits)) {
        const number = digits.length === 10 ? `91${digits}` : digits;
        found = found.filter((house) => house.phone === number);
      } else {
        const id = /^[0-9a-f-]{4,36}$/.test(text) ? text.replace(/-/g, "").slice(0, 8) : null;
        found = found.filter(
          (house) => house.name?.toLowerCase().includes(text) || (id !== null && house.id.replace(/-/g, "").startsWith(id)),
        );
      }
    }
    const kind = query.get("kind");
    const status = query.get("status");
    const plan = query.get("plan");
    const active = Number(query.get("active") ?? 0);
    if (kind) found = found.filter((house) => house.kind === kind);
    if (status) found = found.filter((house) => house.status === status);
    if (plan) found = found.filter((house) => house.plan === plan);
    if (active) found = found.filter((house) => house.lastActive && Date.parse(NOW) - Date.parse(house.lastActive) <= active * DAY);
    const offset = Number(query.get("offset") ?? 0);
    const items = found.slice(offset, offset + 50).map((house) => this.row(house));
    return { items, total: found.length, offset, next_offset: offset + 50 < found.length ? offset + 50 : null };
  }

  private act(house: Household, action: string, body: Json): FakeResponse {
    const name = ({ "sign-out": "sign_out", suspend: "suspend", restore: "restore", erase: "erase", premium: "premium", "autopay/cancel": "autopay_cancel", "pay-link": "pay_link" } as Record<string, Action>)[action];
    const onFund = ({ "fund/cancel-invites": "fund_invites_cancel", "fund/include": "fund_include", "fund/exclude": "fund_exclude", "fund/remove": "fund_member_remove", "fund/close": "fund_close" } as Record<string, Action>)[action];
    if (onFund) return this.actOnFund(house, onFund);
    if (!name || !allowed(house).includes(name)) return envelope(409, "action_not_allowed");
    if (name === "erase") {
      if (body.confirm !== short(house.id)) return envelope(422, "confirmation_mismatch");
      this.record("household_erased", house.id, { via: house.kind });
      if (house.kind === "pending") this.households = this.households.filter((item) => item.id !== house.id);
      else if (house.kind === "pilot") Object.assign(house, { kind: "former_pilot", whatsapp: false });
      else Object.assign(house, { status: "deleted", deletedAt: NOW, whatsapp: false, google: false, name: null, phone: null });
      return ok({ done: true });
    }
    if (name === "pay_link") {
      this.record("pay_link_created", house.id);
      return ok({ url: "http://127.0.0.1:3032/pay#synthetic-pay-link" });
    }
    if (name === "premium") {
      const days = Number(body.days);
      if (!Number.isInteger(days) || days < 1 || days > 366) return envelope(422, "validation_error");
      Object.assign(house, { plan: "active", paidThrough: new Date(Date.parse(NOW) + days * DAY).toISOString() });
      this.record("premium_granted", house.id, { days });
    } else if (name === "suspend") {
      Object.assign(house, { status: "suspended", suspendedAt: NOW, renewal: house.renewal === "autopay" ? "off" : house.renewal });
      this.record("household_suspended", house.id);
    } else if (name === "restore") {
      Object.assign(house, { status: "active", suspendedAt: null });
      this.record("household_restored", house.id);
    } else if (name === "autopay_cancel") {
      house.renewal = "off";
      this.record("autopay_cancelled", house.id);
    } else {
      this.record("household_signed_out", house.id);
    }
    return ok(this.detail(house));
  }

  handle(request: FakeRequest, appOrigin: string): FakeResponse {
    const { method, path, query } = request;
    const body = (request.body ?? {}) as Json;
    if (method === "POST" && request.origin !== appOrigin) return envelope(403, "origin_not_allowed");
    if (path === "/api/v1/admin/login" && method === "POST") {
      const password = this.mustChange ? TEMPORARY_PASSWORD : ADMIN_PASSWORD;
      if (String(body.email ?? "").trim().toLowerCase() !== ADMIN_EMAIL || body.password !== password) {
        return envelope(401, "admin_login_failed");
      }
      this.signedIn = true;
      this.record("login", null);
      return ok({ email: ADMIN_EMAIL, must_change_password: this.mustChange });
    }
    if (!this.signedIn) return envelope(401, "admin_required");
    if (this.mustChange && !PASSWORD_ROUTES.has(path)) return envelope(403, "admin_password_change_required");
    let match: RegExpMatchArray | null;

    if (path === "/api/v1/admin/session") return ok({ email: ADMIN_EMAIL, must_change_password: this.mustChange });
    if (path === "/api/v1/admin/logout" && method === "POST") {
      this.signedIn = false;
      this.record("logout", null);
      return ok({ done: true });
    }
    if (path === "/api/v1/admin/password" && method === "POST") {
      const current = this.mustChange ? TEMPORARY_PASSWORD : ADMIN_PASSWORD;
      if (body.current !== current) return envelope(401, "admin_login_failed");
      const next = String(body.new ?? "");
      if (next.length < 12 || next.toLowerCase() === ADMIN_EMAIL) return envelope(422, "weak_password");
      this.mustChange = false;
      this.record("password_changed", null);
      return ok({ email: ADMIN_EMAIL, must_change_password: false });
    }
    if (path === "/api/v1/admin/overview") {
      const counts = (key: keyof Household) =>
        this.households.reduce<Record<string, number>>((all, house) => {
          if (house.status !== "active") return all;
          const value = String(house[key]);
          all[value] = (all[value] ?? 0) + 1;
          return all;
        }, {});
      const households = counts("kind");
      for (const house of this.households) if (house.status !== "active") households[house.status] = (households[house.status] ?? 0) + 1;
      return ok({
        billing_enabled: true,
        households,
        signups: this.signups(),
        active: { today: 1, week: 3, month: 4 },
        plans: counts("plan"),
        paid_this_month: 1,
        received_this_month_minor: 9900,
        open_payments: 1,
        usage_today: { ai: 14, voice: 6 },
        feedback_new: 2,
        deliveries_week: { delivered: 31, read: 18, failed: 1 },
        imports_week: { completed: 2 },
      });
    }
    if (path === "/api/v1/admin/system") {
      return ok({
        environment: "production",
        release: "1eadf04c0ffee",
        database: "connected",
        schema_status: "current",
        schema_head: "0014_admin",
        flags: { signup_enabled: true, whatsapp_enabled: true, billing_enabled: true, billing_checkout_enabled: false, billing_owner_included: true, triage_enabled: false, statement_import_enabled: false, gmail_for_new_accounts: false },
        limits: { signup_limit: 100, session_days: 30, daily_ai_limit: 20, daily_voice_limit: 10, admin_session_hours: 8 },
        providers: { assistant: "configured", transcription: "configured", english_hindi_speech: "configured", malayalam_speech: "missing", gmail: "configured", whatsapp: "configured", fast_decisions: "off", razorpay: "configured", email: "configured" },
        razorpay_mode: "live",
        active_imports: 0,
        open_payments: 1,
        health: [
          { name: "replies", state: "ok", since: "2026-12-24T00:00:00Z", checked_at: "2026-12-24T04:44:00Z", last_ok_at: "2026-12-24T04:40:00Z", expires_at: null, failures: null },
          { name: "token", state: "soon", since: "2026-12-24T00:00:00Z", checked_at: "2026-12-24T04:44:00Z", last_ok_at: null, expires_at: "2027-01-04T05:00:00Z", failures: null },
          { name: "evening", state: "failing", since: "2026-12-23T14:30:00Z", checked_at: "2026-12-24T04:44:00Z", last_ok_at: "2026-12-22T15:00:00Z", expires_at: null, failures: null },
          { name: "backup", state: "off", since: null, checked_at: null, last_ok_at: null, expires_at: null, failures: null },
          { name: "voice", state: "soon", since: "2026-12-24T04:10:00Z", checked_at: "2026-12-24T04:44:00Z", last_ok_at: "2026-12-24T03:55:00Z", expires_at: null, failures: 3 },
          { name: "entries", state: "ok", since: "2026-12-24T00:00:00Z", checked_at: "2026-12-24T04:44:00Z", last_ok_at: "2026-12-24T04:44:00Z", expires_at: null, failures: null },
          { name: "places", state: "ok", since: "2026-12-24T00:00:00Z", checked_at: "2026-12-24T04:44:00Z", last_ok_at: null, expires_at: null, failures: null, left: 802 },
        ],
        watch_running: true,
        warnings_by_email: true,
      });
    }
    if (path === "/api/v1/admin/households") return ok(this.search(query));
    if ((match = path.match(/^\/api\/v1\/admin\/households\/([0-9a-f-]{36})$/))) {
      const house = this.find(match[1] ?? "");
      return house ? ok(this.detail(house)) : envelope(404, "not_found");
    }
    if ((match = path.match(/^\/api\/v1\/admin\/households\/([0-9a-f-]{36})\/messages$/)) && method === "GET") {
      const house = this.find(match[1] ?? "");
      if (!house) return envelope(404, "not_found");
      if (!query.get("before")) this.record("messages_viewed", house.id);
      const kept = house.id === adminIds.family;
      return ok({
        kept_from: kept ? at(4) : null,
        declined_at: house.id === adminIds.pilot ? at(2) : null,
        items: kept ? MESSAGES : [],
        next_before: null,
      });
    }
    if ((match = path.match(/^\/api\/v1\/admin\/messages\/([0-9a-f-]{36})\/media$/)) && method === "GET") {
      if (match[1] !== adminIds.voice && match[1] !== adminIds.photo) return envelope(404, "not_found");
      this.record("media_opened", adminIds.family);
      return match[1] === adminIds.voice
        ? { status: 200, headers: { "content-type": "audio/mpeg" }, raw: readFileSync(new URL("../fixtures/synthetic-tone.mp3", import.meta.url)) }
        : { status: 200, headers: { "content-type": "image/png" }, raw: PIXEL };
    }
    if ((match = path.match(/^\/api\/v1\/admin\/households\/([0-9a-f-]{36})\/(.+)$/)) && method === "POST") {
      const house = this.find(match[1] ?? "");
      return house ? this.act(house, match[2] ?? "", body) : envelope(404, "not_found");
    }
    if (path === "/api/v1/admin/payments") {
      const status = query.get("status");
      const items = this.payments.filter((payment) => !status || payment.status === status);
      return ok({ items, total: items.length, offset: 0, next_offset: null });
    }
    if ((match = path.match(/^\/api\/v1\/admin\/payments\/([0-9a-f-]{36})\/reconcile$/)) && method === "POST") {
      const payment = this.payments.find((item) => item.id === match?.[1]);
      if (!payment) return envelope(404, "not_found");
      Object.assign(payment, { status: "paid", provider_reference: "403993715500000001", covers_to: at(-30) });
      this.record("payment_reconciled", String(payment.household_id), { payment: String(payment.id) });
      return ok(payment);
    }
    if (path === "/api/v1/admin/growth") return ok(growthFor(query.get("period"), this.fund !== null));
    if (path === "/api/v1/admin/signups") return ok(this.signups());
    if (path === "/api/v1/admin/signups/tidy" && method === "POST") {
      this.record("signups_tidied", null, { removed: this.stalePending });
      this.stalePending = 0;
      return ok(this.signups());
    }
    if (path === "/api/v1/admin/admins" && method === "GET") return ok(this.admins);
    if (path === "/api/v1/admin/admins" && method === "POST") {
      const email = String(body.email ?? "").trim().toLowerCase();
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(email)) return envelope(422, "invalid_contact");
      if (this.admins.some((admin) => admin.email === email)) return envelope(409, "admin_exists");
      const id = uuid("70000000", this.admins.length + 1);
      this.admins.push({ id, email, active: true, must_change_password: true, last_login_at: null, created_at: NOW, you: false });
      this.record("admin_created", null, { admin: id });
      return ok({ email, temporary_password: TEMPORARY_PASSWORD });
    }
    if ((match = path.match(/^\/api\/v1\/admin\/admins\/([0-9a-f-]{36})\/disable$/)) && method === "POST") {
      const admin = this.admins.find((item) => item.id === match?.[1]);
      if (!admin) return envelope(404, "not_found");
      if (admin.you) return envelope(409, "action_not_allowed");
      admin.active = false;
      this.record("admin_disabled", null, { admin: String(admin.id) });
      return ok(this.admins);
    }
    if (path === "/api/v1/admin/sessions") return ok(this.sessions);
    if (path === "/api/v1/admin/sessions/sign-out-others" && method === "POST") {
      const removed = this.sessions.length - 1;
      this.sessions = this.sessions.filter((row) => row.current);
      this.record("sessions_revoked", null, { removed });
      return ok(this.sessions);
    }
    if (path === "/api/v1/admin/audit") {
      const offset = Number(query.get("offset") ?? 0);
      return ok({ items: this.audit.slice(offset, offset + 50), total: this.audit.length, offset, next_offset: offset + 50 < this.audit.length ? offset + 50 : null });
    }
    return envelope(404, "not_found");
  }

  private signups() {
    return {
      enabled: true,
      open: true,
      agreed: 84,
      pending: 3,
      limit: 100,
      waitlist: 0,
      waitlist_languages: {},
      oldest_waiting_since: null,
      stale_pending: this.stalePending,
    };
  }
}
