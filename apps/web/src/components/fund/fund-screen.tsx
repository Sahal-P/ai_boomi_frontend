"use client";

import { Download, Plus } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { useHouseholdAccess } from "@/components/app-shell/household-context";
import { PageHeader } from "@/components/app-shell/page-header";
import { usePremium } from "@/components/billing/premium-provider";
import { CategorySpending } from "@/components/charts/category-spending";
import type { ColumnGroup, ColumnSeries } from "@/components/charts/column-chart";
import { MonthByMonth, monthName } from "@/components/charts/month-by-month";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { EmptyState, LoadingPanel, RefreshingLabel } from "@/components/feedback/states";
import { FundEntries } from "@/components/fund/fund-entries";
import { FundHero } from "@/components/fund/fund-hero";
import { FundSettings, type Farewell } from "@/components/fund/fund-settings";
import { InviteCard } from "@/components/fund/invite-card";
import { MoneyAdded } from "@/components/fund/money-added";
import { StartFund } from "@/components/fund/start-fund";
import { HomeFundArt } from "@/components/illustrations/scenes";
import { MonthSelect } from "@/components/money/month-select";
import { useQuickAdd } from "@/components/money/quick-add-provider";
import { Button } from "@/components/ui/button";
import { useAction } from "@/hooks/use-action";
import { useQueryUpdate } from "@/hooks/use-query-update";
import { useRecordsChanged } from "@/hooks/use-records-changed";
import { useResource } from "@/hooks/use-resource";
import { getFund, getFundFile, type Fund, type FundPage } from "@/lib/api/fund";
import { isRange, monthFromParams, periodSearch } from "@/lib/api/money";
import { formatDay, monthLabel, type Month } from "@/lib/dates";
import { saveFile } from "@/lib/download";
import { otherPerson } from "@/lib/fund";
import { describeProblem } from "@/lib/messages";
import { HOME_FUND_PRICE } from "@/lib/pricing";

const SERIES: [ColumnSeries, ColumnSeries] = [
  { key: "added", label: "Added", swatch: "bg-chart-in" },
  { key: "spent", label: "Spent", swatch: "bg-chart-out" },
];

function monthOf(start: string): Month {
  const [year = 2026, month = 1] = start.split("-").map(Number);
  return { year, month };
}

function monthGroups(fund: Fund, chosen: Month | null): ColumnGroup[] {
  const last = fund.months[fund.months.length - 1];
  const key = chosen ? `${chosen.year}-${chosen.month}` : last ? `${monthOf(last.start).year}-${monthOf(last.start).month}` : "";
  return fund.months.map((item) => {
    const month = monthOf(item.start);
    return {
      key: `${month.year}-${month.month}`,
      label: monthName(month),
      title: monthLabel(month.year, month.month),
      values: [item.added_minor, Math.max(0, item.spent_minor)],
      emphasis: `${month.year}-${month.month}` === key,
    };
  });
}

/** Says once that the fund ended, here or by the other person. */
function Ended({ page, farewell }: { page: FundPage; farewell: Farewell | null }) {
  const text = farewell
    ? farewell.role === "payer"
      ? `The Home Fund is closed.${farewell.autopay === "off" ? " Its AutoPay is off, and nothing more will be charged." : farewell.autopay === "stopping" ? " FinBoy is turning its AutoPay off, and keeps trying until it's done." : ""}`
      : `You've left the Home Fund. ${farewell.name} can't see anything any more. Your diary goes on as before.`
    : page.ended?.by_finboy
      ? `The Home Fund was closed on ${formatDay(page.ended.on)}. Your records are all still here.`
      : page.ended
      ? page.ended.by_payer
        ? `The person who sends money closed the Home Fund on ${formatDay(page.ended.on)}. Your diary goes on as before.`
        : `Your family left the Home Fund on ${formatDay(page.ended.on)}, so it has ended. If it had AutoPay, that stops by itself.`
      : null;
  if (!text) return null;
  return (
    <p role="status" className="surface rounded-2xl px-4 py-3 text-sm font-medium">
      {text}
    </p>
  );
}

