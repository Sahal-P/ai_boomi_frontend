import { BellRing } from "lucide-react";
import type { ReactNode } from "react";
import { AnimatedAmount } from "@/components/motion/animated-amount";
import type { Fund } from "@/lib/api/fund";
import { formatMoney } from "@/lib/api/money";
import { mainFigure } from "@/lib/fund";

/** The Home Fund's one number, in the same yellow hero as Home's: what's left, how long it may
 *  last, and what was added and spent in the period. */
export function FundHero({ fund, label, actions }: { fund: Fund; label: string; actions?: ReactNode }) {
  const figure = mainFigure(fund);
  if (!figure || !fund.period) return null;
  const stats = [
    { label: `Added ${label}`, amount: fund.period.added_minor, sign: "+" },
    { label: `Spent ${label}`, amount: fund.period.spent_minor, sign: "−" },
  ];
  return (
    <section aria-labelledby="fund-left" className="solid-hero relative overflow-hidden rounded-3xl p-5 sm:p-8">
      {/* The halftone corner Home's hero has. */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-16 -right-16 size-64 bg-[radial-gradient(rgb(14_16_19/0.16)_1px,transparent_1.5px)] [background-size:9px_9px] [mask-image:radial-gradient(circle,#000_20%,transparent_68%)]"
      />
      <div className="relative">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <h2 id="fund-left" className="text-sm font-medium text-sunflower-ink">
            {figure.label}
          </h2>
          {figure.tone === "low" && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-ink px-2.5 py-1 text-xs font-semibold text-white">
              <BellRing className="size-3.5" aria-hidden="true" /> Running low
            </span>
          )}
        </div>
        <p className="mt-2 text-[2.75rem] leading-none font-semibold tracking-[-0.04em] sm:text-6xl">
          <AnimatedAmount amountMinor={figure.amount_minor} format={formatMoney} duration={1.2} />
        </p>
        <p className="mt-3 text-sm text-sunflower-ink">{figure.note}</p>
        {figure.amount_minor !== 0 || fund.balance?.known ? (
          <ul className="mt-5 grid gap-2 min-[360px]:grid-cols-2 sm:max-w-md">
            {stats.map((stat) => (
              <li key={stat.label} className="flex items-baseline justify-between gap-3 rounded-2xl bg-white/55 px-4 py-3 min-[360px]:block">
                <span className="block text-xs font-medium text-sunflower-ink">{stat.label}</span>
                <span className="block text-base font-semibold tabular-nums min-[360px]:mt-1">
                  {stat.amount < 0 ? `+ ${formatMoney(-stat.amount)}` : `${stat.sign} ${formatMoney(stat.amount)}`}
                </span>
              </li>
            ))}
          </ul>
        ) : null}
        {actions && <div className="mt-5 flex flex-wrap gap-2">{actions}</div>}
      </div>
    </section>
  );
}
