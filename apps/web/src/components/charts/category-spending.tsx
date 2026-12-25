"use client";

import Link from "next/link";
import { useId, useState } from "react";
import { DonutChart } from "@/components/charts/donut-chart";
import { formatMoney } from "@/lib/api/money";
import { foldSlices, sharePercent, type CategoryTotal, type Slice } from "@/lib/charts";
import { categoryLabels } from "@/lib/labels";
import { cn } from "@/lib/utils";

// Spending's amber ramp, darkest for the largest slice; the folded tail is grey.
const RAMP = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)"];

function sliceLabel(key: Slice["key"]) {
  return key === "rest" ? "Everything else" : categoryLabels[key];
}

/**
 * Spending by category: the donut and its legend table, every category with its amount and share.
 * With `href` each row is a link to its records; without it (a Home Fund's totals) it is text.
 */
export function CategorySpending({
  rows: totals,
  title,
  note,
  label,
  empty,
  href,
  footer,
}: {
  rows: readonly CategoryTotal[];
  title: string;
  note: string;
  /** The period, under the donut's total. */
  label: string;
  empty: string;
  href?: (category: CategoryTotal["category"]) => string;
  footer?: string;
}) {
  const heading = useId();
  const [active, setActive] = useState<string | null>(null);
  const { slices, spending, refunds, total_minor } = foldSlices(totals);
  // Few slices spread across the whole ramp, so neighbours never sit one step apart.
  const named = slices.filter((slice) => slice.key !== "rest").length;
  const step = (index: number) => (named > 1 ? Math.round((index * (RAMP.length - 1)) / (named - 1)) : 2);
  const colour = new Map<string, string>(
    slices.map((slice, index) => [slice.key, slice.key === "rest" ? "var(--chart-rest)" : (RAMP[step(index)] ?? "var(--chart-rest)")]),
  );
  const drawn = new Set<string>(slices.map((slice) => slice.key));
  const sliceOf = (category: string) => (drawn.has(category) ? category : "rest");
  const readout = slices.find((slice) => slice.key === active);
  const rowClass = "flex min-h-9 items-center gap-2.5 rounded-lg font-medium";
  return (
    <section aria-labelledby={heading} className="surface rounded-3xl p-5 sm:p-6">
      <h2 id={heading} className="text-lg font-semibold">{title}</h2>
      <p className="mt-1 text-xs text-ink-soft">{note}</p>
      {!slices.length ? (
        <p className="mt-4 text-sm text-ink-soft">{empty}</p>
      ) : (
        <div className="mt-5 grid items-center gap-6 sm:grid-cols-[minmax(0,13rem)_1fr]">
          <DonutChart
            slices={slices.map((slice) => ({ key: slice.key, share: slice.share, color: colour.get(slice.key) ?? "var(--chart-rest)" }))}
            active={active}
            onActive={setActive}
          >
            <span className="block text-xs font-medium text-ink-soft">{readout ? sliceLabel(readout.key) : "Spent"}</span>
            <span className="mt-1 block text-lg font-semibold tracking-[-0.02em] tabular-nums sm:text-xl">
              {formatMoney(readout ? readout.amount_minor : total_minor)}
            </span>
            <span className="block text-xs text-ink-soft">{readout ? sharePercent(readout.share) : label}</span>
          </DonutChart>
          <table className="w-full text-sm">
            <caption className="sr-only">Confirmed spending by category</caption>
            {/* Headers for screen readers; the row stays in the table so the columns keep them. */}
            <thead>
              <tr>
                <th scope="col"><span className="sr-only">Category</span></th>
                <th scope="col"><span className="sr-only">Amount</span></th>
                <th scope="col"><span className="sr-only">Share</span></th>
              </tr>
            </thead>
            <tbody>
              {spending.map((row) => {
                const key = sliceOf(row.category);
                const name = (
                  <>
                    <span className="size-2.5 shrink-0 rounded-full" style={{ background: colour.get(key) }} aria-hidden="true" />
                    {categoryLabels[row.category]}
                  </>
                );
                return (
                  <tr
                    key={row.category}
                    className={cn("transition-opacity duration-300", active !== null && active !== key && "opacity-45")}
                    onPointerEnter={() => setActive(key)}
                    onPointerLeave={() => setActive(null)}
                  >
                    <td className="py-1 pr-2">
                      {href ? (
                        <Link
                          href={href(row.category)}
                          onFocus={() => setActive(key)}
                          onBlur={() => setActive(null)}
                          className={cn(rowClass, "underline-offset-4 hover:underline")}
                        >
                          {name}
                        </Link>
                      ) : (
                        <span className={rowClass}>{name}</span>
                      )}
                    </td>
                    <td className="py-1 text-right font-semibold tabular-nums">{formatMoney(row.amount_minor)}</td>
                    <td className="w-12 py-1 pl-2 text-right text-ink-soft tabular-nums">
                      {sharePercent(row.amount_minor / total_minor)}
                    </td>
                  </tr>
                );
              })}
              {refunds.map((row) => {
                const name = (
                  <>
                    <span className="size-2.5 shrink-0 rounded-full border border-positive" aria-hidden="true" />
                    {categoryLabels[row.category]}
                  </>
                );
                return (
                  <tr key={row.category}>
                    <td className="py-1 pr-2">
                      {href ? (
                        <Link href={href(row.category)} className={cn(rowClass, "underline-offset-4 hover:underline")}>
                          {name}
                        </Link>
                      ) : (
                        <span className={rowClass}>{name}</span>
                      )}
                    </td>
                    <td colSpan={2} className="py-1 text-right font-semibold text-positive tabular-nums">
                      Net refund {formatMoney(-row.amount_minor)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {footer && <p className="mt-4 text-xs leading-relaxed text-ink-soft">{footer}</p>}
    </section>
  );
}
