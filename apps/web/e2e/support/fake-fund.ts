/**
 * TEST-ONLY double of the Home Fund's page (docs/home-fund-round/contract.md) on 25 Nov 2026, the
 * day the plan specs use. It adds up its own invented money, so a change on the page changes the
 * figures the way the API's would. Never imported by application code.
 */

type Json = Record<string, unknown>;
type Answer = { status: number; headers?: Record<string, string>; body?: unknown; raw?: string };

export type FundScenario =
  | "none" // nobody has started one; FinBoy may mention it
  | "quiet" // the feature is on, but FinBoy doesn't bring it up
  | "invited" // a payer waiting for the family
  | "home-invited" // a family waiting for the payer
  | "payer-empty" // joined, nothing added or spent
  | "payer"
  | "low"
  | "below"
  | "preview" // the free look, with the card due
  | "paused"
  | "same" // both added the same money
  | "shared" // the family shares each entry
  | "hidden" // the family hides its categories
  | "home"
  | "home-empty"
  | "payer-ended" // the family left
  | "home-ended"; // the payer closed it

export const FUND_TODAY = "2026-11-25";
const MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"];
const uuid = (index: number) => `f0000000-0000-4000-8000-${index.toString(16).padStart(12, "0")}`;
const error = (status: number, code: string): Answer => ({
  status,
  body: { error: { code, message: "The requested task could not be completed.", request_id: "f0000000-0000-4000-8000-ffffffffffff" } },
});

type Topup = { id: string; day: string; amount: number; foreign: string | null; by: "payer" | "home"; status: "counted" | "asked" | "removed" };
type Spend = { day: string; payee: string | null; category: string; amount: number; back?: boolean };

const NOVEMBER: Spend[] = [
  { day: "2026-11-24", payee: "Lulu Hypermarket", category: "groceries", amount: 285000 },
  { day: "2026-11-22", payee: "City Medicals", category: "health", amount: 520000 },
  { day: "2026-11-19", payee: "KSEB", category: "utilities", amount: 435000 },
  { day: "2026-11-15", payee: "Fish market", category: "groceries", amount: 410000 },
  { day: "2026-11-12", payee: null, category: "food_dining", amount: 190000 },
  { day: "2026-11-10", payee: "School", category: "education", amount: 360000 },
  { day: "2026-11-08", payee: "Auto", category: "transport", amount: 110000 },
  { day: "2026-11-05", payee: "Rent", category: "rent", amount: 1800000 },
  { day: "2026-11-02", payee: "Asha Stores", category: "groceries", amount: 450000 },
];
const EARLIER: Spend[] = [
  { day: "2026-10-20", payee: null, category: "groceries", amount: 3040000 },
  { day: "2026-10-05", payee: "Rent", category: "rent", amount: 1800000 },
  { day: "2026-10-11", payee: "City Medicals", category: "health", amount: 3000000 },
  { day: "2026-09-30", payee: "Asha Stores", category: "groceries", amount: 280000 },
];
const TOPUPS: Topup[] = [
  { id: uuid(1), day: "2026-11-03", amount: 4600000, foreign: "2,000 AED", by: "payer", status: "counted" },
  { id: uuid(2), day: "2026-10-19", amount: 1000000, foreign: null, by: "home", status: "counted" },
  { id: uuid(3), day: "2026-10-04", amount: 4500000, foreign: "1,960 AED", by: "payer", status: "counted" },
  { id: uuid(4), day: "2026-09-30", amount: 4000000, foreign: null, by: "payer", status: "counted" },
];

export class FakeFund {
  role: "payer" | "home" | null;
  offered: boolean;
  joined = true;
  myName: string | null = "Arjun";
  otherName: string | null = "Amma";
  topups: Topup[] = [];
  spent: Spend[] = [];
  shares = { categories: true, entries: false };
  messages = { low: true, weekly: true };
  limit: number | null = null;
  invited: string | null = null;
  paused = false;
  plan: { state: string; start_due: boolean } = { state: "trial", start_due: false };
  ended: { on: string; by_payer: boolean } | null = null;
  /** What closing says about AutoPay. */
  autopay: "off" | "stopping" | null = "off";
  private counter = 100;