/** The payer's side waits for their AutoPay: nothing is lost, and the family doesn't notice. */
function Paused({ fund }: { fund: Fund }) {
  const { plan } = useHouseholdAccess();
  const premium = usePremium();
  const before = plan?.product === "home_fund";
  return (
    <EmptyState
      illustration={<HomeFundArt />}
      title="Your side of the Home Fund is paused"
      actions={
        <Button size="lg" onClick={() => premium.open()}>
          {before ? "Continue the Home Fund" : "Start 30 free days"}
        </Button>
      }
    >
      Nothing is deleted, and {otherPerson(fund)} can keep adding what&apos;s spent.{" "}
      {before
        ? "Continue to see what's left again."
        : `Start your free month to see what's left again. After 30 days it's ${HOME_FUND_PRICE.month} a month or ${HOME_FUND_PRICE.year} a year, and your family never pays.`}
    </EmptyState>
  );
}

/** While the free look lasts: how to keep seeing the fund. */
function StartNotice() {
  const premium = usePremium();
  return (
    <div className="surface flex flex-wrap items-center gap-x-4 gap-y-3 rounded-2xl px-4 py-3">
      <p className="min-w-0 flex-1 basis-56 text-sm">
        <span className="font-semibold">Keep seeing what&apos;s left.</span>{" "}
        <span className="text-ink-soft">
          30 days free, then {HOME_FUND_PRICE.month} a month or {HOME_FUND_PRICE.year} a year. Your family never pays.
        </span>
      </p>
      <Button size="sm" onClick={() => premium.open()}>
        Start 30 free days
      </Button>
    </div>
  );
}

function describe(fund: Fund | null): string {
  if (!fund) return "One balance for you and the family at home.";
  if (!fund.joined) return fund.role === "payer" ? "Your family hasn't joined yet" : "The person who sends money hasn't joined yet";
  return `You and ${otherPerson(fund)}, since ${formatDay(fund.started_on)}`;
}

/** The Home Fund on the website: the same figures as in the chat, for both people. The family never
 *  needs it; the person abroad comes here for the whole picture. */
