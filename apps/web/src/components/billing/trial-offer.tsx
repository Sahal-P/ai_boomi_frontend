"use client";

import { CalendarDays, ChevronsRight, IndianRupee, LoaderCircle, Lock, MessageCircle, Undo2 } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { Button } from "@/components/ui/button";
import type { PayLink, StopReason } from "@/lib/api/billing";
import { isInAppBrowser } from "@/lib/in-app-browser";
import type { Problem } from "@/lib/messages";
import { PAY_WORDS, type PayLanguage, TRIAL_OFFER_WORDS, trialChargeDate } from "@/lib/pay-copy";
import { cn } from "@/lib/utils";

const BENEFIT_ICONS = [CalendarDays, Undo2, IndianRupee] as const;
const REASONS: readonly StopReason[] = ["app", "amount", "autopay", "later"];
// Hindi and Malayalam stack marks above and below the line, so they need more of it.
const TITLE: Record<PayLanguage, string> = {
  en: "text-[clamp(2.1rem,10.6vw,2.5rem)] leading-[1.02] tracking-[-0.045em]",
  hi: "text-[2rem] leading-[1.25] tracking-[-0.02em]",
  ml: "text-[1.8rem] leading-[1.25] tracking-[-0.02em]",
};

/** Something new above the docked button is brought into view. */
function reveal(node: HTMLElement | null) {
  node?.scrollIntoView({ block: "nearest" });
}

function Note({ children }: { children: ReactNode }) {
  return (
    <div ref={reveal} role="status" className="lg-on-color rounded-3xl bg-white/70 p-4 text-[0.95rem] leading-relaxed sm:p-5 lg:scroll-mb-28">
      {children}
    </div>
  );
}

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
      <header>
        <h1 id="trial-offer-title" className={cn("font-extrabold text-balance", TITLE[language])}>
          {trial.title}
        </h1>
        <p className="mt-2 text-base text-pretty text-sunflower-ink">{trial.lead}</p>
      </header>
      <ul className="space-y-1.5">
        {trial.benefits.map((benefit, index) => {
          const Icon = BENEFIT_ICONS[index] ?? CalendarDays;
          return (
            <li key={benefit} className="flex items-center gap-3 text-base font-semibold">
              <span className="grid size-9 shrink-0 place-items-center rounded-full bg-white/55">
                <Icon className="size-4" aria-hidden="true" />
              </span>
              <span className="min-w-0 text-balance">{benefit}</span>
            </li>
          );
        })}
      </ul>
      {offer && (
        <div id="trial-payment-terms" className="lg-on-color rounded-3xl p-4 sm:p-5">
          <ol className="space-y-2.5 text-sm leading-normal sm:space-y-3">
            {[
              trial.choose,
              trial.approve,
              <>
                {trial.until.before}
                <strong className="font-bold whitespace-nowrap">{trialChargeDate(offer.first_charge_at, language)}</strong>
                {trial.until.after}
              </>,
            ].map((step, index) => (
              <li key={index} className="group relative flex items-start gap-3">
                {/* The line that joins one step to the next. */}
                <span
                  aria-hidden="true"
                  className="absolute top-8 -bottom-1.5 left-3 w-0.5 rounded-full bg-ink/20 group-last:hidden"
                />
                <span
                  aria-hidden="true"
                  className="grid size-[1.625rem] shrink-0 place-items-center rounded-full bg-ink text-xs font-bold text-white tabular-nums"
                >
                  {index + 1}
                </span>
                <span className="min-w-0 pt-0.5 text-pretty">{step}</span>
              </li>
            ))}
          </ol>
          <div className="mt-3.5 space-y-2 border-t border-ink/10 pt-3.5 text-[0.8125rem] leading-normal text-sunflower-ink">
            <p className="flex items-start gap-3">
              <MessageCircle className="mx-[0.3125rem] mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <span className="min-w-0 text-pretty">{trial.stop}</span>
            </p>
            {sharesNumber && (
              <p className="flex items-start gap-3">
                <Lock className="mx-[0.3125rem] mt-0.5 size-4 shrink-0" aria-hidden="true" />
                <span className="min-w-0 text-pretty">{words.numberShared}</span>
              </p>
            )}
          </div>
        </div>
      )}
      {stopped === "asking" ? (
        <Note>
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
        </Note>
      ) : stopped ? (
        <Note>{stopped === "app" && isInAppBrowser(navigator.userAgent) ? trial.otherBrowser : trial.thanks}</Note>
      ) : null}
      {refreshed && <Note>{trial.refreshed}</Note>}
      {problem && (
        <div ref={reveal}>
          <ProblemNotice problem={problem} />
        </div>
      )}
      {!offer && !problem && <Note>{words.unavailable}</Note>}
      {offer && (
        // Docked while the page is longer than the screen, so the one button is always in reach.
        // The page fades into its own yellow beneath it: never frosted glass over a moment.
        <div className="sticky bottom-0 z-10 -mx-5 -mt-5 -mb-3 bg-linear-to-t from-sunflower from-78% to-transparent px-5 pt-5 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:-mx-8 sm:px-8">
          <Button
            type="submit"
            size="lg"
            disabled={busy}
            aria-describedby="trial-payment-terms"
            // Off only while Razorpay opens: the spinner says so, and the words stay readable.
            className="h-14 w-full gap-0 p-1 text-base disabled:opacity-100"
          >
            <span className="lg-knob grid h-12 w-14 shrink-0 place-items-center rounded-full text-ink min-[360px]:w-16">
              {busy ? (
                <LoaderCircle className="size-5 motion-safe:animate-spin" aria-hidden="true" />
              ) : (
                <ChevronsRight className="size-5" aria-hidden="true" />
              )}
            </span>
            <span className="min-w-0 flex-1 px-3 text-center min-[360px]:pr-8 min-[360px]:pl-4">{busy ? words.opening : trial.start}</span>
          </Button>
        </div>
      )}
      <p className="flex flex-wrap gap-x-5 text-xs text-sunflower-ink">
        <Link href="/terms" className="py-1 underline underline-offset-2">
          {words.terms}
        </Link>
        <Link href="/refund-policy" className="py-1 underline underline-offset-2">
          {words.refunds}
        </Link>
      </p>
    </form>
  );
}
