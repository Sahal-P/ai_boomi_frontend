import { Check, ChevronDown, ChevronsRight, EyeOff } from "lucide-react";
import Link from "next/link";
import { Brand } from "@/components/brand";
import { HomeFundArt } from "@/components/illustrations/scenes";
import { SiteFooter } from "@/components/marketing/final-cta";
import { FundChat } from "@/components/marketing/fund-chats";
import { StartLink, WhatsAppEntryProvider } from "@/components/marketing/start-link";
import type { FundLandingCopy } from "@/lib/fund-landing-copy";

function Start({ labels }: { labels: FundLandingCopy["start"] }) {
  return (
    <StartLink
      labels={labels}
      dashboard="/fund"
      className="group lg-prominent inline-flex h-14 items-center gap-3 rounded-full p-1 pr-7 text-base font-semibold hover:-translate-y-0.5"
      before={
        <span className="lg-knob grid h-12 w-16 place-items-center rounded-full text-ink transition-transform duration-300 ease-out-expo group-hover:translate-x-0.5">
          <ChevronsRight className="size-5" aria-hidden="true" />
        </span>
      }
    />
  );
}

const section = "px-6 py-14 sm:px-10 sm:py-20 lg:px-16";
const inner = "mx-auto max-w-[1360px]";
const heading = "max-w-3xl text-[clamp(1.75rem,3.4vw,2.9rem)] leading-[1.15] font-semibold tracking-[-0.03em] text-balance text-ink";

/**
 * The page for families with someone abroad, in English and Malayalam (docs/home-fund-round/
 * contract.md): both chats side by side, who sees what, and the price for the person who pays.
 * Built like /ml, with no 3D scene, smooth scrolling or glass script, so it opens fast from an ad.
 */
