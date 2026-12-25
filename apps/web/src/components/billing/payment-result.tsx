"use client";

import { LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { getReceipt, type Receipt } from "@/lib/api/billing";
import { isAbort } from "@/lib/api/http";
import { FUND_PAY_WORDS } from "@/lib/fund-pay-copy";
import { shortDate } from "@/lib/plan";

const FIRST_DELAY = 1_500;
const LONGEST_DELAY = 5_000;
const GIVE_UP_AFTER = 60_000;

/** Polls one payment until Razorpay's answer is known: fast at first, then backing off. */
export function useReceipt(
  paymentId: string | null,
  onPaid?: () => void,
  waitMs = GIVE_UP_AFTER,
) {
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [waitedLong, setWaitedLong] = useState(false);
  // The latest callback, so a parent re-rendering never restarts the polling below.
  const paid = useRef(onPaid);
  useEffect(() => {
    paid.current = onPaid;
  });
  useEffect(() => {
    if (!paymentId || paymentId === "unknown") return;
    const controller = new AbortController();
    const started = Date.now();
    let delay = FIRST_DELAY;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function poll() {
      try {
        const next = await getReceipt(paymentId as string, controller.signal);
        if (controller.signal.aborted) return;
        setReceipt(next);
        if (next.status === "paid" || next.status === "scheduled" || next.status === "cancelled") {
          paid.current?.();
          return;
        }
        if (next.status === "failed" || next.status === "abandoned") return;
      } catch (error) {
        if (isAbort(error) || controller.signal.aborted) return;
      }
      if (Date.now() - started > waitMs) {
        setWaitedLong(true);
        return;
      }
      timer = setTimeout(poll, delay);
      delay = Math.min(delay * 1.5, LONGEST_DELAY);
    }
    void poll();
    return () => {
      controller.abort();
      if (timer) clearTimeout(timer);
    };
  }, [paymentId, waitMs]);
  return { receipt, waitedLong };
}

/** A drawn check mark; it draws itself once, and simply appears under reduced motion. */
function DrawnCheck() {
  return (
    <svg viewBox="0 0 52 52" className="size-14" aria-hidden="true">
      <circle cx="26" cy="26" r="24" fill="none" stroke="currentColor" strokeWidth="3" pathLength={1} className="check-ring" />
      <path
        d="M15 27l7 7 15-16"
        fill="none"
        stroke="currentColor"
        strokeWidth="4"
        strokeLinecap="round"
        strokeLinejoin="round"
        pathLength={1}
        className="check-tick"
      />
    </svg>
  );
}

/**
 * What happened at Razorpay, shown the moment the person is back: a yellow moment when it is paid,
 * a calm wait while the bank confirms, and a plain way to try again when it did not go through.
 */
export function PaymentResult({
  paymentId,
  onPaid,
  onDone,
  onRetry,
  formatDate = shortDate,
  onPage = false,
  fundWords = FUND_PAY_WORDS.en.result,
  words: premiumWords = {
    paid: "You're on Premium",
    trialStarted: "Trial started",
    paidThrough: (date: string) => `Paid through ${date}.`,
    autopay: "AutoPay is on — it renews by itself.",
    done: "Done",
    scheduled: "AutoPay scheduled",
    scheduledFor: (date: string) => `Your first ₹99 debit is scheduled for ${date}.`,
    cancelled: "AutoPay cancelled",
    cancelledDetail: "Future debits have stopped.",
    checking: "Checking your payment…",
    confirming: "Confirming with your bank…",
    confirmingDetail: "This usually takes under a minute. You can leave this page — Premium switches on by itself.",
    slow: "Still confirming with Razorpay. You can leave this page and check your plan later.",
    failed: "Payment didn't go through",
    failedDetail: "Check your payment method or open your plan to manage AutoPay.",
    retry: "Try again",
  },
}: {
  paymentId: string;
  onPaid?: () => void;
  onDone: () => void;
  onRetry: () => void;
  /** "2 Jan" by default; the pay page passes its own language's dates. */
  formatDate?: (value: string) => string;
  /** The pay page is itself a yellow moment: the result sits on it, stacked, instead of a card. */
  onPage?: boolean;
  /** Used once the receipt says it was for a Home Fund. */
  fundWords?: typeof FUND_PAY_WORDS.en.result;
  words?: {
    paid: string;
    trialStarted: string;
    paidThrough: (date: string) => string;
    autopay: string;
    done: string;
    scheduled: string;
    scheduledFor: (date: string) => string;
    cancelled: string;
    cancelledDetail: string;
    checking: string;
    confirming: string;
    confirmingDetail: string;
    slow: string;
    failed: string;
    failedDetail: string;
    retry: string;
  };
}) {
  const { receipt, waitedLong } = useReceipt(paymentId, onPaid);
  const words = receipt?.home_fund ? fundWords : premiumWords;
  const failed = paymentId === "unknown" || receipt?.status === "failed" || receipt?.status === "abandoned";

  if (receipt?.status === "cancelled") {
    return (
      <section role="status" className="surface space-y-2 rounded-3xl p-5">
        <h2 className="font-semibold">{words.cancelled}</h2>
        <p className="text-sm text-ink-soft">{words.cancelledDetail}</p>
        <Button onClick={onDone}>{words.done}</Button>
      </section>
    );
  }
  if (receipt?.status === "paid" || receipt?.status === "scheduled") {
    const scheduled = receipt.status === "scheduled";
    return (
      <section
        role="status"
        className={
          onPage
            ? "flex flex-col items-start gap-4 py-4"
            : "moment flex flex-col items-start gap-4 rounded-3xl p-6 sm:flex-row sm:items-center sm:p-8"
        }
      >
        <DrawnCheck />
        <div className="min-w-0 flex-1">
          <h2 className={onPage ? "text-[2.5rem] leading-[1.05] font-extrabold tracking-[-0.045em]" : "text-2xl font-extrabold tracking-[-0.045em]"}>
            {receipt.trial_started ? words.trialStarted : scheduled ? words.scheduled : words.paid}
          </h2>
          <p className="mt-1 text-sm leading-relaxed text-sunflower-ink">
            {scheduled && receipt.first_charge_at ? words.scheduledFor(formatDate(receipt.first_charge_at)) : (
              <>{receipt.covers_to && words.paidThrough(formatDate(receipt.covers_to))}{" "}
              {receipt.autopay && words.autopay}</>
            )}
          </p>
        </div>
        <Button onClick={onDone}>{words.done}</Button>
      </section>
    );
  }
  if (failed) {
    return (
      <section role="alert" className="rounded-3xl border border-amber-200 bg-amber-50 p-5 text-amber-950 sm:p-6">
        <h2 className="text-lg font-semibold">{words.failed}</h2>
        <p className="mt-1 text-sm leading-relaxed">{words.failedDetail}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button onClick={onRetry}>{words.retry}</Button>
          <Button variant="ghost" onClick={onDone}>
            {words.done}
          </Button>
        </div>
      </section>
    );
  }
  return (
    <section role="status" className="surface flex items-start gap-3 rounded-3xl p-5 sm:p-6">
      <LoaderCircle className="mt-0.5 size-5 shrink-0 motion-safe:animate-spin" aria-hidden="true" />
      <div>
        <h2 className="font-semibold">{receipt ? words.confirming : words.checking}</h2>
        {(receipt || waitedLong) && <p className="mt-1 text-sm leading-relaxed text-ink-soft">{waitedLong ? words.slow : words.confirmingDetail}</p>}
        {waitedLong && <Button className="mt-3" variant="outline" onClick={onDone}>{words.done}</Button>}
      </div>
    </section>
  );
}
