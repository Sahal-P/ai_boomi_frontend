import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage } from "@/components/legal/legal-page";
import { BUSINESS, PREMIUM_PRICE } from "@/lib/business";
import { HOME_FUND_PRICE } from "@/lib/pricing";

export const metadata: Metadata = {
  robots: { index: true, follow: true },
  alternates: { canonical: "/refund-policy" },
  title: "Cancellation and refund policy",
  description: "How to stop FinBoy Premium, and when money paid for it comes back.",
};

export default function RefundPolicyPage() {
  const email = (
    <a href={`mailto:${BUSINESS.email}`} className="font-semibold underline underline-offset-4">
      {BUSINESS.email}
    </a>
  );
  return (
    <LegalPage title="Cancellation and refund policy" updated="25 December 2026">
      <p>
        FinBoy Premium costs {PREMIUM_PRICE} a month and renews monthly through Razorpay AutoPay (see{" "}
        <Link href="/pricing" className="font-semibold underline underline-offset-4">
          Pricing
        </Link>
        ). A Home Fund costs {HOME_FUND_PRICE.month} a month or {HOME_FUND_PRICE.year} a year, renews the
        same way and includes Premium for both people. This page explains how to stop either one and
        when money comes back.
      </p>

      <h2>Cancelling</h2>
      <ul>
        <li>
          Paying month by month, there&apos;s nothing to cancel. If you don&apos;t pay again,
          Premium ends with the month you paid for and you move to Free. Your records stay.
        </li>
        <li>
          With AutoPay on, turn it off in the app (Plan → Turn off AutoPay) or from your UPI app or
          bank. Future subscription charges stop. Premium lasts through the rest of your trial or
          the month you paid for.
        </li>
        <li>
          A Home Fund&apos;s AutoPay also stops when either person leaves the fund. The person who
          paid keeps Premium until the month or year they paid for ends.
        </li>
        <li>Deleting your account also turns AutoPay off.</li>
      </ul>

      <h2>Refunds</h2>
      <ul>
        <li>Razorpay automatically refunds the ₹5 verification debit if one was made.</li>
        <li>
          A month or year you&apos;ve paid for isn&apos;t refunded, in full or in part, when you stop,
          leave a Home Fund or delete your account partway through it.
        </li>
        <li>
          If you were charged by mistake — twice for the same time, or after you turned AutoPay
          off — write to {email} and we&apos;ll refund that payment in full.
        </li>
        <li>
          If we stop offering Premium or the Home Fund, we&apos;ll refund any time you paid for but
          can&apos;t use.
        </li>
        <li>
          Refunds go back to the way you paid, through Razorpay, and usually reach you within 5–7
          working days of being issued.
        </li>
      </ul>

      <h2>Failed or pending payments</h2>
      <ul>
        <li>
          If a payment fails but money left your account, your bank returns it automatically,
          usually within 5–7 working days. You don&apos;t need to do anything.
        </li>
        <li>
          If a payment says &ldquo;Confirming with your bank&rdquo;, Premium switches on by itself
          once your bank confirms. If it still hasn&apos;t after a day, write to us.
        </li>
        <li>
          If an AutoPay renewal doesn&apos;t go through, Premium continues for 3 days while FinBoy
          tries again. After that AutoPay stops and you move to Free; you can pay again at any
          time.
        </li>
      </ul>

      <h2>Asking for a refund</h2>
      <p>
        Write to {email} with the date and amount of the payment. Never send your card number, UPI
        PIN, OTP or bank password: FinBoy will never ask for them. Our{" "}
        <Link href="/contact" className="font-semibold underline underline-offset-4">
          contact page
        </Link>{" "}
        has our other details.
      </p>
    </LegalPage>
  );
}
