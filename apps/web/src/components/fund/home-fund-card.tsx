"use client";

import { ChevronRight, House } from "lucide-react";
import Link from "next/link";
import { useHouseholdAccess } from "@/components/app-shell/household-context";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { LoadingPanel } from "@/components/feedback/states";
import { FundHero } from "@/components/fund/fund-hero";
import { Button } from "@/components/ui/button";
import type { Resource } from "@/hooks/use-resource";
import type { FundPage } from "@/lib/api/fund";
import { monthLabel, type Month } from "@/lib/dates";
import { shortLine } from "@/lib/fund";
import { describeProblem } from "@/lib/messages";

/** On Home for the family: what's left in the Home Fund, in place of "Left this month". Money from
 *  the sender isn't income, so that sum would only show how far below zero the month is. */
export function FamilyHero({ page, period }: { page: Resource<FundPage>; period: Month | null }) {
  const fund = page.stale ? null : (page.data?.fund ?? null);
  if (page.status === "loading") return <LoadingPanel label="Loading your Home Fund…" />;
  if (page.error !== null && !fund) {
    return <ProblemNotice problem={describeProblem(page.error, "Your Home Fund couldn't be loaded")} onRetry={page.reload} />;
  }
  if (!fund) return null;
  return (
    <FundHero
      fund={fund}
      label={period ? `in ${monthLabel(period.year, period.month).split(" ")[0]}` : "this month"}
      actions={
        <Button asChild>
          <Link href="/fund">
            Open the Home Fund <ChevronRight aria-hidden="true" />
          </Link>
        </Button>
      }
    />
  );
}

/** On Home for the person who sends the money: one line that opens the fund. */
export function PayerLine({ page }: { page: Resource<FundPage> }) {
  const fund = page.stale ? null : (page.data?.fund ?? null);
  if (!fund) return null;
  const alert = fund.paused || fund.low?.low === true || (fund.balance?.known === true && fund.balance.left_minor < 0);
  return (
    <Link href="/fund" className="surface flex items-center gap-3 rounded-3xl p-4 transition-colors hover:bg-white/70 sm:px-6">
      <span className="grid size-10 shrink-0 place-items-center rounded-full bg-sunflower">
        <House className="size-5" aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold">Home Fund</span>
        <span className={alert ? "block text-sm font-semibold break-words" : "block text-sm break-words text-ink-soft"}>
          {fund.low?.low && fund.balance && fund.balance.left_minor >= 0 ? `Running low: ${shortLine(fund)}` : shortLine(fund)}
        </span>
      </span>
      <ChevronRight className="size-4 shrink-0 text-ink-soft" aria-hidden="true" />
    </Link>
  );
}

/** Whether FinBoy may show the Home Fund's line in the account menu. */
export function useHomeFundLink() {
  const { homeFund } = useHouseholdAccess();
  return homeFund !== null && (homeFund.role !== null || homeFund.offered);
}
