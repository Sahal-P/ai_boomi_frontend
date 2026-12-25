"use client";

import { Check, CheckCircle2, Lock } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { PageHeader } from "@/components/app-shell/page-header";
import { useHouseholdAccess } from "@/components/app-shell/household-context";
import { PaymentHistory } from "@/components/billing/payment-history";
import { PaymentResult } from "@/components/billing/payment-result";
import { FUND_BENEFITS } from "@/components/billing/fund-sheet";
import { usePremium } from "@/components/billing/premium-provider";
import { BENEFITS } from "@/components/billing/premium-sheet";
import { EmptyState } from "@/components/feedback/states";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { AllReviewedArt, HomeFundArt } from "@/components/illustrations/scenes";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cancelAutopay, type Plan } from "@/lib/api/billing";
import { describeProblem, type Problem } from "@/lib/messages";
import { premiumUntil, rupees, shortDate, statusLine } from "@/lib/plan";

const price = (plan: Plan) => rupees(plan.price_minor ?? 0);

function fundLine(plan: Plan): string {
  const until = premiumUntil(plan);
  if (plan.state === "grace") return "Your last payment didn't go through. You'll still see the fund for a few days";
  if (plan.state === "free") return "Paused. Nothing is deleted, and your family's diary goes on";
  if (plan.renewal === "autopay" && plan.next_charge_on) {
    return plan.state === "trial" ? `Free until ${shortDate(plan.next_charge_on)}` : `Renews on ${shortDate(plan.next_charge_on)} with AutoPay`;
  }
  return until ? `On until ${shortDate(until)}` : "Premium is included for you and your family";
}

function heroLine(plan: Plan): string {
  if (plan.product === "home_fund") return fundLine(plan);
  const until = premiumUntil(plan);
  if (plan.state === "trial" && !plan.paid_through && until) return `Free trial until ${shortDate(until)}`;
  if (plan.state === "grace") return "Your last payment didn't go through — Premium continues for a few days";
  if (plan.awaiting_trial) return "Start your free trial in WhatsApp";
  if (plan.state === "free") return until ? `Premium ended on ${shortDate(until)}` : "You're on the free plan";
  if (plan.renewal === "autopay" && plan.next_charge_on) return `Renews on ${shortDate(plan.next_charge_on)} with AutoPay`;
  return until ? `Paid through ${shortDate(until)}` : "Premium";
}

