import { count } from "@/components/admin/admin-bits";

/** A short titled list of counts, in the order given. */
export function Tally({ title, rows, empty }: { title: string; rows: { label: string; count: number }[]; empty?: string }) {
  if (rows.length === 0 && !empty) return null;
  return (
    <div>
      <h3 className="text-sm font-semibold">{title}</h3>
      {rows.length === 0 ? (
        <p className="mt-2 text-sm text-ink-soft">{empty}</p>
      ) : (
        <dl className="mt-2 space-y-1.5 text-sm">
          {rows.map((row) => (
            <div key={row.label} className="flex justify-between gap-3">
              <dt className="text-ink-soft">{row.label}</dt>
              <dd className="font-semibold tabular-nums">{count(row.count)}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}
