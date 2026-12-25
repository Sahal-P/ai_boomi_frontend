"use client";

import type { FundOffer, FundProduct } from "@/lib/api/billing";
import { FUND_PAY_WORDS, fundPrice, yearSaves } from "@/lib/fund-pay-copy";
import { type PayLanguage, trialChargeDate } from "@/lib/pay-copy";
import { cn } from "@/lib/utils";

const PRODUCTS: readonly FundProduct[] = ["fund_month", "fund_year"];

/** Monthly or yearly: two cards that are one set of radio buttons, under the day the price starts,
 *  so nobody has to scroll to learn when the first payment is. */
export function FundChoice({
  language = "en",
  offer,
  value,
  onChange,
  onYellow = false,
}: {
  language?: PayLanguage;
  offer: FundOffer;
  value: FundProduct;
  onChange: (value: FundProduct) => void;
  onYellow?: boolean;
}) {
  const words = FUND_PAY_WORDS[language];
  return (
    <fieldset className="min-w-0">
      <legend className="text-sm font-semibold">
        {offer.first_charge_at ? words.from(trialChargeDate(offer.first_charge_at, language)) : words.legend}
      </legend>
      <div className="mt-2.5 grid grid-cols-2 gap-2.5">
        {PRODUCTS.map((product) => (
          <label
            key={product}
            className={cn(
              "relative flex min-h-24 cursor-pointer flex-col rounded-3xl border-2 border-ink/45 p-3.5 transition-colors has-checked:border-ink has-checked:bg-white has-focus-visible:ring-3 has-focus-visible:ring-ink/60 has-focus-visible:ring-offset-2 has-focus-visible:ring-offset-transparent",
              onYellow ? "bg-white/45" : "bg-white/60",
            )}
          >
            <span className="flex items-center justify-between gap-2 text-sm font-semibold">
              <span className="min-w-0">{words.names[product]}</span>
              {/* The dot is drawn, so the browser's own never shows its blue. */}
              <span className="grid size-5 shrink-0 place-items-center rounded-full border-2 border-ink has-checked:bg-ink">
                <input
                  type="radio"
                  name="fund-product"
                  value={product}
                  checked={value === product}
                  onChange={() => onChange(product)}
                  className="peer sr-only"
                />
                <span aria-hidden="true" className="size-2 rounded-full bg-white opacity-0 peer-checked:opacity-100" />
              </span>
            </span>
            <span className="mt-1 text-2xl leading-tight font-extrabold tracking-[-0.045em] tabular-nums">{fundPrice(offer, product)}</span>
            {product === "fund_year" && (
              <span className={cn("mt-1 text-xs font-semibold", onYellow ? "text-sunflower-ink" : "text-ink-soft")}>
                {words.save(yearSaves(offer))}
              </span>
            )}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
