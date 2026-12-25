import type { Fund, FundRole } from "./api/fund.ts";
import { formatMoney } from "./api/money.ts";

/** What the Home Fund says about itself, in the words the chat uses. Amounts come from the API. */

const lasts = (count: number) => (count === 0 ? "less than a day" : count === 1 ? "about 1 day" : `about ${count} days`);

/** What to call the other person when they gave no name. */
export function otherPerson(fund: Pick<Fund, "role" | "other_name">, start = false): string {
  const name = fund.other_name ?? (fund.role === "payer" ? "your family" : "the person who sends money");
  return start ? name.charAt(0).toUpperCase() + name.slice(1) : name;
}

export type FundFigure = { label: string; amount_minor: number; note: string; tone: "fine" | "low" | "below" };

/** The one number at the top: what's left, or how much more was spent than was sent. */
export function mainFigure(fund: Fund): FundFigure | null {
  const { balance } = fund;
  if (!balance) return null;
  if (!balance.known) {
    return {
      label: balance.spent_minor > 0 ? "Spent so far" : "Nothing added yet",
      amount_minor: Math.max(0, balance.spent_minor),
      note: fund.role === "payer" ? "Add the money you send, and you both see what's left." : "Once money is added, you both see what's left.",
      tone: "fine",
    };
  }
  if (balance.left_minor < 0) {
    return {
      label: "More spent than was sent",
      amount_minor: -balance.left_minor,
      note: "The next money added covers it first.",
      tone: "below",
    };
  }
  const low = fund.low?.low === true;
  return {
    label: "Left in the Home Fund",
    amount_minor: balance.left_minor,
    note: fund.days_left === null ? "Money added, minus what's spent from it." : `May last ${lasts(fund.days_left)}.`,
    tone: low ? "low" : "fine",
  };
}

/** One line for Home: "₹14,200 left · about 5 days". */
export function shortLine(fund: Fund): string {
  if (fund.paused) return "Your side is paused. Nothing is deleted.";
  const { balance } = fund;
  if (!balance?.known) {
    if (!fund.joined) return fund.role === "payer" ? "Your family hasn't joined yet" : "The person who sends money hasn't joined yet";
    return balance && balance.spent_minor > 0 ? `${formatMoney(balance.spent_minor)} spent so far` : "Nothing added yet";
  }
  if (balance.left_minor < 0) return `${formatMoney(-balance.left_minor)} more spent than was sent`;
  return `${formatMoney(balance.left_minor)} left${fund.days_left === null ? "" : ` · ${lasts(fund.days_left)}`}`;
}

/** When the payer is told it runs low, in one line. */
export function lowLine(fund: Fund): string {
  const limit = fund.low?.limit_minor ?? null;
  if (limit === null) return "Starts with the first money you add";
  return fund.low?.automatic ? `Under ${formatMoney(limit)}, a fifth of the last money added` : `Under ${formatMoney(limit)}`;
}

const DIGIT_OR_MARK = /[\d?？@/:;₹]/u;

/** The same rule as the server's: up to three words of letters, in any script. */
export function fundName(text: string): string | null {
  const name = text.replaceAll("*", " ").trim().split(/\s+/).join(" ").replace(/^[ .,!।]+|[ .,!।]+$/gu, "");
  if (!name || name.length > 24 || name.split(" ").length > 3) return null;
  if (DIGIT_OR_MARK.test(name)) return null;
  return /\p{L}/u.test(name) ? name : null;
}

export const NAME_HINT: Record<FundRole, { label: string; example: string }> = {
  payer: { label: "The name your family sees", example: "Arjun" },
  home: { label: "The name they see", example: "Amma" },
};