function Renewal({ plan }: { plan: Plan }) {
  const { updatePlan } = useHouseholdAccess();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const until = premiumUntil(plan);
  const fund = plan.product === "home_fund";
  const lasts = fund ? "You'll see the Home Fund" : "Premium stays";

  async function turnOff() {
    setBusy(true);
    setProblem(null);
    try {
      updatePlan(await cancelAutopay());
      setConfirming(false);
    } catch (error) {
      setProblem(describeProblem(error, "AutoPay couldn't be turned off"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="renewal-title" className="surface rounded-3xl p-5 sm:p-6">
      <h2 id="renewal-title" className="text-lg font-semibold">
        Renewal
      </h2>
      {plan.renewal === "autopay" ? (
        <>
          <p className="mt-1 text-sm leading-relaxed text-ink-soft">
            {plan.autopay_status === "authenticated"
              ? `AutoPay is scheduled. Your first ${price(plan)} debit is ${plan.next_charge_on ? shortDate(plan.next_charge_on) : "after your trial"}.`
              : plan.autopay_status === "pending"
                ? "Payment pending. Razorpay is checking or retrying the debit."
                : plan.autopay_status === "halted" || plan.autopay_status === "paused"
                  ? "AutoPay needs attention. Turn it off to set it up again."
                  : `AutoPay is on. ${price(plan)} renews ${plan.period === "year" ? "yearly" : "monthly"}${plan.next_charge_on ? ` · next debit ${shortDate(plan.next_charge_on)}` : ""}.`}
          </p>
          {problem && <ProblemNotice className="mt-3" problem={problem} />}
          <Button variant="outline" className="mt-4" onClick={() => setConfirming(true)}>
            Turn off AutoPay
          </Button>
          <AlertDialog open={confirming} onOpenChange={(open) => !busy && setConfirming(open)}>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Turn off AutoPay?</AlertDialogTitle>
                <AlertDialogDescription>
                  This stops future debits. {until ? `${lasts} until ${shortDate(until)}.` : "You can set up AutoPay again any time."}
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel disabled={busy}>Keep AutoPay</AlertDialogCancel>
                <AlertDialogAction
                  variant="destructive"
                  disabled={busy}
                  onClick={(event) => {
                    event.preventDefault();
                    void turnOff();
                  }}
                >
                  {busy ? "Turning off…" : "Turn off AutoPay"}
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </>
      ) : (
        <p className="mt-1 text-sm leading-relaxed text-ink-soft">
          {plan.renewal === "off"
            ? `AutoPay is off. ${until && new Date(until) > new Date() ? `${fund ? "The Home Fund" : "Premium"} lasts until ${shortDate(until)}; ` : ""}pay again any time.`
            : plan.pays_home
              ? "Your free days start when you set up AutoPay. Your family never pays."
              : "Set up AutoPay to renew monthly with Razorpay."}
        </p>
      )}
    </section>
  );
}

/** Account menu → Plan: where the household sees, pays for and manages FinBoy Premium. */
export function PlanScreen() {
  const { plan, refresh, signIn } = useHouseholdAccess();
  const premium = usePremium();
  const router = useRouter();
  const params = useSearchParams();
  const payment = params.get("payment");
  const [paidVersion, setPaidVersion] = useState(0);

  if (!plan) {
    return (
      <div className="space-y-5">
        <PageHeader title="Your plan" />
        <EmptyState illustration={<AllReviewedArt />} title="Everything is included">
          Every FinBoy feature is available to your household. There is nothing to pay.
        </EmptyState>
      </div>
    );
  }

  if (plan.at_home) {
    return (
      <div className="space-y-5">
        <PageHeader title="Your plan" />
        <EmptyState illustration={<HomeFundArt />} title="FinBoy is free for you">
          {plan.premium
            ? "Everything in FinBoy comes with your Home Fund. There is nothing to pay."
            : "There is nothing to pay. Type what you spend any time. Voice notes and photos are paused for now."}
        </EmptyState>
      </div>
    );
  }

  const included = plan.state === "included";
  // Someone who pays for a Home Fund: on its plan already, or offered it with 30 free days.
  const fund = plan.product === "home_fund";
  const offered = plan.pays_home && !fund && !included;
  const benefits = fund || offered ? FUND_BENEFITS : BENEFITS;
  const name = fund || offered ? "Home Fund" : "FinBoy Premium";
  const per = plan.period === "year" ? "year" : "month";
  return (
    <div className="space-y-5">
      <PageHeader
        title="Your plan"
        description={
          included ? "FinBoy Premium" : offered ? "Home Fund · ₹299 a month or ₹2,999 a year · cancel any time" : `${name} · ${price(plan)} a ${per} · cancel any time`
        }
      />
      {payment && (
        <PaymentResult
          paymentId={payment}
          onPaid={() => {
            void refresh();
            setPaidVersion((value) => value + 1);
          }}
          onDone={() => router.replace("/plan")}
          onRetry={() => {
            router.replace("/plan");
            premium.open();
          }}
        />
      )}
      {included ? (
        <section className="surface flex items-start gap-3 rounded-3xl p-5 sm:p-6">
          <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-positive" aria-hidden="true" />
          <p className="text-sm leading-relaxed">Premium is included for your household. There is nothing to pay.</p>
        </section>
      ) : (
        <section aria-labelledby="plan-hero" className="solid-hero rounded-3xl p-5 sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold">{name}</p>
            <Badge className="bg-white/60 text-ink">{statusLine(plan).replace("Home Fund · ", "")}</Badge>
          </div>
          {offered ? (
            <>
              <p id="plan-hero" className="mt-3 text-[2.5rem] leading-none font-extrabold tracking-[-0.045em]">
                See what&apos;s left at home
              </p>
              <p className="mt-2 text-sm text-sunflower-ink">
                {plan.renewal === "autopay"
                  ? "Premium comes with it, and your ₹99 AutoPay ends by itself, so you never pay for both."
                  : "FinBoy Premium comes with it, for you and your family."}
              </p>
            </>
          ) : (
            <>
              <p id="plan-hero" className="mt-3 text-[2.5rem] leading-none font-extrabold tracking-[-0.045em] tabular-nums">
                {price(plan)}
                <span className="text-lg font-semibold tracking-normal"> / {per}</span>
              </p>
              <p className="mt-2 text-sm text-sunflower-ink">{heroLine(plan)}</p>
            </>
          )}
          {plan.awaiting_trial && signIn?.whatsapp_number && (
            <Button asChild size="lg" className="mt-5">
              <a href={`https://wa.me/${signIn.whatsapp_number}`}>Open FinBoy on WhatsApp</a>
            </Button>
          )}
          {plan.can_pay && !plan.awaiting_trial && (
            <Button size="lg" className="mt-5" onClick={() => premium.open()}>
              {offered || fund ? "See the Home Fund's plans" : "Set up AutoPay"}
            </Button>
          )}
        </section>
      )}

      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-2">
        <section aria-labelledby="included-title" className="surface rounded-3xl p-5 sm:p-6">
          <h2 id="included-title" className="text-lg font-semibold">
            {fund || offered ? "What the Home Fund gives" : plan.premium ? "What's included" : "What Premium adds"}
          </h2>
          <ul className="mt-3 space-y-3">
            {benefits.map(({ key, text }) => (
              <li key={key} className="flex items-start gap-3 text-sm leading-snug">
                {plan.premium || offered ? (
                  <Check className="mt-0.5 size-4 shrink-0 text-positive" aria-hidden="true" />
                ) : (
                  <Lock className="mt-0.5 size-4 shrink-0 text-ink-soft" aria-hidden="true" />
                )}
                {text}
              </li>
            ))}
          </ul>
          <p className="mt-4 text-xs leading-relaxed text-ink-soft">
            {fund || offered
              ? "Your family's diary and their line with what's left are always free."
              : "Always free: typed entries on the web, Home, Transactions, Reports, budgets and your savings goal. The WhatsApp diary requires Premium after the trial."}
          </p>
        </section>
        {!included && <Renewal plan={plan} />}
        {!included && <PaymentHistory version={paidVersion} />}
      </div>

      {!included && (
        <p className="text-center text-xs text-ink-soft">
          <Link href="/refund-policy" className="underline underline-offset-2">
            Refunds and cancellation
          </Link>{" "}
          ·{" "}
          <Link href="/terms" className="underline underline-offset-2">
            Terms
          </Link>{" "}
          ·{" "}
          <Link href="/contact" className="underline underline-offset-2">
            Contact
          </Link>
        </p>
      )}
    </div>
  );
}
