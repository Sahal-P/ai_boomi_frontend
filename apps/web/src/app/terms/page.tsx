import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage } from "@/components/legal/legal-page";
import { BUSINESS, PREMIUM_PRICE } from "@/lib/business";
import { HOME_FUND_PRICE, TRIAL_DAYS } from "@/lib/pricing";

export const metadata: Metadata = {
  robots: { index: true, follow: true },
  alternates: { canonical: "/terms" },
  title: "Terms",
  description: "The plain-language terms for using FinBoy.",
};

export default function TermsPage() {
  return (
    <LegalPage title="Terms" updated="25 December 2026">
      <p>
        FinBoy helps you track your own money by WhatsApp, voice or the web.{" "}
        {BUSINESS.name ? `It is run by ${BUSINESS.name} and is still in beta.` : "It is still in beta."}{" "}
        FinBoy is free to use, and Premium costs{" "}
        {PREMIUM_PRICE} a month after the first {TRIAL_DAYS} days free. By creating an account or using FinBoy
        you agree to these terms.
      </p>

      <h2>What FinBoy is — and isn&apos;t</h2>
      <ul>
        <li>
          FinBoy shows totals from the records you add, confirm or import. It is not your bank,
          and your actual bank balance may differ.
        </li>
        <li>
          FinBoy explains and models cash flow; it never recommends a fund, stock or other
          investment, and it is not financial, tax or legal advice.
        </li>
        <li>FinBoy never moves money and never asks for bank passwords, PINs or OTPs.</li>
      </ul>

      <h2>Your account</h2>
      <ul>
        <li>
          One account is for one household. A Home Fund links two accounts without joining them. Keep
          your phone and Google account secure.
        </li>
        <li>
          Only confirm a WhatsApp sign-in card if you started signing in yourself, just now. Never
          send a code someone else gave you.
        </li>
        <li>You are responsible for checking records before you confirm them.</li>
      </ul>

      <h2>Messages, voice notes and photos</h2>
      <ul>
        <li>
          Using FinBoy means your WhatsApp messages, voice notes (the recording and the words
          heard) and photos are kept.
        </li>
        <li>
          The FinBoy team can see them, to help you and to fix mistakes. A photo is kept as you
          sent it.
        </li>
        <li>Card numbers, UPI IDs and login codes that you type are hidden before a message is kept.</li>
        <li>Clear chat history, or delete your account, to remove them.</li>
      </ul>

      <h2>Home Fund</h2>
      <ul>
        <li>
          A Home Fund is one balance shared by someone who sends money home and one person at home.
          FinBoy only keeps count: it never holds, sends or moves the money.
        </li>
        <li>
          The person at home decides what is shared beyond the totals. Our{" "}
          <Link href="/privacy-policy" className="font-semibold underline underline-offset-4">
            privacy policy
          </Link>{" "}
          says who sees what.
        </li>
        <li>
          Only the person who sends the money pays: {HOME_FUND_PRICE.month} a month or{" "}
          {HOME_FUND_PRICE.year} a year by AutoPay, with Premium for both people. The first {TRIAL_DAYS}{" "}
          days are free, once per person. Someone already on Premium moves over and never pays for
          both.
        </li>
        <li>
          Starting a fund, inviting someone and joining are free. After five entries at home and the
          first weekly summary, the sender&apos;s side waits until they set up AutoPay.
        </li>
        <li>
          Either person can leave at any time, which closes the fund and cancels its AutoPay. If a
          payment fails, the sender&apos;s side pauses after three days. Nothing is deleted.
        </li>
      </ul>

      <h2>Premium and payments</h2>
      <ul>
        <li>
          Premium adds voice notes and spoken replies, reading photos and screenshots,
          and Google Pay statement import. Typed questions to Ask FinBoy are free, subject to daily limits. See{" "}
          <Link href="/pricing" className="font-semibold underline underline-offset-4">
            Pricing
          </Link>
          .
        </li>
        <li>
          New households get {TRIAL_DAYS} days of Premium free. Direct WhatsApp signups may need to
          set up recurring payment through Razorpay before the trial starts. The offer shows the
          first billing date and any temporary verification debit. You can continue on the Free web
          plan. The WhatsApp diary requires an active trial or Premium.
        </li>
        <li>
          Premium costs {PREMIUM_PRICE} a month. Each payment adds one calendar month, starting
          when your trial or your current paid month ends.
        </li>
        <li>
          Payments are handled by Razorpay, our payment partner. FinBoy never sees or keeps your card,
          UPI or bank details.
        </li>
        <li>
          Monthly renewal requires UPI AutoPay or an eligible card. You can turn AutoPay off at any time from Plan, your UPI app or your bank. If a scheduled debit fails, Premium continues for up to three days while Razorpay retries.
        </li>
        <li>
          We&apos;ll tell you at least 30 days before a price change, and a new price never applies
          to time you&apos;ve already paid for.
        </li>
        <li>
          Stopping, refunds and failed payments are covered by our{" "}
          <Link href="/refund-policy" className="font-semibold underline underline-offset-4">
            cancellation and refund policy
          </Link>
          .
        </li>
      </ul>

      <h2>Fair use</h2>
      <p>
        On every plan, each household has a daily limit on voice and AI requests, and the number of
        new accounts is limited. Don&apos;t misuse FinBoy, send it other people&apos;s information,
        or try to reach records that aren&apos;t yours.
      </p>

      <h2>Changes and ending</h2>
      <p>
        FinBoy is a beta: features may change or stop. We&apos;ll tell you on WhatsApp or here before
        any change that affects your data or what you pay for, and if we stop offering Premium or
        the Home Fund we&apos;ll refund any time you paid for but can&apos;t use. You can delete your
        account at any time from Privacy &amp; data.
      </p>

      <h2>Contact</h2>
      <p>
        Questions or complaints: write to{" "}
        <a href={`mailto:${BUSINESS.email}`} className="font-semibold underline underline-offset-4">
          {BUSINESS.email}
        </a>{" "}
        or see our{" "}
        <Link href="/contact" className="font-semibold underline underline-offset-4">
          contact page
        </Link>
        .
      </p>
    </LegalPage>
  );
}
