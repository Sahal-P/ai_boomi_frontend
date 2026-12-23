import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { getRecordFile } from "./exports.ts";
import { ApiError } from "./http.ts";
import type { RecordQuery } from "./transactions.ts";

const originalFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = originalFetch;
});

const XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
const query: RecordQuery = { scope: "month", period: null, q: "Ramesh", category: "groceries", limit: 50, offset: 100, data_version: "7:2026-12-23" };

function answer(status: number, body: BodyInit, headers: Record<string, string>) {
  const seen: { url: URL; accept: string | null }[] = [];
  globalThis.fetch = (async (url: string | URL | Request, init?: RequestInit) => {
    seen.push({ url: new URL(String(url)), accept: new Headers(init?.headers).get("accept") });
    return new Response(body, { status, headers });
  }) as typeof fetch;
  return seen;
}

test("a file follows the list's filters, without its paging", async () => {
  const seen = answer(200, "PK", { "content-type": XLSX, "content-disposition": 'attachment; filename="finboy-2026-12.xlsx"' });
  const file = await getRecordFile(query, "xlsx");
  assert.equal(file.filename, "finboy-2026-12.xlsx");
  assert.equal(await file.blob.text(), "PK");
  const [asked] = seen;
  assert.equal(asked?.url.pathname, "/api/v1/exports");
  assert.deepEqual(Object.fromEntries(asked?.url.searchParams ?? []), {
    format: "xlsx",
    scope: "month",
    period: "current_month",
    category: "groceries",
    q: "Ramesh",
  });
  assert.equal(asked?.accept, XLSX);
});

test("a missing or foreign file name falls back to FinBoy's own", async () => {
  for (const disposition of [undefined, 'attachment; filename="../evil.exe"', 'attachment; filename="finboy-all.xlsx"']) {
    answer(200, "Date", { "content-type": "text/csv; charset=utf-8", ...(disposition ? { "content-disposition": disposition } : {}) });
    assert.equal((await getRecordFile(query, "csv")).filename, "finboy-records.csv");
  }
});

test("an error or anything but the asked file is refused", async () => {
  answer(413, JSON.stringify({ error: { code: "export_too_large" } }), { "content-type": "application/json" });
  await assert.rejects(getRecordFile(query, "xlsx"), (error: unknown) => error instanceof ApiError && error.code === "export_too_large");
  answer(200, "<html>", { "content-type": "text/html" });
  await assert.rejects(getRecordFile(query, "xlsx"), (error: unknown) => error instanceof ApiError && error.kind === "invalid_response");
});
