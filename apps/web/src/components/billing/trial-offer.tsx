"use client";

import { CalendarDays, IndianRupee, Undo2 } from "lucide-react";
import { OfferBenefits, OfferButton, OfferHeader, OfferLinks, OfferNote, OfferSteps, reveal } from "@/components/billing/offer-parts";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { Button } from "@/components/ui/button";
import type { PayLink, StopReason } from "@/lib/api/billing";
import { isInAppBrowser } from "@/lib/in-app-browser";
import type { Problem } from "@/lib/messages";
import { PAY_WORDS, type PayLanguage, TRIAL_OFFER_WORDS, trialChargeDate } from "@/lib/pay-copy";

const BENEFIT_ICONS = [CalendarDays, Undo2, IndianRupee] as const;
const REASONS: readonly StopReason[] = ["app", "amount", "autopay", "later"];

/**
 * Start My Free Trial, opened from WhatsApp: what it gives, the three steps after the tap, and one
 * question when Razorpay's window is closed unfinished. It sits on the pay page's yellow moment.
 */
export function TrialOffer({
  language,
  offer,
  sharesNumber,
  busy,
  refreshed,
  stopped,
  problem,
  onStart,
  onAnswer,
}: {
  language: PayLanguage;
  /** Null while new subscriptions are off. */
  offer: NonNullable<PayLink["trial_offer"]> | null;
  sharesNumber: boolean;
  busy: boolean;
  refreshed: boolean;
  stopped: "asking" | StopReason | null;
  problem: Problem | null;
  onStart: () => void;
  onAnswer: (reason: StopReason) => void;
}) {
  const words = PAY_WORDS[language];
  const trial = TRIAL_OFFER_WORDS[language];
  return (
    <form
      aria-labelledby="trial-offer-title"
      className="flex flex-col gap-5"
      onSubmit={(event) => {
        event.preventDefault();
        onStart();
      }}
    >
      <OfferHeader id="trial-offer-title" language={language} title={trial.title} lead={trial.lead} />
      <OfferBenefits
        benefits={trial.benefits.map((text, index) => ({ text, icon: BENEFIT_ICONS[index] ?? CalendarDays }))}
      />
      {offer && (
        <OfferSteps
          id="trial-payment-terms"
          steps={[
            trial.choose,
            trial.approve,
            <>
              {trial.until.before}
              <strong className="font-bold whitespace-nowrap">{trialChargeDate(offer.first_charge_at, language)}</strong>
              {trial.until.after}
            </>,
          ]}
          stop={trial.stop}
          shared={sharesNumber ? words.numberShared : null}
        />
      )}
      {stopped === "asking" ? (
        <OfferNote>
          <p className="text-lg leading-snug font-bold text-balance">{trial.question}</p>
          <div className="mt-4 grid gap-2">
            {REASONS.map((reason) => (
              <Button
                key={reason}
                type="button"
                variant="outline"
                className="h-auto min-h-11 w-full justify-start rounded-2xl py-2.5 text-left whitespace-normal"
                onClick={() => onAnswer(reason)}
              >
                {trial.reasons[reason]}
              </Button>
            ))}
          </div>
        </OfferNote>
      ) : stopped ? (
        <OfferNote>{stopped === "app" && isInAppBrowser(navigator.userAgent) ? trial.otherBrowser : trial.thanks}</OfferNote>
      ) : null}
      {refreshed && <OfferNote>{trial.refreshed}</OfferNote>}
      {problem && (
        <div ref={reveal}>
          <ProblemNotice problem={problem} />
        </div>
      )}
      {!offer && !problem && <OfferNote>{words.unavailable}</OfferNote>}
      {offer && (
        <OfferButton busy={busy} describedBy="trial-payment-terms" opening={words.opening}>
          {trial.start}
        </OfferButton>
      )}
      <OfferLinks language={language} />
    </form>
  );
}
