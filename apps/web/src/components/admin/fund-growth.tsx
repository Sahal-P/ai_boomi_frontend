import { count } from "@/components/admin/admin-bits";
import { StepBars } from "@/components/admin/step-bars";
import { Tally } from "@/components/admin/tally";
import { fundSteps, sendersFrom } from "@/lib/admin-fund";
import type { GrowthFunds } from "@/lib/api/admin";

/** From starting a Home Fund to paying for it, whether families keep using it, and where the
 * senders came from (docs/home-fund-round/contract.md). */
export function FundGrowth({ funds, words }: { funds: GrowthFunds; words: string }) {
  const visits = (
    <p className="text-sm leading-relaxed text-ink-soft">
      The Home Fund page was opened {count(funds.page_opened)} {funds.page_opened === 1 ? "time" : "times"} in these{" "}
      {words}, and {count(funds.page_tapped)} tapped WhatsApp.
    </p>
  );
  if (funds.started === 0) {
    return (
      <>
        <p className="text-sm text-ink-soft">Nobody started a Home Fund in these {words}.</p>
        {funds.page_opened > 0 && <div className="mt-2">{visits}</div>}
      </>
    );
  }
  const from = sendersFrom(funds);
  return (
    <>
      <StepBars steps={fundSteps(funds)} first="Every Home Fund someone started" whole="funds started" />
      <div className="mt-6 grid gap-6 border-t border-ink/10 pt-5 sm:grid-cols-2">
        <Tally title="Where senders came from" rows={from} empty="No sender has joined yet." />
        <div>
          <h3 className="text-sm font-semibold">Still used after four weeks</h3>
          <p className="mt-2 text-sm leading-relaxed text-ink-soft">
            {funds.four_weeks_over === 0
              ? "No fund has been running for four weeks yet."
              : `${count(funds.still_logging)} of the ${count(funds.four_weeks_over)} families that have had one for four weeks added something in the fourth week or later.`}
          </p>
        </div>
      </div>
      <div className="mt-5">{visits}</div>
    </>
  );
}
