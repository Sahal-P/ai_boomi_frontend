/**
 * FinBoy's published plans (docs/subscription-round/contract.md), shared by the landing page and
 * /pricing so the two never disagree. The API's plan carries what is actually charged.
 */
export const FREE_FEATURES = [
  "Typed entries on the web",
  "Home, Transactions and Reports",
  "Budgets and a savings goal",
  // Advisor round (docs/advisor-round/contract.md): asking is for every household.
  "Ask FinBoy about your money, with answers from your own records",
  "FinBoy remembers your goals and plans, and you can see or delete what it keeps",
] as const;

export const PREMIUM_FEATURES = [
  "Everything in Free",
  "WhatsApp diary, including typed entries and check-ups",
  "Voice notes and spoken replies, in English, Hindi and Malayalam",
  "Photos of bills and UPI screenshots, read for you",
  "Months of history from a Google Pay statement",
] as const;

/** Every new household's Premium days before the Free plan (or a payment) takes over. */
export const TRIAL_DAYS = 30;

/** The Home Fund's price, paid only by the person who sends the money, with Premium for both sides
 *  (docs/home-fund-round/contract.md). */
export const HOME_FUND_PRICE = { month: "₹299", year: "₹2,999" } as const;
export const HOME_FUND_FEATURES = [
  "One balance for the person who sends money and the family at home",
  "One summary a week, and a message when it runs low",
  "FinBoy Premium for both of you",
  "If someone on Premium starts a Home Fund, it takes Premium's place: nobody pays for both",
] as const;
