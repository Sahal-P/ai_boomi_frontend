import { ApiError, apiFetch, failure } from "./http.ts";
import { exportQueryString, type RecordQuery } from "./transactions.ts";

export type FileFormat = "xlsx" | "csv";
export type RecordFile = { blob: Blob; filename: string };

const types: Record<FileFormat, string> = {
  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  csv: "text/csv",
};

/**
 * The records the current filters show, as an Excel or CSV file (docs/next-ad-round/contract.md).
 * It is fetched only on an explicit choice and stays in memory until the browser saves it.
 */
export async function getRecordFile(query: RecordQuery, format: FileFormat): Promise<RecordFile> {
  const response = await apiFetch(`/api/v1/exports${exportQueryString(query, format)}`, {
    headers: { Accept: types[format] },
    timeoutMs: 60_000,
  });
  if (!response.ok) throw await failure(response);
  if (response.headers.get("content-type")?.split(";")[0] !== types[format]) {
    throw new ApiError("FinBoy received an unexpected response.", response.status, { kind: "invalid_response" });
  }
  const disposition = response.headers.get("content-disposition") ?? "";
  const named = /filename="?(finboy-[a-z0-9-]{1,60}\.(?:xlsx|csv))"?/.exec(disposition)?.[1];
  return { blob: await response.blob(), filename: named?.endsWith(format) ? named : `finboy-records.${format}` };
}