export function FundLanding({ language, copy, number }: { language: "en" | "ml"; copy: FundLandingCopy; number: string | null }) {
  return (
    <WhatsAppEntryProvider language={language} number={number} about="home-fund">
      <a
        href="#main"
        lang={language}
        className="sr-only rounded-full bg-ink px-4 py-3 text-white focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50"
      >
        {copy.skip}
      </a>
      <header className="moment px-4 pt-4 sm:px-6">
        <div className="mx-auto flex h-14 max-w-[1360px] items-center justify-between">
          <Brand />
          <Link
            href={copy.other.href}
            lang={copy.other.lang}
            className="inline-flex h-10 items-center rounded-full bg-white/70 px-4 text-[13px] font-semibold text-ink hover:bg-white/85"
          >
            {copy.other.label}
          </Link>
        </div>
      </header>
      {/* As on /ml: without isolation-auto, the field's fixed layer would paint over the footer. */}
      <main id="main" lang={language} className="bg-field isolation-auto">
        <section aria-labelledby="fund-title" className="moment px-6 pt-8 pb-16 sm:px-10 lg:px-16 lg:pt-14 lg:pb-24">
          <div className={`${inner} grid items-center gap-10 lg:grid-cols-[1.15fr_0.85fr]`}>
            <div className="min-w-0">
              <p className="eyebrow inline-flex w-fit items-center gap-2 rounded-full border-2 border-ink bg-white px-3.5 py-1.5 text-ink">
                <span className="size-1.5 shrink-0 rounded-full bg-ink" />
                {copy.hero.eyebrow}
              </p>
              <h1
                id="fund-title"
                className={
                  language === "ml"
                    ? "mt-6 max-w-[18ch] text-[1.7rem] leading-[1.3] font-extrabold tracking-[-0.02em] [overflow-wrap:anywhere] text-ink min-[400px]:text-[2rem] sm:text-[2.9rem] lg:text-[3.4rem]"
                    : "mt-6 max-w-[15ch] text-[2.6rem] leading-[1.02] font-extrabold tracking-[-0.045em] text-balance text-ink sm:text-[4rem] lg:text-[4.8rem]"
                }
              >
                {copy.hero.title}
              </h1>
              <p className="mt-6 max-w-[36rem] text-[1.0625rem] leading-relaxed text-sunflower-ink">{copy.hero.body}</p>
              <div className="mt-8">
                <Start labels={copy.start} />
              </div>
              <ul className="mt-7 flex flex-wrap gap-x-6 gap-y-2 text-sm font-semibold text-sunflower-ink">
                {copy.hero.assurances.map((item) => (
                  <li key={item} className="flex items-center gap-2">
                    <Check className="size-4 text-ink" aria-hidden="true" />
                    {item}
                  </li>
                ))}
              </ul>
              <p className="mt-6 max-w-[36rem] text-sm leading-relaxed text-sunflower-ink">
                {copy.hero.terms[0]}
                <Link href="/terms" className="font-semibold text-ink underline underline-offset-4">
                  {copy.hero.terms[1]}
                </Link>
                {copy.hero.terms[2]}
              </p>
            </div>
            <HomeFundArt className="mx-auto w-full max-w-md max-lg:hidden" />
          </div>
        </section>

        <section aria-labelledby="fund-chats" className={section}>
          <div className={inner}>
            <h2 id="fund-chats" className={heading}>{copy.chats.title}</h2>
            <p className="mt-4 max-w-xl text-[1.0625rem] leading-relaxed text-ink-soft">{copy.chats.body}</p>
            <div className="mt-10 grid gap-10 md:grid-cols-2 md:gap-6 lg:mx-auto lg:max-w-4xl">
              <FundChat side="payer" language={language} caption={copy.chats.payer} today={copy.chats.today} you={copy.chats.you} />
              <FundChat side="home" language={language} caption={copy.chats.home} today={copy.chats.today} you={copy.chats.you} />
            </div>
            <p className="mt-6 text-center text-xs leading-relaxed text-ink-soft">{copy.chats.example}</p>
          </div>
        </section>

        <section aria-labelledby="fund-steps" className={section}>
          <div className={inner}>
            <h2 id="fund-steps" className={heading}>{copy.steps.title}</h2>
            <ol className="mt-8 grid gap-4 md:grid-cols-3">
              {copy.steps.items.map((step, index) => (
                <li key={step.title} className="surface rounded-3xl p-6">
                  <span aria-hidden="true" className="grid size-9 place-items-center rounded-full bg-ink text-sm font-bold text-white">
                    {index + 1}
                  </span>
                  <h3 className="mt-4 font-semibold text-ink">{step.title}</h3>
                  <p className="mt-1.5 text-[0.95rem] leading-relaxed text-ink-soft">{step.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section aria-labelledby="fund-sees" className={section}>
          <div className={inner}>
            <h2 id="fund-sees" className={heading}>{copy.sees.title}</h2>
            <p className="mt-4 max-w-xl text-[1.0625rem] leading-relaxed text-ink-soft">{copy.sees.body}</p>
            <div className="mt-8 grid max-w-4xl gap-4 md:grid-cols-2">
              {[copy.sees.yes, copy.sees.no].map((list, index) => {
                const Icon = index === 0 ? Check : EyeOff;
                return (
                  <div key={list.title} className="surface rounded-[2rem] p-6 sm:p-7">
                    <h3 className="text-lg font-semibold text-ink">{list.title}</h3>
                    <ul className="mt-4 space-y-3 text-[0.95rem] leading-relaxed text-ink">
                      {list.items.map((item) => (
                        <li key={item} className="flex items-start gap-3">
                          <Icon className="mt-1 size-4 shrink-0" aria-hidden="true" />
                          {item}
                        </li>
                      ))}
                    </ul>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        <section id="price" aria-labelledby="fund-price" className={`${section} scroll-mt-8`}>
          <div className={`${inner} grid gap-8 lg:grid-cols-[0.9fr_1.1fr] lg:gap-16`}>
            <h2 id="fund-price" className={heading}>{copy.price.title}</h2>
            <div className="moment rounded-[2rem] p-6 sm:p-8">
              <p className="text-4xl font-extrabold tracking-[-0.04em] tabular-nums">
                {copy.price.month[0]}
                {copy.price.month[1] && <span className="text-base font-semibold tracking-normal">{copy.price.month[1]}</span>}
              </p>
              <p className="mt-1 font-semibold">{copy.price.year}</p>
              <p className="mt-1 text-sm font-semibold text-sunflower-ink">{copy.price.free}</p>
              <ul className="mt-5 space-y-2.5 text-[0.95rem] leading-relaxed">
                {copy.price.items.map((item) => (
                  <li key={item} className="flex items-start gap-2.5">
                    <Check className="mt-1 size-4 shrink-0" aria-hidden="true" />
                    {item}
                  </li>
                ))}
              </ul>
              <p className="mt-5 text-sm leading-relaxed text-sunflower-ink">{copy.price.paying}</p>
            </div>
          </div>
        </section>

        <section aria-labelledby="fund-questions" className={section}>
          <div className={`${inner} grid gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16`}>
            <h2 id="fund-questions" className={heading}>{copy.questions.title}</h2>
            <div className="surface divide-y divide-ink/10 rounded-[2rem] px-6 sm:px-8">
              {copy.questions.items.map(({ question, answer }) => (
                <details key={question} className="group py-5">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold text-ink [&::-webkit-details-marker]:hidden">
                    {question}
                    <ChevronDown className="size-5 shrink-0 transition-transform group-open:rotate-180 motion-reduce:transition-none" aria-hidden="true" />
                  </summary>
                  <p className="mt-3 text-[0.95rem] leading-relaxed text-ink-soft">{answer}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section aria-labelledby="fund-close" className="px-3 pb-10 sm:px-5">
          <div className="moment mx-auto max-w-[1400px] rounded-[2.5rem] px-6 py-14 text-center sm:py-20">
            <h2 id="fund-close" className="mx-auto max-w-2xl text-[clamp(1.75rem,3.6vw,3rem)] leading-[1.15] font-extrabold tracking-[-0.035em] text-balance">
              {copy.close}
            </h2>
            <div className="mt-8 flex justify-center">
              <Start labels={copy.start} />
            </div>
          </div>
        </section>
      </main>
      <SiteFooter />
    </WhatsAppEntryProvider>
  );
}
