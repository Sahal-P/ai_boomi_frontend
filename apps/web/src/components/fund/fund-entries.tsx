"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { FundEntry } from "@/lib/api/fund";
import { formatMoney } from "@/lib/api/money";
import { formatDay } from "@/lib/dates";
import { categoryLabels } from "@/lib/labels";

const SHOWN = 10;

/** What the family bought, only when they share each entry. */
export function FundEntries({ entries, sharedBy, empty }: { entries: FundEntry[]; sharedBy: string; empty: string }) {
  const [all, setAll] = useState(false);
  const rows = all ? entries : entries.slice(0, SHOWN);
  return (
    <section aria-labelledby="fund-entries-title" className="surface rounded-3xl p-5 sm:p-6">
      <h2 id="fund-entries-title" className="text-lg font-semibold">
        Each entry
      </h2>
      <p className="mt-1 text-xs text-ink-soft">Shared by {sharedBy}. Private entries stay hidden.</p>
      {!entries.length ? (
        <p className="mt-3 text-sm text-ink-soft">{empty}</p>
      ) : (
        <ul className="mt-2 divide-y">
          {rows.map((entry, index) => (
            <li key={`${entry.day}-${index}`} className="flex items-center justify-between gap-4 py-3">
              <span className="min-w-0">
                <span className="block text-sm font-medium break-words">{entry.payee || categoryLabels[entry.category]}</span>
                <span className="mt-0.5 block text-xs text-ink-soft">
                  {entry.payee ? `${categoryLabels[entry.category]} · ` : ""}
                  {formatDay(entry.day)}
                </span>
              </span>
              <strong className={entry.money_back ? "shrink-0 text-sm text-positive tabular-nums" : "shrink-0 text-sm tabular-nums"}>
                {entry.money_back ? `+ ${formatMoney(entry.amount_minor)}` : formatMoney(entry.amount_minor)}
              </strong>
            </li>
          ))}
        </ul>
      )}
      {entries.length > SHOWN && (
        <Button variant="ghost" size="sm" className="mt-2" aria-expanded={all} onClick={() => setAll((value) => !value)}>
          {all ? "Show fewer" : `Show all ${entries.length}`}
        </Button>
      )}
    </section>
  );
}
