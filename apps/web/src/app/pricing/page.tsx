import { Check } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage } from "@/components/legal/legal-page";
import { BUSINESS, PREMIUM_PRICE } from "@/lib/business";
import { HOME_FUND_PAGE } from "@/lib/home-fund-page";
import { FREE_FEATURES, HOME_FUND_FEATURES, HOME_FUND_PRICE, PREMIUM_FEATURES, TRIAL_DAYS } from "@/lib/pricing";

export const metadata: Metadata = {
  robots: { index: true, follow: true },
  alternates: { canonical: "/pricing" },
  title: "Pricing",
  description: `Track expenses and ask questions by text for free on the web. Premium adds the WhatsApp diary, voice, photo reading and statement import for ${PREMIUM_PRICE} a month after a ${TRIAL_DAYS}-day trial.`,
};

function Features({ items }: { items: readonly string[] }) {
  return (
    <div role="list" className="mt-5 space-y-2.5 text-sm">
      {items.map((text) => (
        <p role="listitem" key={text} className="mt-0! flex items-start gap-2.5">
          <Check className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {text}
        </p>
      ))}
    </div>
  );
}

export default function PricingPage() {
  return (
    <LegalPage title="Pricing" updated="15 November 2026">
      <p>
        Use FinBoy for free on the web. Premium adds the WhatsApp diary, voice, photo reading and statement import, for{" "}
        {PREMIUM_PRICE} a month — and every new household gets its first {TRIAL_DAYS} days of
        Premium free.
      </p>

      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        <section aria-labelledby="free-plan" className="rounded-3xl bg-well p-6 ring-1 ring-ink/5">
          <h2 id="free-plan" className="mt-0!">
            Free
          </h2>
          <p className="text-4xl font-extrabold tracking-[-0.04em] tabular-nums">₹0</p>
          <p className="text-sm text-ink-soft">For as long as you like.</p>
          <Features items={FREE_FEATURES} />
        </section>
        <section aria-labelledby="premium-plan" className="moment rounded-3xl p-6">
          <h2 id="premium-plan" className="mt-0!">
            Premium
          </h2>
          <p className="text-4xl font-extrabold tracking-[-0.04em] tabular-nums">
            {PREMIUM_PRICE}
            <span className="text-base font-semibold tracking-normal"> a month</span>
          </p>
          <p className="text-sm font-semibold">First {TRIAL_DAYS} days free.</p>
          <Features items={PREMIUM_FEATURES} />
        </section>
      </div>

      {HOME_FUND_PAGE && (
        <section aria-labelledby="fund-plan" className="mt-4 rounded-3xl bg-well p-6 ring-1 ring-ink/5">
          <h2 id="fund-plan" className="mt-0!">
            Home Fund
          </h2>
          <p className="text-4xl font-extrabold tracking-[-0.04em] tabular-nums">
            {HOME_FUND_PRICE.month}
            <span className="text-base font-semibold tracking-normal"> a month, or {HOME_FUND_PRICE.year} a year</span>
          </p>
          <p className="text-sm text-ink-soft">
            For someone who sends money home. They pay, the family never does. First {TRIAL_DAYS} days free, once.
          </p>
          <Features items={HOME_FUND_FEATURES} />
          <p className="mt-5 text-sm">
            <Link href="/home-fund" className="font-semibold underline underline-offset-4">
              How the Home Fund works
            </Link>
          </p>
        </section>
      )}

      <h2>Your free month</h2>
      <ul>
        <li>
          For web signups, the trial starts when you join FinBoy. Households that joined before
          Premium launched get their {TRIAL_DAYS} days from launch day.
        </li>
        <li>
          If you join directly in WhatsApp, you may need to set up recurring payment to start
          your trial. The offer shows your first {PREMIUM_PRICE} billing date before you continue.
          Razorpay may debit ₹5 to verify your payment method and will automatically refund it.
        </li>
        <li>
          When the trial ends, you can keep using the Free plan on the web and access all your records.
          Continuing the WhatsApp diary requires Premium. Razorpay charges only after you approve AutoPay.
        </li>
        <li>
          Your first monthly debit is due when your trial ends if recurring payment is set up.
        </li>
      </ul>

      <h2>Paying</h2>
      <ul>
        <li>
          Pay from Plan in the web app, or from the link FinBoy sends you on WhatsApp. Razorpay Checkout lets you authorize UPI AutoPay or an eligible recurring card.
        </li>
        <li>
          {PREMIUM_PRICE} is the full price; FinBoy adds no fees. Each payment adds one calendar
          month — for example, 2 December to 2 January.
        </li>
        <li>
          Premium renews by AutoPay. You can turn it off from Plan, your UPI app or your bank. Your bank may show a temporary verification charge when you authorize before the first debit.
        </li>
      </ul>

      <h2>How Premium is delivered</h2>
      <p>
        Premium is an online service; nothing is shipped. It switches on as soon as Razorpay confirms
        your subscription payment or, for a new trial that requires setup, your recurring payment
        setup. Premium switches on for the web and WhatsApp together.
      </p>

      <h2>Stopping and refunds</h2>
      <p>
        Cancel anytime. Premium lasts through the rest of your trial or the month you paid for. Our{" "}
        <Link href="/refund-policy" className="font-semibold underline underline-offset-4">
          cancellation and refund policy
        </Link>{" "}
        covers refunds and failed payments. Questions? Write to{" "}
        <a href={`mailto:${BUSINESS.email}`} className="font-semibold underline underline-offset-4">
          {BUSINESS.email}
        </a>
        .
      </p>
    </LegalPage>
  );
}
