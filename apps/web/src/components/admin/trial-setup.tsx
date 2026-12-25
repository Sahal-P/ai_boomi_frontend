import { count } from "@/components/admin/admin-bits";
import { StepBars } from "@/components/admin/step-bars";
import { Tally } from "@/components/admin/tally";
import type { GrowthTrialSetup } from "@/lib/api/admin";
import { trialFailures, trialReasons, trialSteps } from "@/lib/growth";

/** From Start My Free Trial to a finished set-up (docs/trial-setup-round/contract.md). */
export function TrialSetup({ setup, words }: { setup: GrowthTrialSetup; words: string }) {
  if (setup.sent === 0) {
    return <p className="text-sm text-ink-soft">No household was first sent the trial card in these {words}.</p>;
  }
  const reasons = trialReasons(setup);
  const failures = trialFailures(setup);
  return (
    <>
      <StepBars steps={trialSteps(setup)} first="Every household sent Start My Free Trial" whole="cards sent" />
      {(reasons.length > 0 || failures.length > 0) && (
        <div className="mt-6 grid gap-6 border-t border-ink/10 pt-5 sm:grid-cols-2">
          <Tally title="What stopped them" rows={reasons} />
          <Tally title="Why payments failed" rows={failures} />
        </div>
      )}
      {setup.in_app > 0 && (
        <p className="mt-5 text-sm leading-relaxed text-ink-soft">
          {count(setup.in_app)} of the {count(setup.opened)} who opened the page last used an app&apos;s own browser, where
          a payment app may not open.
        </p>
      )}
    </>
  );
}
