"use client";

import { Camera, FileText, LoaderCircle, Lock, MessageCircle, MessageCircleQuestion, Mic } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { FundOffer } from "@/components/billing/fund-offer";
import { PaymentResult, useReceipt } from "@/components/billing/payment-result";
import { TrialOffer } from "@/components/billing/trial-offer";
import { Brand } from "@/components/brand";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { FreeMonthArt, SmallHomeFundArt } from "@/components/illustrations/scenes";
import { Button } from "@/components/ui/button";
import {
  confirmCheckout,
  type FundProduct,
  getPayLink,
  getReceipt,
  type PayLink,
  reportTrialStep,
  startLinkCheckout,
  type StopReason,
} from "@/lib/api/billing";
import { isAbort } from "@/lib/api/http";
import { FUND_PAY_WORDS, fundDescription } from "@/lib/fund-pay-copy";
import { isInAppBrowser } from "@/lib/in-app-browser";
import { describeProblem, hasCode, type Problem } from "@/lib/messages";
import { PAY_WORDS, payDate, type PayLanguage } from "@/lib/pay-copy";
import { premiumUntil, rupees } from "@/lib/plan";
import { loadRazorpay, openRazorpay } from "@/lib/razorpay";
import { cn } from "@/lib/utils";

const ICONS = [Mic, MessageCircleQuestion, Camera, FileText] as const;
const LANGUAGES: readonly PayLanguage[] = ["en", "hi", "ml"];
const TOKEN_KEY = "finboy-pay-link";
// How long the page keeps looking for a confirmation after Razorpay's window is closed.
const AFTER_CLOSING_MS = 120_000;
// The token in memory too, for browsers that refuse session storage.
let remembered: string | null = null;

/** The pay link's token: in the URL fragment when the link is opened, then in this tab only. */
function readToken(): string | null {
  const fromHash = window.location.hash.slice(1);
  if (fromHash) {
    remembered = fromHash;
    return fromHash;
  }
  try {
    return sessionStorage.getItem(TOKEN_KEY) ?? remembered;
  } catch {
    return remembered;
  }
}

/** Keeps the token for this tab and takes it out of the address bar, so it never sits in history
 *  or reaches a server log. An app's own browser keeps it in the address: many can't open a payment
 *  app, and "Open in Chrome" passes on only the address. */
function keepToken(token: string) {
  try {
    sessionStorage.setItem(TOKEN_KEY, token);
  } catch {
    // Kept in memory instead (readToken).
  }
  if (isInAppBrowser(navigator.userAgent)) return;
  history.replaceState(null, "", window.location.pathname + window.location.search);
}

/** Another pay link opened in the same tab changes only the fragment. */
function onHashChange(changed: () => void) {
  window.addEventListener("hashchange", changed);
  return () => window.removeEventListener("hashchange", changed);
}

/**
 * The page a WhatsApp pay link opens: no sign-in, in the chat's language, showing only the price,
 * the first payment date and the result after Razorpay Checkout. Someone who pays for a Home Fund
 * sees that offer; someone at home in one sees that there is nothing to pay.
 */
export function PayScreen() {
  const payment = useSearchParams().get("payment");
  // Undefined until the browser has been read (the server has no fragment).
  const token = useSyncExternalStore(onHashChange, readToken, () => undefined);
  // Each link starts afresh, with its own language, plan and answers.
  return <PayPage key={token ?? ""} token={token} payment={payment} />;
}

