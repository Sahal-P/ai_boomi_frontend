import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { HomeFundArt } from "@/components/illustrations/scenes";
import { HOME_FUND_PAGE } from "@/lib/home-fund-page";

const WORDS = {
  en: {
    href: "/home-fund",
    title: "Does someone in your family live abroad?",
    body: "With a Home Fund, the person who sends the money and the family at home both see what's left.",
    link: "See the Home Fund",
  },
  ml: {
    href: "/ml/home-fund",
    title: "കുടുംബത്തിൽ ആരെങ്കിലും വിദേശത്തുണ്ടോ?",
    body: "ഹോം ഫണ്ടിൽ, പണം അയക്കുന്നയാൾക്കും വീട്ടുകാർക്കും ബാക്കി എത്രയെന്ന് കാണാം.",
    link: "ഹോം ഫണ്ട് കാണാം",
  },
} as const;

/** The way from FinBoy's other pages to the Home Fund's; nothing until the page exists. */
export function FundBand({ language }: { language: "en" | "ml" }) {
  if (!HOME_FUND_PAGE) return null;
  const words = WORDS[language];
  return (
    <section aria-labelledby="fund-band-title" lang={language} className="px-6 py-8 sm:px-10 sm:py-12 lg:px-16">
      <div className="surface mx-auto grid max-w-[1360px] items-center gap-6 rounded-[2rem] p-6 sm:grid-cols-[minmax(0,1fr)_14rem] sm:gap-10 sm:p-10">
        <div className="min-w-0">
          <h2 id="fund-band-title" className="text-[clamp(1.5rem,2.6vw,2.2rem)] leading-[1.2] font-semibold tracking-[-0.03em] text-balance text-ink">
            {words.title}
          </h2>
          <p className="mt-3 max-w-xl leading-relaxed text-ink-soft">{words.body}</p>
          <Link href={words.href} className="lg-static mt-6 inline-flex h-12 items-center gap-2 rounded-full px-6 text-sm font-semibold text-ink hover:-translate-y-0.5">
            {words.link} <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
        </div>
        <HomeFundArt className="mx-auto w-full max-w-56 max-sm:order-first" />
      </div>
    </section>
  );
}
