import { count } from "@/components/admin/admin-bits";
import { StepBars } from "@/components/admin/step-bars";
import type { GrowthFunnel as Funnel } from "@/lib/api/admin";
import { funnelSteps } from "@/lib/growth";

/** From a page visit to a first record (docs/admin-growth/contract.md). */
export function GrowthFunnel({ funnel }: { funnel: Funnel }) {
  return (
    <>
      <StepBars steps={funnelSteps(funnel)} first="Every page visit with the WhatsApp button" whole="page visits" />
      {funnel.direct_signed_up > 0 && (
        <p className="mt-5 text-sm leading-relaxed text-ink-soft">
          Also {count(funnel.direct_signed_up)} signed up with no page visit (a shared number, QR code or an old
          link): {count(funnel.direct_agreed)} agreed and {count(funnel.direct_first_record)} made a first record.
        </p>
      )}
    </>
  );
}
