import { z } from "zod";
import { jsonBody, requestJson } from "./http.ts";
import { categorySchema } from "./money.ts";

const day = z.iso.date();

export const entryPreviewSchema = z.object({
  // home_fund (money sent home) and cash (from an ATM) only for someone in a Home Fund.
  kind: z.enum(["spent", "received", "due", "question", "unclear", "home_fund", "cash"]),
  amount_minor: z.number().int().positive().nullable(),
  counterparty: z.string().max(80).nullable(),
  category: categorySchema,
  day: day.nullable(),
  due_date: day.nullable(),
  label: z.string().max(80).nullable(),
  /** They said "personal": not from the Home Fund. */
  private: z.boolean().default(false),
  sent_home: z
    .object({
      amount_minor: z.number().int().positive().nullable(),
      day,
      foreign_amount: z.string().max(20).nullable(),
      foreign_currency: z.string().length(3).nullable(),
    })
    .nullable()
    .default(null),
});
export type EntryPreview = z.infer<typeof entryPreviewSchema>;

export type EntryFields = {
  kind: "spent" | "received" | "due";
  amount_minor: number;
  counterparty: string | null;
  category: EntryPreview["category"];
  day: string | null;
  due_date: string | null;
  label: string | null;
  /** At home in a Home Fund: not paid from it, and the other person never sees it. */
  private?: boolean;
};

export const entrySavedSchema = z.object({
  kind: z.enum(["record", "due"]),
  transaction_id: z.uuid().nullable(),
  decision_id: z.uuid().nullable(),
  obligation_id: z.uuid().nullable(),
  data_version: z.string().min(1),
});
export type EntrySaved = z.infer<typeof entrySavedSchema>;

/** Reads one sentence; nothing is stored until Save. */
export const previewEntry = (text: string, signal?: AbortSignal) =>
  requestJson("/api/v1/entries/preview", entryPreviewSchema, {
    method: "POST",
    signal,
    timeoutMs: 20_000,
    ...jsonBody({ text }),
  });

/** Save is the confirmation: the server checks every field again. */
export const saveEntry = (fields: EntryFields) =>
  requestJson("/api/v1/entries", entrySavedSchema, {
    method: "POST",
    timeoutMs: 20_000,
    ...jsonBody(
      fields.kind === "due"
        ? {
            kind: "due",
            amount_minor: fields.amount_minor,
            label: fields.label ?? fields.counterparty,
            category: fields.category,
            due_date: fields.due_date,
          }
        : {
            kind: fields.kind,
            amount_minor: fields.amount_minor,
            counterparty: fields.counterparty,
            category: fields.category,
            day: fields.day,
            ...(fields.private ? { private: true } : {}),
          },
    ),
  });