  constructor(name: FundScenario) {
    const home = name.startsWith("home");
    this.offered = name !== "quiet";
    this.role = ["none", "quiet", "payer-ended", "home-ended"].includes(name) ? null : home ? "home" : "payer";
    if (home) [this.myName, this.otherName] = ["Amma", "Arjun"];
    if (name === "payer-ended") this.ended = { on: "2026-11-20", by_payer: false };
    if (name === "home-ended") this.ended = { on: "2026-11-20", by_payer: true };
    if (!this.role) return;
    if (name === "invited" || name === "home-invited") {
      this.joined = false;
      this.otherName = null;
      this.invited = name === "invited" ? "2026-12-01T10:00:00+05:30" : null;
      this.plan = { state: "preview", start_due: false };
      return;
    }
    if (name === "payer-empty" || name === "home-empty") {
      this.plan = { state: "preview", start_due: false };
      return;
    }
    this.topups = TOPUPS.map((item) => ({ ...item }));
    this.spent = [...NOVEMBER, ...EARLIER].map((item) => ({ ...item }));
    if (name === "low") this.spent.unshift({ day: "2026-11-25", payee: "Hardware shop", category: "shopping", amount: 580000 });
    if (name === "below") this.spent.unshift({ day: "2026-11-25", payee: "Hospital", category: "health", amount: 1540000 });
    if (name === "preview") {
      this.plan = { state: "preview", start_due: true };
      this.spent = this.spent.slice(0, 4);
    }
    if (name === "paused") {
      this.paused = true;
      this.plan = { state: "paused", start_due: true };
    }
    if (name === "shared") this.shares.entries = true;
    if (name === "hidden") this.shares.categories = false;
    if (name === "same") {
      this.topups.unshift({ id: uuid(9), day: "2026-11-04", amount: 1000000, foreign: null, by: "payer", status: "asked" });
      this.topups[2] = { id: uuid(2), day: "2026-11-04", amount: 1000000, foreign: null, by: "home", status: "counted" };
    }
  }

  get session() {
    return { role: this.role, offered: this.offered };
  }

  private get counted() {
    return this.topups.filter((item) => item.status === "counted");
  }

  private sum(rows: { amount: number; back?: boolean }[]) {
    return rows.reduce((total, row) => total + (row.back ? -row.amount : row.amount), 0);
  }

  get left() {
    return this.sum(this.counted) - this.sum(this.spent);
  }

  private view(query: URLSearchParams) {
    if (!this.role) return null;
    const mine = this.role;
    const month =
      query.get("period") === "month" ? `${query.get("year")}-${String(query.get("month")).padStart(2, "0")}` : FUND_TODAY.slice(0, 7);
    const during = this.spent.filter((item) => item.day.startsWith(month));
    const categories = new Map<string, { amount: number; count: number }>();
    for (const item of during) {
      const total = categories.get(item.category) ?? { amount: 0, count: 0 };
      categories.set(item.category, { amount: total.amount + (item.back ? -item.amount : item.amount), count: total.count + 1 });
    }
    const known = this.counted.length > 0;
    const last = [...this.counted].sort((a, b) => b.day.localeCompare(a.day))[0];
    const limit = this.limit ?? (last ? Math.min(Math.floor(last.amount / 5), 1_000_000) : null);
    const shown = this.topups
      .filter((item) => item.status !== "removed" && (!this.paused || item.by === mine))
      .sort((a, b) => b.day.localeCompare(a.day));
    const hidden = this.paused;
    const [year = 2026, number = 11] = month.split("-").map(Number);
    return {
      role: mine,
      joined: this.joined,
      paused: this.paused,
      my_name: this.myName,
      other_name: this.otherName,
      started_on: "2026-09-28",
      balance: hidden
        ? null
        : { added_minor: this.sum(this.counted), spent_minor: this.sum(this.spent), left_minor: this.left, known },
      days_left: hidden || !known || this.left <= 0 || this.spent.length < 3 ? null : Math.min(90, Math.max(1, Math.floor(this.left / 285_000))),
      low: hidden ? null : { limit_minor: limit, automatic: this.limit === null, low: limit !== null && known && this.left <= limit },
      period: hidden
        ? null
        : {
            start: `${month}-01`,
            end: `${month}-${new Date(Date.UTC(year, number, 0)).getUTCDate()}`,
            added_minor: this.sum(this.counted.filter((item) => item.day.startsWith(month))),
            spent_minor: this.sum(during),
            categories:
              mine === "home" || this.shares.categories
                ? [...categories]
                    .map(([category, total]) => ({ category, amount_minor: total.amount, currency: "INR", transaction_count: total.count }))
                    .sort((a, b) => b.amount_minor - a.amount_minor)
                : null,
          },
      months: hidden
        ? []
        : MONTHS.map((item) => ({
            start: `${item}-01`,
            added_minor: this.sum(this.counted.filter((row) => row.day.startsWith(item))),
            spent_minor: this.sum(this.spent.filter((row) => row.day.startsWith(item))),
          })),
      topups: shown.map((item) => ({
        id: item.id,
        day: item.day,
        amount_minor: item.amount,
        foreign: item.foreign,
        mine: item.by === mine,
        waiting: item.status === "asked",
      })),
      entries:
        mine === "payer" && !hidden && this.shares.entries
          ? during.map((item) => ({ day: item.day, payee: item.payee, category: item.category, amount_minor: item.amount, money_back: item.back ?? false }))
          : null,
      shares: this.shares,
      messages: mine === "payer" ? this.messages : null,
      invite: !this.joined && this.invited ? { expires_at: this.invited } : null,
      plan: mine === "payer" ? this.plan : null,
    };
  }

