"use client";

import { BellRing, CalendarCheck, Heart, LoaderCircle, Lock, Sparkles } from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useState } from "react";
import { FundChoice } from "@/components/billing/fund-choice";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { useMediaQuery } from "@/hooks/use-media-query";
import { useWebCheckout } from "@/hooks/use-web-checkout";
import { type FundOffer, type FundProduct, getFundOffer, type Plan, startCheckout } from "@/lib/api/billing";
import { isAbort } from "@/lib/api/http";
import { FUND_PAY_WORDS, fundDescription, fundPrice } from "@/lib/fund-pay-copy";
import { describeProblem, type Problem } from "@/lib/messages";
import { trialChargeDate } from "@/lib/pay-copy";

export const FUND_BENEFITS = [
  { key: "week", icon: CalendarCheck, text: "One summary a week, on WhatsApp" },
  { key: "low", icon: BellRing, text: "A message when it runs low" },
  { key: "premium", icon: Sparkles, text: "FinBoy Premium for you and your family" },
  { key: "home", icon: Heart, text: "Your family never pays" },
] as const;

const words = FUND_PAY_WORDS.en;

/** The Home Fund's price, for the signed-in person who pays for it. Opens wherever Premium's
 *  sheet would for anyone else. */
export function FundSheet({ open, onOpenChange, plan }: { open: boolean; onOpenChange: (open: boolean) => void; plan: Plan }) {
  const ids = useId();
  const wide = useMediaQuery("(min-width: 640px)");
  // Undefined while it loads; null when there is nothing to pay for now.
  const [offer, setOffer] = useState<FundOffer | null | undefined>(undefined);
  const [product, setProduct] = useState<FundProduct>("fund_month");
  const [unread, setUnread] = useState<Problem | null>(null);
  const checkout = useWebCheckout(onOpenChange);
  const problem = checkout.problem ?? unread;

  // A fresh offer each time it opens: the first payment date is fixed for two hours.
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    getFundOffer(controller.signal).then(
      (next) => {
        setOffer(next);
        setUnread(null);
      },
      (error: unknown) => {
        if (!isAbort(error)) setUnread(describeProblem(error, "The price couldn't be loaded"));
      },
    );
    return () => controller.abort();
  }, [open]);

  return (
    <Sheet
      open={open}
      onOpenChange={(next) => {
        if (checkout.busy) return;
        onOpenChange(next);
        if (!next) checkout.clear();
      }}
    >
      <SheetContent
        side={wide ? "right" : "bottom"}
        className="gap-0 overflow-y-auto p-0 data-[side=bottom]:max-h-[92dvh] sm:max-w-md"
        aria-describedby={`${ids}-description`}
      >
        <div className="moment rounded-t-3xl px-5 pt-6 pb-5 sm:rounded-none sm:px-6 sm:pt-8">
          <SheetHeader className="p-0">
            <p className="text-xs font-semibold tracking-wide text-sunflower-ink uppercase">Home Fund</p>
            <SheetTitle className="text-[2rem] leading-none font-extrabold tracking-[-0.045em] text-balance">
              {offer?.free_month === false ? "See what's left at home" : "30 days free"}
            </SheetTitle>
            <SheetDescription id={`${ids}-description`} className="text-sunflower-ink">
              See what&apos;s left at home any time. Cancel any time.
            </SheetDescription>
          </SheetHeader>
        </div>
        <div className="space-y-5 p-5 sm:p-6">
          <ul className="space-y-3" aria-label="What the Home Fund includes">
            {FUND_BENEFITS.map(({ key, icon: Icon, text }) => (
              <li key={key} className="flex items-start gap-3 text-sm leading-snug">
                <span className="grid size-8 shrink-0 place-items-center rounded-full bg-ink/[0.06]">
                  <Icon className="size-4" aria-hidden="true" />
                </span>
                <span className="pt-1.5">{text}</span>
              </li>
            ))}
          </ul>
          {offer ? (
            <form
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                void checkout.pay(() => startCheckout({ product, offer }), fundDescription(offer, product));
              }}
            >
              <FundChoice offer={offer} value={product} onChange={setProduct} />
              <p className="rounded-2xl bg-ink/[0.04] p-3 text-sm leading-relaxed">
                {offer.first_charge_at
                  ? `Nothing is charged until ${trialChargeDate(offer.first_charge_at, "en")}${words.until.after[product](fundPrice(offer, product))}`
                  : `${fundPrice(offer, product)} is charged now. ${words.renews[product]}`}
                {plan.product === "premium" && plan.renewal === "autopay" && ` ${words.moves}`}
              </p>
              {problem && <ProblemNotice problem={problem} />}
              <Button type="submit" size="lg" className="w-full" disabled={checkout.busy}>
                {checkout.busy ? (
                  <>
                    <LoaderCircle className="motion-safe:animate-spin" aria-hidden="true" /> Opening Razorpay…
                  </>
                ) : offer.free_month ? (
                  words.start
                ) : (
                  words.again
                )}
              </Button>
              <p className="flex items-start gap-2 text-xs leading-relaxed text-ink-soft">
                <Lock className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                <span>
                  Pay with a UPI app or a card on Razorpay. Your bank may show a ₹5 check, which comes back by itself.{" "}
                  <Link href="/terms" className="underline underline-offset-2">
                    Terms
                  </Link>{" "}
                  ·{" "}
                  <Link href="/refund-policy" className="underline underline-offset-2">
                    Refunds
                  </Link>
                </span>
              </p>
            </form>
          ) : problem ? (
            <ProblemNotice problem={problem} />
          ) : offer === null ? (
            <div className="space-y-3">
              <p className="rounded-2xl bg-ink/[0.04] p-3 text-sm leading-relaxed">
                {plan.product === "home_fund" ? words.result.paid : "New subscriptions are temporarily unavailable"}.
              </p>
              <Button asChild variant="outline" className="w-full">
                <Link href="/plan" onClick={() => onOpenChange(false)}>
                  See your plan
                </Link>
              </Button>
            </div>
          ) : (
            <div role="status" aria-label="Loading the price" className="space-y-3">
              <Skeleton className="h-24 rounded-3xl" />
              <Skeleton className="h-12 rounded-full" />
            </div>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}
