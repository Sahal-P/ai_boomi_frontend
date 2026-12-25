"use client";

import { BellRing, CalendarCheck, Heart } from "lucide-react";
import type { ReactNode } from "react";
import { FundChoice } from "@/components/billing/fund-choice";
import { OfferBenefits, OfferButton, OfferHeader, OfferLinks, OfferNote, OfferSteps, reveal } from "@/components/billing/offer-parts";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import type { FundOffer as Offer, FundProduct } from "@/lib/api/billing";
import { FUND_PAY_WORDS, fundPrice } from "@/lib/fund-pay-copy";
import type { Problem } from "@/lib/messages";
import { PAY_WORDS, type PayLanguage, TRIAL_OFFER_WORDS, trialChargeDate } from "@/lib/pay-copy";

const ICONS = [CalendarCheck, BellRing, Heart] as const;

/** What happens after the button. Free or paid days still to run: ₹5 now and the first payment on
 *  its date. None left: the first payment now. */
export function fundSteps(offer: Offer, product: FundProduct, language: PayLanguage): ReactNode[] {
  const words = FUND_PAY_WORDS[language];
  const price = fundPrice(offer, product);
  if (!offer.first_charge_at) return [words.choose, words.approve[product](price), words.renews[product]];
  return [
    words.choose,
    words.check,
    <>
      {words.until.before}
      <strong className="font-bold whitespace-nowrap">{trialChargeDate(offer.first_charge_at, language)}</strong>
      {words.until.after[product](price)}
    </>,
  ];
}

/**
 * The Home Fund for the person who pays for it, opened from WhatsApp: 30 free days once, then
 * monthly or yearly. The same yellow page as the free trial (trial-offer.tsx).
 */
export function FundOffer({
  language,
  offer,
  product,
  onProduct,
  onPremium,
  sharesNumber,
  busy,
  refreshed,
  unfinished,
  problem,
  onStart,
}: {
  language: PayLanguage;
  offer: Offer;
  product: FundProduct;
  onProduct: (product: FundProduct) => void;
  /** They are on ₹99 AutoPay now, which ends once this is approved. */
  onPremium: boolean;
  sharesNumber: boolean;
  busy: boolean;
  refreshed: boolean;
  unfinished: boolean;
  problem: Problem | null;
  onStart: () => void;
}) {
  const words = FUND_PAY_WORDS[language];
  return (
    <form
      aria-labelledby="fund-offer-title"
      className="flex flex-col gap-5"
      onSubmit={(event) => {
        event.preventDefault();
        onStart();
      }}
    >
      <OfferHeader
        id="fund-offer-title"
        language={language}
        title={offer.free_month ? words.title : words.titleAgain}
        lead={words.lead}
      />
      <OfferBenefits benefits={words.benefits.map((text, index) => ({ text, icon: ICONS[index] ?? Heart }))} />
      <FundChoice language={language} offer={offer} value={product} onChange={onProduct} onYellow />
      <OfferSteps
        id="fund-payment-terms"
        steps={[...fundSteps(offer, product, language), ...(onPremium ? [words.moves] : [])]}
        stop={words.stop}
        shared={sharesNumber ? PAY_WORDS[language].numberShared : null}
      />
      {unfinished && <OfferNote>{words.unfinished}</OfferNote>}
      {refreshed && <OfferNote>{TRIAL_OFFER_WORDS[language].refreshed}</OfferNote>}
      {problem && (
        <div ref={reveal}>
          <ProblemNotice problem={problem} />
        </div>
      )}
      <OfferButton busy={busy} describedBy="fund-payment-terms" opening={PAY_WORDS[language].opening}>
        {offer.free_month ? words.start : words.again}
      </OfferButton>
      <OfferLinks language={language} />
    </form>
  );
}