  page(query = new URLSearchParams()) {
    return { fund: this.view(query), ended: this.role ? null : this.ended, can_invite: true };
  }

  /** Spending saved from quick add, or an entry taken in or out of the fund. */
  record(item: Spend) {
    this.spent.unshift(item);
  }

  handle(method: string, path: string, query: URLSearchParams, body: Json): Answer {
    const ok = (value: unknown): Answer => ({ status: 200, body: value });
    const route = path.replace("/api/v1/fund", "");
    if (route === "" && method === "GET") return ok(this.page(query));
    if (route === "" && method === "POST") {
      if (this.role) return error(409, "in_a_fund");
      this.role = body.role === "home" ? "home" : "payer";
      this.myName = String(body.name);
      this.joined = false;
      this.otherName = this.ended = null;
      this.plan = { state: "preview", start_due: false };
      return ok(this.page());
    }
    if (!this.role) return error(409, "fund_closed");
    if (route === "/invite") {
      if (this.joined) return error(409, "fund_full");
      this.invited = "2026-12-02T10:00:00+05:30";
      const message: Record<string, string> = {
        en: "🏠 I've started a Home Fund on FinBoy, so we both know how much is left at home. Tap to join:",
        hi: "🏠 मैंने FinBoy पर होम फंड शुरू किया है, ताकि घर का कितना पैसा बचा है यह हम दोनों को पता रहे। जुड़ने के लिए दबाइए:",
        ml: "🏠 ഞാൻ FinBoy-ൽ ഒരു ഹോം ഫണ്ട് തുടങ്ങി. വീട്ടിലെ പണം എത്ര ബാക്കിയുണ്ടെന്ന് ഇനി നമുക്ക് രണ്ടുപേർക്കും അറിയാം. ചേരാൻ ഇവിടെ അമർത്തൂ:",
      };
      const text = `${message[String(body.language)]} https://wa.me/919000000099?text=Join%20Home%20Fund%20K7Q2M-XP4RT`;
      return ok({ url: `https://wa.me/?text=${encodeURIComponent(text).replace(/[!'()*]/g, (c) => `%${c.charCodeAt(0).toString(16)}`)}`, message: text, expires_on: "2026-12-02" });
    }
    if (route === "/invite/cancel") {
      this.invited = null;
      return ok(this.page());
    }
    if (route === "/name") {
      this.myName = String(body.name);
      return ok(this.page());
    }
    if (route === "/topups" && method === "POST") {
      const day = String(body.day);
      const amount = Number(body.amount_minor);
      const twin = this.counted.find((item) => item.by !== this.role && item.amount === amount && Math.abs(Date.parse(item.day) - Date.parse(day)) <= 3 * 86_400_000);
      const foreign = body.foreign_amount ? `${Number(body.foreign_amount).toLocaleString("en-US")} ${String(body.foreign_currency)}` : null;
      const row: Topup = { id: uuid(this.counter++), day, amount, foreign, by: this.role, status: twin ? "asked" : "counted" };
      this.topups.push(row);
      return ok({ topup_id: row.id, same_as: twin ? { day: twin.day, amount_minor: amount } : null, page: this.page() });
    }
    const topup = /^\/topups\/(.+)$/.exec(route);
    if (topup && method === "PATCH") {
      const row = this.topups.find((item) => item.id === topup[1] && item.by === this.role);
      if (!row) return error(404, "not_found");
      if (body.amount_minor) row.amount = Number(body.amount_minor);
      else row.status = body.action === "remove" || body.action === "same" ? "removed" : "counted";
      return ok(this.page());
    }
    if (route === "/settings") {
      if ("low_alerts" in body) this.messages.low = body.low_alerts === true;
      if ("weekly" in body) this.messages.weekly = body.weekly === true;
      if ("low_minor" in body) this.limit = Number(body.low_minor);
      if (body.low_automatic) this.limit = null;
      if ("shares_categories" in body) this.shares.categories = body.shares_categories === true;
      if ("shares_entries" in body) this.shares.entries = body.shares_entries === true;
      return ok(this.page());
    }
    if (route === "/leave") {
      const payer = this.role === "payer";
      this.role = null;
      return ok({ page: this.page(), autopay: payer ? this.autopay : null });
    }
    if (route === "/export") {
      return {
        status: 200,
        headers: {
          "content-type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
          "content-disposition": 'attachment; filename="finboy-home-fund-2026-11.xlsx"',
        },
        raw: "synthetic workbook",
      };
    }
    return error(404, "not_found");
  }
}
