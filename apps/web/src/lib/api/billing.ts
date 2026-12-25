import { z } from "zod";
import { apiFetch, jsonBody, requestJson } from "./http.ts";

const instant = z.iso.datetime({ offset: true });

export const planSchema = z.object({
  state: z.enum(["included", "trial", "active", "grace", "free"]),
  premium: z.boolean(),
  trial_ends_at: instant.nullable(),
  paid_through: instant.nullable(),
  renewal: z.enum(["manual", "autopay", "off"]).nullable(),
  next_charge_on: z.iso.date().nullable(),
  grace_until: instant.nullable(),
  // Null for someone at home in a Home Fund: they are never shown a price.
  price_minor: z.number().int().positive().nullable(),
  awaiting_trial: z.boolean().optional(),
  // What the household pays for: Premium, or a Home Fund, which includes it for both people.
  product: z.enum(["premium", "home_fund"]).default("premium"),
  period: z.enum(["month", "year"]).default("month"),
  at_home: z.boolean().default(false),
  pays_home: z.boolean().default(false),
  can_pay: z.boolean(),
  autopay_status: z.enum(["created", "authenticated", "active", "pending", "halted", "paused", "resumed"]).nullable().default(null),
});
export type Plan = z.infer<typeof planSchema>;

const checkoutSchema = z.object({
  checkout_id: z.uuid(),
  key_id: z.string().regex(/^rzp_(test|live)_[A-Za-z0-9]+$/),
  subscription_id: z.string().regex(/^sub_[A-Za-z0-9]{1,40}$/),
  first_charge_at: instant.nullable(),
  prefill_contact: z.string().regex(/^\+[1-9]\d{6,14}$/).nullish(),
});
export type Checkout = z.infer<typeof checkoutSchema>;

const receiptSchema = z.object({
  status: z.enum(["started", "scheduled", "pending", "paid", "failed", "abandoned", "cancelled"]),
  first_charge_at: instant.nullable().default(null),
  covers_to: instant.nullable(),
  autopay: z.boolean(),
  trial_started: z.boolean().optional(),
  home_fund: z.boolean().default(false),
});
export type Receipt = z.infer<typeof receiptSchema>;

const paymentSchema = z.object({
  id: z.uuid(),
  kind: z.enum(["checkout", "renewal"]),
  status: z.enum(["pending", "paid", "failed"]),
  amount_minor: z.number().int().positive(),
  mode: z.string().max(12).nullable(),
  autopay: z.boolean(),
  covers_from: instant.nullable(),
  covers_to: instant.nullable(),
  created_at: instant,
});
export type Payment = z.infer<typeof paymentSchema>;

/** A Home Fund's price and first payment date, as shown to the person who pays for it. */
const fundOfferSchema = z.object({
  token: z.string().min(1).max(512),
  expires_at: instant,
  free_month: z.boolean(),
  // Null: the first payment is taken at once.
  first_charge_at: instant.nullable(),
  month_minor: z.number().int().positive(),
  year_minor: z.number().int().positive(),
});
export type FundOffer = z.infer<typeof fundOfferSchema>;
export type FundProduct = "fund_month" | "fund_year";
export type FundChoice = { product: FundProduct; offer: FundOffer };

const linkSchema = z.object({
  language: z.enum(["en", "hi", "ml"]),
  can_prefill_whatsapp: z.boolean().optional(),
  trial_offer: z.object({ token: z.string(), expires_at: instant, first_charge_at: instant }).nullish(),
  fund_offer: fundOfferSchema.nullish(),
  plan: planSchema,
  whatsapp_number: z
    .string()
    .regex(/^[0-9]{7,20}$/)
    .nullable(),
});
export type PayLink = z.infer<typeof linkSchema>;

/** Fixed codes for how a trial set-up went (docs/trial-setup-round/contract.md). */
export type FailureCode = "cancelled" | "declined" | "timed_out" | "pin" | "funds" | "other";
export type StopReason = "app" | "amount" | "autopay" | "later";
export type TrialStep =
  | { step: "closed" }
  | { step: "failed"; failure: FailureCode }
  | { step: "stopped"; reason: StopReason };

export type Confirmation = {
  checkout_id: string;
  razorpay_subscription_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
};

const chosen = (fund?: FundChoice) => (fund ? { product: fund.product, fund_offer: fund.offer.token } : {});

export const startCheckout = (fund?: FundChoice) =>
  requestJson("/api/v1/billing/checkout", checkoutSchema, {
    method: "POST", ...jsonBody({ provider: "razorpay", ...chosen(fund) }),
  });

/** Null unless the signed-in person pays for a Home Fund that isn't on AutoPay yet. */
export const getFundOffer = (signal?: AbortSignal) =>
  requestJson("/api/v1/billing/fund-offer", fundOfferSchema.nullable(), { signal });

export const confirmCheckout = (confirmation: Confirmation, token?: string) =>
  requestJson(token ? "/api/v1/billing/link/checkout/confirm" : "/api/v1/billing/checkout/confirm",
    receiptSchema, { method: "POST", ...jsonBody({ ...confirmation, ...(token ? { token } : {}) }), timeoutMs: 15_000 });

export const getReceipt = (paymentId: string, signal?: AbortSignal) =>
  requestJson("/api/v1/billing/receipt", receiptSchema, {
    method: "POST",
    ...jsonBody({ payment_id: paymentId }),
    signal,
  });

export const listPayments = (signal?: AbortSignal) =>
  requestJson("/api/v1/billing/payments", z.object({ payments: z.array(paymentSchema).max(24) }), { signal });

export const cancelAutopay = () =>
  requestJson("/api/v1/billing/autopay/cancel", planSchema, { method: "POST", timeoutMs: 20_000 });

export const getPayLink = (token: string, signal?: AbortSignal) =>
  requestJson("/api/v1/billing/link", linkSchema, { method: "POST", ...jsonBody({ token }), signal });

export const startLinkCheckout = (token: string, prefillWhatsApp = false, trialOffer?: string, fund?: FundChoice) =>
  requestJson("/api/v1/billing/link/checkout", checkoutSchema, {
    method: "POST",
    ...jsonBody({ token, provider: "razorpay", ...(prefillWhatsApp ? { prefill_whatsapp: true } : {}), ...(trialOffer ? { trial_offer: trialOffer } : {}), ...chosen(fund) }),
  });

/** What happened in Razorpay's window. `keepalive` lets it finish as the page goes; never throws. */
export function reportTrialStep(token: string, step: TrialStep): void {
  void apiFetch("/api/v1/billing/link/step", { method: "POST", keepalive: true, ...jsonBody({ token, ...step }) }).catch(
    () => undefined,
  );
}