export function FundScreen() {
  const params = useSearchParams();
  const update = useQueryUpdate();
  const access = useHouseholdAccess();
  const quickAdd = useQuickAdd();
  const chosen = monthFromParams(new URLSearchParams(params.toString()));
  const period = isRange(chosen) ? null : chosen;
  const key = period ? `${period.year}-${period.month}` : "current";
  const page = useResource(access.homeFund ? `fund:${key}` : null, (signal) => getFund(period, signal));
  const file = useAction();
  const [adding, setAdding] = useState(false);
  const [saved, setSaved] = useState(false);
  const [farewell, setFarewell] = useState<Farewell | null>(null);
  useRecordsChanged(page.reload);

  if (!access.homeFund) {
    return (
      <div className="space-y-5">
        <PageHeader title="Home Fund" />
        <p className="surface rounded-2xl px-4 py-3 text-sm">The Home Fund isn&apos;t available yet.</p>
      </div>
    );
  }

  const data = page.stale ? null : page.data;
  const fund = data?.fund ?? null;
  const label = period ? `in ${monthLabel(period.year, period.month).split(" ")[0]}` : "this month";
  // Before anything is added or spent there is no month to choose, chart or download.
  const started = fund?.months.some((month) => month.added_minor !== 0 || month.spent_minor !== 0) ?? false;

  // An answer to a change is always about this month; a past month is read again.
  function changed(next: FundPage) {
    if (period) page.reload();
    else page.replace(next);
  }

  async function download() {
    setSaved(false);
    const made = await file.run("download", "The file wasn't made", () => getFundFile(period));
    if (!made) return;
    saveFile(made.blob, made.filename);
    setSaved(true);
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Home Fund"
        description={data ? describe(fund) : "One balance for you and the family at home."}
        actions={
          fund && !fund.paused && (started || period) ? (
            <div className="flex w-full min-w-0 items-center gap-2 sm:w-auto">
              <MonthSelect
                id="fund-period"
                period={period}
                onChange={(next) =>
                  update(next && !isRange(next) ? { year: String(next.year), month: String(next.month) } : { year: null, month: null })
                }
                className="flex-1 sm:flex-none"
              />
              <Button
                variant="outline"
                size="icon"
                className="shrink-0"
                aria-label={file.busy ? "Preparing your Excel file" : "Download the month as an Excel file"}
                disabled={file.busy !== null}
                onClick={() => void download()}
              >
                <Download aria-hidden="true" />
              </Button>
            </div>
          ) : undefined
        }
      />
      <RefreshingLabel active={page.status === "refreshing"}>Refreshing…</RefreshingLabel>
      {file.problem && <ProblemNotice problem={file.problem} />}
      <p role="status" className="sr-only">
        {saved ? "Your Excel file is saved." : ""}
      </p>
      {page.status === "loading" && <LoadingPanel label="Loading your Home Fund…" />}
      {page.error !== null && (
        <ProblemNotice
          problem={describeProblem(page.error, data ? "Couldn't refresh — showing what was last loaded" : "Your Home Fund couldn't be loaded")}
          onRetry={page.reload}
        />
      )}

      {data && !fund && (
        <>
          <Ended page={data} farewell={farewell} />
          <StartFund
            onStarted={(next) => {
              setFarewell(null);
              changed(next);
              void access.refresh();
            }}
          />
        </>
      )}

      {data && fund && (
        <>
          {fund.paused ? (
            <Paused fund={fund} />
          ) : (
            <>
              {fund.plan?.start_due && <StartNotice />}
              {!fund.joined && <InviteCard fund={fund} canInvite={data.can_invite} onChanged={changed} />}
              {(fund.joined || fund.balance?.known) && (
                <FundHero
                  fund={fund}
                  label={label}
                  actions={
                    <>
                      <Button
                        onClick={() => {
                          setAdding(true);
                          document.getElementById("money-added")?.scrollIntoView({ block: "start", behavior: "smooth" });
                        }}
                      >
                        <Plus aria-hidden="true" /> {fund.role === "payer" ? "Money sent" : "Money received"}
                      </Button>
                      {fund.role === "home" && (
                        <Button variant="outline" onClick={quickAdd.open}>
                          Add what you spent
                        </Button>
                      )}
                    </>
                  }
                />
              )}
              {fund.joined && fund.period && (
                <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-2">
                  {fund.period.categories ? (
                    <CategorySpending
                      rows={fund.period.categories}
                      title="Where it went"
                      note={`Spent from the Home Fund ${label}, by category.`}
                      label={label}
                      empty={
                        fund.role === "payer"
                          ? `Nothing spent ${label} yet. ${otherPerson(fund, true)} just tells FinBoy on WhatsApp, like “fish 500”.`
                          : `Nothing spent ${label} yet. Just tell FinBoy on WhatsApp, like “fish 500”.`
                      }
                    />
                  ) : (
                    <section aria-labelledby="fund-hidden" className="surface rounded-3xl p-5 sm:p-6">
                      <h2 id="fund-hidden" className="text-lg font-semibold">Where it went</h2>
                      <p className="mt-2 text-sm text-ink-soft">{otherPerson(fund, true)} keeps the category totals private.</p>
                    </section>
                  )}
                  {started && <MonthByMonth series={SERIES} groups={monthGroups(fund, period)} caption="Money added to the Home Fund and spent from it, the last six months" />}
                </div>
              )}
            </>
          )}
          <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-2">
            <MoneyAdded fund={fund} adding={adding} onAdding={setAdding} onChanged={changed} />
            <FundSettings
              fund={fund}
              onChanged={changed}
              onLeft={(next, goodbye) => {
                setFarewell(goodbye);
                page.replace(next);
                window.scrollTo({ top: 0 });
                void access.refresh();
              }}
            />
          </div>
          {fund.entries && (
            <FundEntries entries={fund.entries} sharedBy={otherPerson(fund)} empty={`Nothing spent ${label} yet.`} />
          )}
          {fund.role === "home" && (
            <p className="px-1 text-sm text-ink-soft">
              Every entry is on{" "}
              <Link href={`/transactions?status=confirmed${periodSearch(period)}`} className="font-semibold text-ink underline underline-offset-4">
                Transactions
              </Link>
              , where you can keep one private.
            </p>
          )}
        </>
      )}
    </div>
  );
}
