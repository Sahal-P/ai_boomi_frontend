import { z } from "zod";
import type { RecordFile } from "./exports.ts";
import { ApiError, apiFetch, failure, jsonBody, query, requestJson } from "./http.ts";
import { categorySchema, categoryTotalSchema, periodQuery, type Period } from "./money.ts";

// The Home Fund (docs/home-fund-round/contract.md). Every answer is what this person may see:
// nothing private to the other one is in it, so nothing here has to be hidden again.

const integer = z.number().int().safe();
const minor = integer.nonnegative();
const day = z.iso.date();
export const fundRoleSchema = z.enum(["payer", "home"]);
export type FundRole = z.infer<typeof fundRoleSchema>;

const topupSchema = z.object({
  id: z.uuid(),
  day,
  amount_minor: integer.positive(),
  /** "2,000 AED": what was sent abroad, as a note beside the rupees. */
  foreign: z.string().max(40).nullable(),
  mine: z.boolean(),
  /** FinBoy asked whether it is money already added; it isn't counted until answered. */
  waiting: z.boolean(),
});
export type FundTopup = z.infer<typeof topupSchema>;

const entrySchema = z.object({
  day,
  payee: z.string().max(200).nullable(),
  category: categorySchema,
  amount_minor: integer.positive(),
  money_back: z.boolean(),
});
export type FundEntry = z.infer<typeof entrySchema>;

export const fundSchema = z.object({
  role: fundRoleSchema,
  /** The other person is here. */
  joined: z.boolean(),
  /** The payer's side waits for their AutoPay; never true for the person at home. */
  paused: z.boolean(),
  my_name: z.string().max(60).nullable(),
  other_name: z.string().max(60).nullable(),
  started_on: day,
  balance: z
    .object({ added_minor: minor, spent_minor: integer, left_minor: integer, known: z.boolean() })
    .nullable(),
  days_left: integer.nonnegative().nullable(),
  low: z.object({ limit_minor: integer.positive().nullable(), automatic: z.boolean(), low: z.boolean() }).nullable(),
  period: z
    .object({
      start: day,
      end: day,
      added_minor: minor,
      spent_minor: integer,
      /** Null when the home keeps its category totals to itself. */
      categories: z.array(categoryTotalSchema).max(40).nullable(),
    })
    .nullable(),
  months: z.array(z.object({ start: day, added_minor: minor, spent_minor: integer })).max(12),
  topups: z.array(topupSchema).max(100),
  /** Null unless the home shares each entry. */
  entries: z.array(entrySchema).max(500).nullable(),
  shares: z.object({ categories: z.boolean(), entries: z.boolean() }),
  messages: z.object({ low: z.boolean(), weekly: z.boolean() }).nullable(),
  invite: z.object({ expires_at: z.iso.datetime({ offset: true }) }).nullable(),
  plan: z
    .object({
      state: z.enum(["included", "trial", "active", "grace", "preview", "paused"]),
      start_due: z.boolean(),
    })
    .nullable(),
});
export type Fund = z.infer<typeof fundSchema>;

export const fundPageSchema = z.object({
  fund: fundSchema.nullable(),
  /** The other person ended the last one lately. */
  ended: z.object({ on: day, by_payer: z.boolean(), by_finboy: z.boolean().default(false) }).nullable(),
  can_invite: z.boolean(),
});
export type FundPage = z.infer<typeof fundPageSchema>;

const PATH = "/api/v1/fund";

export const getFund = (period: Period, signal?: AbortSignal) =>
  requestJson(`${PATH}${query(periodQuery(period))}`, fundPageSchema, { signal });

export const startFund = (role: FundRole, name: string) =>
  requestJson(PATH, fundPageSchema, { method: "POST", ...jsonBody({ role, name }) });

