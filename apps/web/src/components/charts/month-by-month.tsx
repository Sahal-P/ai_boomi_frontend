"use client";

import { ChartColumn, Table2 } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { ColumnChart, type ColumnGroup, type ColumnSeries } from "@/components/charts/column-chart";
import { Button } from "@/components/ui/button";
import { formatMoney } from "@/lib/api/money";
import type { Month } from "@/lib/dates";
import { cn } from "@/lib/utils";

const shortMonth = new Intl.DateTimeFormat("en-IN", { month: "short", timeZone: "UTC" });
/** "Oct": a month's short name under its columns. */
export const monthName = (month: Month) => shortMonth.format(new Date(Date.UTC(month.year, month.month - 1, 1)));

/** Two figures for each month, as columns or a table. `children` shows while there is nothing to
 *  draw: loading, or what went wrong. */
export function MonthByMonth({
  series,
  groups,
  caption,
  children,
}: {
  /** Exactly the two columns, named as in the table's head. */
  series: readonly [ColumnSeries, ColumnSeries];
  groups: ColumnGroup[];
  caption: string;
  children?: ReactNode;
}) {
  const heading = useId();
  const [table, setTable] = useState(false);
  return (
    <section aria-labelledby={heading} className="surface rounded-3xl p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id={heading} className="text-lg font-semibold">Month by month</h2>
        <Button variant="ghost" size="sm" aria-pressed={table} onClick={() => setTable((value) => !value)}>
          {table ? <ChartColumn aria-hidden="true" /> : <Table2 aria-hidden="true" />}
          {table ? "Show chart" : "Show as table"}
        </Button>
      </div>
      <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-soft">
        {series.map((item) => (
          <li key={item.key} className="flex items-center gap-1.5">
            <span className={cn("size-2.5 rounded-full", item.swatch)} aria-hidden="true" />
            {item.label}
          </li>
        ))}
      </ul>
      {children}
      {groups.length > 0 && (
        <>
          {!table && (
            <div className="mt-10">
              <ColumnChart series={[...series]} groups={groups} />
            </div>
          )}
          {/* Hidden from sight by a wrapper: a table sizes to its content, so it can't shrink itself. */}
          <div className={cn("mt-4", !table && "sr-only")}>
            <table className="w-full text-sm">
              <caption className="sr-only">{caption}</caption>
              <thead>
                <tr className="text-left text-xs text-ink-soft">
                  <th scope="col" className="py-2 font-medium">Month</th>
                  {series.map((item) => (
                    <th key={item.key} scope="col" className="py-2 text-right font-medium">{item.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y">
                {groups.map((group) => (
                  <tr key={group.key} className={group.emphasis ? "font-semibold" : undefined}>
                    <th scope="row" className="py-2 text-left font-medium">{group.title}</th>
                    <td className="py-2 text-right tabular-nums">{formatMoney(group.values[0] ?? 0)}</td>
                    <td className="py-2 text-right tabular-nums">{formatMoney(group.values[1] ?? 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
