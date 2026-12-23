"use client";

import { Camera, CircleCheck, FileText, LoaderCircle, Lock, MessageCircle, MessageCircleQuestion, Mic } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { PaymentResult, useReceipt } from "@/components/billing/payment-result";
import { Brand } from "@/components/brand";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { Button } from "@/components/ui/button";
import { confirmCheckout, getPayLink, type PayLink, startLinkCheckout } from "@/lib/api/billing";
import { isAbort } from "@/lib/api/http";
import { describeProblem, hasCode, type Problem } from "@/lib/messages";
import { PAY_WORDS, TRIAL_OFFER_WORDS, payDate, trialChargeDate, type PayLanguage } from "@/lib/pay-copy";
import { premiumUntil, rupees } from "@/lib/plan";
import { loadRazorpay, openRazorpay } from "@/lib/razorpay";

const ICONS = [Mic, MessageCircleQuestion, Camera, FileText] as const;
const LANGUAGES: readonly PayLanguage[] = ["en", "hi", "ml"];
const TOKEN_KEY = "finboy-pay-link";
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
 *  or reaches a server log. */
function keepToken(token: string) {
  try {
    sessionStorage.setItem(TOKEN_KEY, token);
  } catch {
    // Kept in memory instead (readToken).
  }
  history.replaceState(null, "", window.location.pathname + window.location.search);
}

/** Another pay link opened in the same tab changes only the fragment. */
function onHashChange(changed: () => void) {
  window.addEventListener("hashchange", changed);
  return () => window.removeEventListener("hashchange", changed);
}

/**
 * The page a WhatsApp pay link opens: no sign-in, in the chat's language, showing only the price,
 * the trial date and the result after Razorpay Checkout.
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
  const [openTrial, setOpenTrial] = useState<{ id: string; waitMs: number } | null>(null);
  const [useWhatsApp, setUseWhatsApp] = useState(false);
  const [reviewDate, setReviewDate] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const language: PayLanguage = link?.language ?? "en";
  const words = PAY_WORDS[language];
  const trialWords = TRIAL_OFFER_WORDS[language];
  const trialOffer = link?.trial_offer;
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
  useReceipt(openTrial?.id ?? null, () => {
    if (openTrial) window.location.replace(`/pay?payment=${openTrial.id}`);
  }, openTrial?.waitMs);

  async function pay() {
    if (!token) return;
    setBusy(true);
    setProblem(null);
    setReviewDate(false);
    try {
      await loadRazorpay();
      const checkout = await startLinkCheckout(token, useWhatsApp, trialOffer?.token);
      if (trialOffer) {
        const untilExpiry = Date.parse(trialOffer.expires_at) - Date.now();
        setOpenTrial({ id: checkout.checkout_id, waitMs: Math.max(0, untilExpiry) + 60_000 });
      }
      const authorization = await openRazorpay(checkout);
      if (!authorization) return;
      try {
        await confirmCheckout(authorization, token);
      } finally {
        router.replace(`/pay?payment=${checkout.checkout_id}`);
      }
    } catch (error) {
      if (hasCode(error, "trial_offer_expired")) {
        try {
          setLink(await getPayLink(token));
          setReviewDate(true);
        } catch (refreshError) {
          setProblem(describeProblem(refreshError, words.failedTitle));
        }
      } else setProblem(describeProblem(error, words.failedTitle));
    } finally {
      setOpenTrial(null);
      setBusy(false);
    }
  }

  const plan = link?.plan ?? null;
  const until = plan ? premiumUntil(plan) : null;
  const backToChat = link?.whatsapp_number
    ? `https://wa.me/${link.whatsapp_number}`
    : null;

  const phoneOption = link?.can_prefill_whatsapp && (
    <label className="flex items-start gap-2 text-sm">
      <input
        type="checkbox"
        className="mt-1 size-4 accent-amber-500"
        checked={useWhatsApp}
        disabled={busy}
        onChange={(event) => setUseWhatsApp(event.target.checked)}
      />
      {words.prefillWhatsApp}
    </label>
  );

  if (!payment && !expired && plan?.awaiting_trial) {
    return (
      <main className="grid min-h-dvh place-items-center bg-neutral-950 px-4 py-8 text-neutral-100" lang={language}>
        <section aria-labelledby="trial-offer-title" className="w-full max-w-xl rounded-3xl border border-neutral-700 bg-neutral-900 p-5 sm:p-8">
          <h1 id="trial-offer-title" className="text-2xl font-semibold sm:text-3xl">{trialWords.title}</h1>
          <p className="mt-4 text-base text-neutral-200">{trialWords.lead}</p>
          <ul className="my-6 space-y-4">
            {trialWords.benefits.map((benefit) => (
              <li key={benefit} className="flex items-start gap-3">
                <CircleCheck className="mt-0.5 size-5 shrink-0 text-green-500" aria-hidden="true" />
                {benefit}
              </li>
            ))}
          </ul>
          <form className="space-y-4" onSubmit={(event) => { event.preventDefault(); void pay(); }}>
            {trialOffer && plan.can_pay && (
              <>
                <p id="trial-payment-terms" className="text-sm leading-relaxed text-neutral-200">
                  {trialWords.verification} {trialWords.first}{" "}
                  <strong className="text-white">{trialChargeDate(trialOffer.first_charge_at, language)} (IST)</strong>.{" "}
                  {trialWords.cancel}
                </p>
                {phoneOption}
                {reviewDate && <p role="status" className="text-sm text-amber-300">{trialWords.refreshed}</p>}
                <button
                  type="submit"
                  disabled={busy}
                  aria-describedby="trial-payment-terms"
                  className="flex min-h-12 w-full items-center justify-center rounded-xl bg-yellow-400 px-4 py-3 text-center font-semibold text-neutral-950 hover:bg-yellow-300 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-yellow-400 disabled:opacity-70"
                >
                  {busy ? words.opening : trialWords.start}
                </button>
              </>
            )}
            {!trialOffer && !problem && <p role="status" className="text-sm text-neutral-200">{words.unavailable}</p>}
            {problem && <ProblemNotice problem={problem} />}
          </form>
          <p className="mt-5 flex flex-wrap gap-x-3 text-xs text-neutral-200">
            <Link href="/terms" className="underline underline-offset-2">{words.terms}</Link>
            <Link href="/refund-policy" className="underline underline-offset-2">{words.refunds}</Link>
          </p>
        </section>
      </main>
    );
  }

  return (
    <main className="moment moment-page min-h-dvh" lang={language}>
      <div className="mx-auto flex min-h-dvh max-w-md flex-col gap-6 px-5 py-10 sm:px-8">
        <Brand />
        {payment ? (
          <>
            <PaymentResult
              paymentId={payment}
              words={words.result}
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
                {phoneOption}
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
                    {words.secure} {words.autopay}{" "}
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