function PayPage({ token, payment }: { token: string | null | undefined; payment: string | null }) {
  const router = useRouter();
  const [link, setLink] = useState<PayLink | null>(null);
  const [refused, setRefused] = useState(false);
  const [busy, setBusy] = useState(false);
  const [openCheckout, setOpenCheckout] = useState<{ id: string; waitMs: number } | null>(null);
  const [fundProduct, setFundProduct] = useState<FundProduct>("fund_month");
  const [reviewDate, setReviewDate] = useState(false);
  // After Razorpay's window is closed unfinished: asking what stopped them, then their answer.
  const [stopped, setStopped] = useState<"asking" | StopReason | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const language: PayLanguage = link?.language ?? "en";
  const words = PAY_WORDS[language];
  const fundWords = FUND_PAY_WORDS[language];
  const fundOffer = link?.fund_offer ?? null;
  const trialOffer = fundOffer ? null : link?.trial_offer;
  const pinned = fundOffer ?? trialOffer;
  // The household's number goes to Razorpay with Start, so nobody has to type it there.
  const sharesNumber = link?.can_prefill_whatsapp === true;
  const expired = refused || (token === null && !payment);

  useEffect(() => {
    if (!token) return;
    if (window.location.hash) keepToken(token);
    const controller = new AbortController();
    getPayLink(token, controller.signal).then(
      (view) => {
        setLink(view);
      },
      (error: unknown) => {
        if (isAbort(error)) return;
        if (hasCode(error, "link_expired")) setRefused(true);
        else setProblem(describeProblem(error, PAY_WORDS.en.failedTitle));
      },
    );
    return () => controller.abort();
  }, [token, payment]);

  // Returning from a UPI app can leave Razorpay's modal open without a browser callback.
  // The signed webhook can verify the trial independently. A full navigation removes the modal.
  useReceipt(openCheckout?.id ?? null, () => {
    if (openCheckout) window.location.replace(`/pay?payment=${openCheckout.id}`);
  }, openCheckout?.waitMs);

  /** Someone who approved in their payment app may close the window before it says so. If the
   *  confirmation comes a little later still, the page moves on to the result by itself. */
  async function closedUnfinished(payToken: string, checkoutId: string) {
    const receipt = await getReceipt(checkoutId).catch(() => null);
    if (receipt?.status === "scheduled" || receipt?.status === "paid") {
      router.replace(`/pay?payment=${checkoutId}`);
      return;
    }
    reportTrialStep(payToken, { step: "closed" });
    setStopped("asking");
    setOpenCheckout({ id: checkoutId, waitMs: AFTER_CLOSING_MS });
  }

  function answer(reason: StopReason) {
    if (token) reportTrialStep(token, { step: "stopped", reason });
    setStopped(reason);
  }

  async function pay() {
    if (!token) return;
    setBusy(true);
    setProblem(null);
    setReviewDate(false);
    setStopped(null);
    try {
      await loadRazorpay();
      const checkout = await startLinkCheckout(
        token,
        sharesNumber,
        trialOffer?.token,
        fundOffer ? { product: fundProduct, offer: fundOffer } : undefined,
      );
      if (pinned) {
        const untilExpiry = Date.parse(pinned.expires_at) - Date.now();
        setOpenCheckout({ id: checkout.checkout_id, waitMs: Math.max(0, untilExpiry) + 60_000 });
      }
      const authorization = await openRazorpay(checkout, {
        hindi: language === "hi",
        ...(fundOffer ? { description: fundDescription(fundOffer, fundProduct) } : {}),
        ...(trialOffer ? { onFailed: (failure) => reportTrialStep(token, { step: "failed", failure }) } : {}),
      });
      setOpenCheckout(null);
      if (!authorization) {
        if (pinned) await closedUnfinished(token, checkout.checkout_id);
        return;
      }
      try {
        await confirmCheckout(authorization, token);
      } finally {
        router.replace(`/pay?payment=${checkout.checkout_id}`);
      }
    } catch (error) {
      setOpenCheckout(null);
      if (hasCode(error, "trial_offer_expired")) {
        try {
          setLink(await getPayLink(token));
          setReviewDate(true);
        } catch (refreshError) {
          setProblem(describeProblem(refreshError, words.failedTitle));
        }
      } else setProblem(describeProblem(error, words.failedTitle));
    } finally {
      setBusy(false);
    }
  }

  const plan = link?.plan ?? null;
  const until = plan ? premiumUntil(plan) : null;
  const backToChat = link?.whatsapp_number
    ? `https://wa.me/${link.whatsapp_number}`
    : null;

  const startingFund = !payment && !expired && fundOffer !== null;
  const startingTrial = !payment && !expired && !startingFund && plan?.awaiting_trial === true;
  const Drawing = startingFund ? SmallHomeFundArt : startingTrial ? FreeMonthArt : null;

  return (
    <main className="moment moment-page min-h-dvh" lang={language}>
      <div className="mx-auto flex min-h-dvh max-w-md flex-col gap-6 px-5 py-10 sm:px-8">
        {/* The drawing hangs beside the logo, which stays where it was while the link loaded. */}
        <div className={cn("flex", Drawing && "-mt-4 -mb-3 items-start justify-between gap-4")}>
          <Brand className={Drawing ? "mt-4" : ""} />
          {Drawing && <Drawing className="w-[6.25rem] shrink-0 sm:w-32" />}
        </div>
        {payment ? (
          <>
            <PaymentResult
              paymentId={payment}
              words={words.result}
              fundWords={fundWords.result}
              formatDate={(value) => payDate(value, language)}
              onPage
              onDone={() => (backToChat ? window.location.assign(backToChat) : router.replace("/pay"))}
              onRetry={() => router.replace("/pay")}
            />
            {backToChat && (
              <Button asChild variant="outline">
                <a href={backToChat}>
                  <MessageCircle aria-hidden="true" /> {words.back}
                </a>
              </Button>
            )}
          </>
        ) : expired ? (
          <div role="alert" className="space-y-3 rounded-3xl bg-white/55 p-5 text-base leading-relaxed">
            {/* An expired link no longer says which language the chat uses, so say it in all three. */}
            {link ? (
              <p>{words.expired}</p>
            ) : (
              LANGUAGES.map((code) => (
                <p key={code} lang={code}>
                  {PAY_WORDS[code].expired}
                </p>
              ))
            )}
          </div>
        ) : !plan ? (
          problem ? (
            <ProblemNotice problem={problem} />
          ) : (
            <p role="status" className="flex items-center gap-2 text-sm text-sunflower-ink">
              <LoaderCircle className="size-4 motion-safe:animate-spin" aria-hidden="true" />
              {words.loading}
            </p>
          )
        ) : fundOffer ? (
          <FundOffer
            language={language}
            offer={fundOffer}
            product={fundProduct}
            onProduct={setFundProduct}
            onPremium={plan.product === "premium" && plan.renewal === "autopay"}
            sharesNumber={sharesNumber}
            busy={busy}
            refreshed={reviewDate}
            unfinished={stopped !== null}
            problem={problem}
            onStart={() => void pay()}
          />
        ) : plan.at_home || plan.price_minor === null || plan.product === "home_fund" ? (
          <>
            <header>
              <h1 className="text-[2.25rem] leading-[1.1] font-extrabold tracking-[-0.04em] text-balance">
                {plan.product === "home_fund" ? fundWords.result.paid : fundWords.freeTitle}
              </h1>
              <p className="mt-3 text-base leading-relaxed text-sunflower-ink">
                {plan.product !== "home_fund"
                  ? fundWords.freeDetail
                  : plan.next_charge_on
                    ? fundWords.next(payDate(`${plan.next_charge_on}T12:00:00+05:30`, language))
                    : until
                      ? fundWords.result.paidThrough(payDate(until, language))
                      : fundWords.lead}
              </p>
            </header>
            {backToChat && (
              <Button asChild>
                <a href={backToChat}>
                  <MessageCircle aria-hidden="true" /> {words.back}
                </a>
              </Button>
            )}
          </>
        ) : startingTrial ? (
          <TrialOffer
            language={language}
            offer={plan.can_pay ? (trialOffer ?? null) : null}
            sharesNumber={sharesNumber}
            busy={busy}
            refreshed={reviewDate}
            stopped={stopped}
            problem={problem}
            onStart={() => void pay()}
            onAnswer={answer}
          />
        ) : (
          <>
            <header>
              <h1 className="text-sm font-semibold tracking-wide text-sunflower-ink uppercase">{words.title}</h1>
              <p className="mt-2 text-[2.75rem] leading-none font-extrabold tracking-[-0.045em] tabular-nums">
                {rupees(plan.price_minor)}
                <span className="text-lg font-semibold tracking-normal"> {words.perMonth}</span>
              </p>
              <p className="mt-3 text-base leading-relaxed text-sunflower-ink">{words.lead}</p>
            </header>
            <ul className="space-y-3">
              {words.benefits.map((text, index) => {
                const Icon = ICONS[index] ?? Mic;
                return (
                  <li key={text} className="flex items-center gap-3 text-base">
                    <span className="grid size-9 shrink-0 place-items-center rounded-full bg-white/55">
                      <Icon className="size-4" aria-hidden="true" />
                    </span>
                    {text}
                  </li>
                );
              })}
            </ul>
            {plan.can_pay ? (
              <form
                className="space-y-4"
                onSubmit={(event) => {
                  event.preventDefault();
                  void pay();
                }}
              >
                {until && new Date(until) > new Date() && (
                  <p className="rounded-2xl bg-white/55 p-3 text-sm leading-relaxed">
                    {plan.state === "trial" && !plan.paid_through
                      ? words.trial(payDate(until, language))
                      : words.next(payDate(until, language))}
                  </p>
                )}
                {problem && <ProblemNotice problem={problem} />}
                <Button type="submit" size="lg" className="w-full" disabled={busy}>
                  {busy ? (
                    <>
                      <LoaderCircle className="motion-safe:animate-spin" aria-hidden="true" /> {words.opening}
                    </>
                  ) : (
                    words.pay
                  )}
                </Button>
                <p className="flex items-start gap-2 text-xs leading-relaxed text-sunflower-ink">
                  <Lock className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    {words.secure} {words.autopay} {sharesNumber && <>{words.numberShared} </>}
                    <Link href="/terms" className="underline underline-offset-2">
                      {words.terms}
                    </Link>{" "}
                    ·{" "}
                    <Link href="/refund-policy" className="underline underline-offset-2">
                      {words.refunds}
                    </Link>
                  </span>
                </p>
              </form>
            ) : (
              <div className="space-y-3">
                <p className="rounded-2xl bg-white/55 p-4 text-base">
                  {plan.autopay_status === "authenticated" && plan.next_charge_on
                    ? words.result.scheduledFor(payDate(`${plan.next_charge_on}T12:00:00+05:30`, language))
                    : until ? words.allSet(payDate(until, language)) : words.unavailable}
                </p>
                {backToChat && (
                  <Button asChild>
                    <a href={backToChat}>
                      <MessageCircle aria-hidden="true" /> {words.back}
                    </a>
                  </Button>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </main>
  );
}