export type FundLanguage = "en" | "hi" | "ml";
export const fundInvitationSchema = z.object({
  /** Opens WhatsApp's own contact list with the message ready to send. */
  url: z.string().regex(/^https:\/\/wa\.me\/\?text=[A-Za-z0-9%._~-]+$/),
  message: z.string().min(1).max(1_000),
  expires_on: day,
});
export type FundInvitation = z.infer<typeof fundInvitationSchema>;

/** A new one-time invitation. Its link is in this answer only; FinBoy keeps no copy of the code. */
export const inviteToFund = (language: FundLanguage) =>
  requestJson(`${PATH}/invite`, fundInvitationSchema, { method: "POST", ...jsonBody({ language }) });

export const cancelInvitations = () =>
  requestJson(`${PATH}/invite/cancel`, fundPageSchema, { method: "POST" });

export const renameInFund = (name: string) =>
  requestJson(`${PATH}/name`, fundPageSchema, { method: "PATCH", ...jsonBody({ name }) });

export const CURRENCIES = [
  "AED", "SAR", "QAR", "KWD", "BHD", "OMR", "USD", "GBP", "EUR", "CAD", "AUD", "NZD", "SGD", "MYR",
] as const;
export type Currency = (typeof CURRENCIES)[number];

export type MoneySent = {
  amount_minor: number;
  day: string;
  foreign_amount?: string;
  foreign_currency?: string;
};
export const moneyAddedSchema = z.object({
  topup_id: z.uuid(),
  /** The other person already added the same rupees around then: it waits for an answer. */
  same_as: z.object({ day, amount_minor: integer.positive() }).nullable(),
  page: fundPageSchema,
});
export type MoneyAdded = z.infer<typeof moneyAddedSchema>;

export const addMoney = (money: MoneySent) =>
  requestJson(`${PATH}/topups`, moneyAddedSchema, { method: "POST", ...jsonBody(money) });

export type MoneyChange = { amount_minor: number } | { action: "remove" | "restore" | "same" | "both" };
export const changeMoney = (id: string, change: MoneyChange) =>
  requestJson(`${PATH}/topups/${id}`, fundPageSchema, { method: "PATCH", ...jsonBody(change) });

export type FundSettings = {
  low_alerts?: boolean;
  weekly?: boolean;
  low_minor?: number;
  low_automatic?: true;
  shares_categories?: boolean;
  shares_entries?: boolean;
};
export const changeFund = (settings: FundSettings) =>
  requestJson(`${PATH}/settings`, fundPageSchema, { method: "PATCH", ...jsonBody(settings) });

export const leaveFund = () =>
  requestJson(
    `${PATH}/leave`,
    z.object({ page: fundPageSchema, autopay: z.enum(["off", "stopping"]).nullable() }),
    // Stopping AutoPay asks Razorpay, which can take a few seconds.
    { method: "POST", timeoutMs: 30_000 },
  );

/** Whether one of the home's own entries is paid from the fund, or private. */
export const keepPrivate = (transactionId: string, value: boolean) =>
  requestJson(`${PATH}/entries/${transactionId}`, z.object({ home_fund: z.enum(["paid", "private"]) }), {
    method: "PATCH",
    ...jsonBody({ private: value }),
  });

const XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

/** The month as an Excel file with the page's own totals; made on request, kept nowhere. */
export async function getFundFile(period: Period): Promise<RecordFile> {
  const response = await apiFetch(`${PATH}/export${query(periodQuery(period))}`, {
    headers: { Accept: XLSX },
    timeoutMs: 60_000,
  });
  if (!response.ok) throw await failure(response);
  if (response.headers.get("content-type")?.split(";")[0] !== XLSX) {
    throw new ApiError("FinBoy received an unexpected response.", response.status, { kind: "invalid_response" });
  }
  const disposition = response.headers.get("content-disposition") ?? "";
  const named = /filename="?(finboy-home-fund-\d{4}-\d{2}\.xlsx)"?/.exec(disposition)?.[1];
  return { blob: await response.blob(), filename: named ?? "finboy-home-fund.xlsx" };
}
