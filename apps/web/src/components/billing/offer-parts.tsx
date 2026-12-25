"use client";

import { ChevronsRight, LoaderCircle, Lock, type LucideIcon, MessageCircle } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { PAY_WORDS, type PayLanguage } from "@/lib/pay-copy";
import { cn } from "@/lib/utils";

// What the pay page's two offers share, the free trial and the Home Fund: both sit on its yellow
// moment, in the chat's language.

// Hindi and Malayalam stack marks above and below the line, so they need more of it.
const TITLE: Record<PayLanguage, string> = {
  en: "text-[clamp(2.1rem,10.6vw,2.5rem)] leading-[1.02] tracking-[-0.045em]",
  hi: "text-[2rem] leading-[1.25] tracking-[-0.02em]",
  ml: "text-[1.8rem] leading-[1.25] tracking-[-0.02em]",
};

/** Something new above the docked button is brought into view. */
export function reveal(node: HTMLElement | null) {
  node?.scrollIntoView({ block: "nearest" });
}

export function OfferNote({ children }: { children: ReactNode }) {
  return (
    <div ref={reveal} role="status" className="lg-on-color rounded-3xl bg-white/70 p-4 text-[0.95rem] leading-relaxed sm:p-5 lg:scroll-mb-28">
      {children}
    </div>
  );
}

export function OfferHeader({ id, language, title, lead }: { id: string; language: PayLanguage; title: string; lead: string }) {
  return (
    <header>
      <h1 id={id} className={cn("font-extrabold text-balance", TITLE[language])}>
        {title}
      </h1>
      <p className="mt-2 text-base text-pretty text-sunflower-ink">{lead}</p>
    </header>
  );
}

export function OfferBenefits({ benefits }: { benefits: readonly { icon: LucideIcon; text: string }[] }) {
  return (
    <ul className="space-y-1.5">
      {benefits.map(({ icon: Icon, text }) => (
        <li key={text} className="flex items-center gap-3 text-base font-semibold">
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-white/55">
            <Icon className="size-4" aria-hidden="true" />
          </span>
          <span className="min-w-0 text-balance">{text}</span>
        </li>
      ))}
    </ul>
  );
}

/** What happens after the button, one step a line, and how to stop. */
export function OfferSteps({ id, steps, stop, shared }: { id: string; steps: readonly ReactNode[]; stop: string; shared: string | null }) {
  return (
    <div id={id} className="lg-on-color rounded-3xl p-4 sm:p-5">
      <ol className="space-y-2.5 text-sm leading-normal sm:space-y-3">
        {steps.map((step, index) => (
          <li key={index} className="group relative flex items-start gap-3">
            {/* The line that joins one step to the next. */}
            <span
              aria-hidden="true"
              className="absolute top-8 -bottom-1.5 left-3 w-0.5 rounded-full bg-ink/20 group-last:hidden"
            />
            <span
              aria-hidden="true"
              className="grid size-[1.625rem] shrink-0 place-items-center rounded-full bg-ink text-xs font-bold text-white tabular-nums"
            >
              {index + 1}
            </span>
            <span className="min-w-0 pt-0.5 text-pretty">{step}</span>
          </li>
        ))}
      </ol>
      <div className="mt-3.5 space-y-2 border-t border-ink/10 pt-3.5 text-[0.8125rem] leading-normal text-sunflower-ink">
        <p className="flex items-start gap-3">
          <MessageCircle className="mx-[0.3125rem] mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <span className="min-w-0 text-pretty">{stop}</span>
        </p>
        {shared && (
          <p className="flex items-start gap-3">
            <Lock className="mx-[0.3125rem] mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span className="min-w-0 text-pretty">{shared}</span>
          </p>
        )}
      </div>
    </div>
  );
}

/** Docked while the page is longer than the screen, so the one button is always in reach. The page
 *  fades into its own yellow beneath it: never frosted glass over a moment. */
export function OfferButton({ busy, describedBy, opening, children }: { busy: boolean; describedBy: string; opening: string; children: string }) {
  return (
    <div className="sticky bottom-0 z-10 -mx-5 -mt-5 -mb-3 bg-linear-to-t from-sunflower from-78% to-transparent px-5 pt-5 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:-mx-8 sm:px-8">
      <Button
        type="submit"
        size="lg"
        disabled={busy}
        aria-describedby={describedBy}
        // Off only while Razorpay opens: the spinner says so, and the words stay readable.
        className="h-14 w-full gap-0 p-1 text-base disabled:opacity-100"
      >
        <span className="lg-knob grid h-12 w-14 shrink-0 place-items-center rounded-full text-ink min-[360px]:w-16">
          {busy ? (
            <LoaderCircle className="size-5 motion-safe:animate-spin" aria-hidden="true" />
          ) : (
            <ChevronsRight className="size-5" aria-hidden="true" />
          )}
        </span>
        <span className="min-w-0 flex-1 px-3 text-center min-[360px]:pr-8 min-[360px]:pl-4">{busy ? opening : children}</span>
      </Button>
    </div>
  );
}

export function OfferLinks({ language }: { language: PayLanguage }) {
  const words = PAY_WORDS[language];
  return (
    <p className="flex flex-wrap gap-x-5 text-xs text-sunflower-ink">
      <Link href="/terms" className="py-1 underline underline-offset-2">
        {words.terms}
      </Link>
      <Link href="/refund-policy" className="py-1 underline underline-offset-2">
        {words.refunds}
      </Link>
    </p>
  );
}
