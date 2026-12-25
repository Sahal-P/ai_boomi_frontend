import type { AdminFund, GrowthFunds } from "./api/admin.ts";
import { formatDay } from "./dates.ts";
import type { FunnelStep } from "./growth.ts";
import { stepShares } from "./growth.ts";

// The admin's words for a Home Fund (docs/home-fund-round/contract.md). The API sends who is in it,
// dates and states, never an amount, a balance, a category or an entry.

export const FUND_STATE_LABELS: Record<AdminFund["state"], string> = {
  waiting: "Waiting for the other person",
  preview: "Free look",
  trial: "Free month",
  active: "Paid",
  grace: "Payment failed",
  paused: "Paused for the sender",
  included: "Included free",
  closed: "Closed",
};
export const FUND_ROLE_LABELS: Record<AdminFund["role"], string> = { payer: "Sends the money", home: "At home" };
export const FUND_SOURCE_LABELS: Record<AdminFund["source"], string> = {
  chat: "in the chat",
  page: "from the website",
  offer: "after FinBoy mentioned it",
};
const INVITE_LABELS: Record<AdminFund["invites"][number]["state"], string> = {
  open: "Open until",
  used: "Used, sent",
  expired: "Expired",
  cancelled: "Cancelled, sent",
};

/** "Open until 1 Jan 2027": where the latest invitation stands. */
export function inviteLine(invite: AdminFund["invites"][number]): string {
  const day = invite.state === "open" || invite.state === "expired" ? invite.until : invite.created_at;
  return `${INVITE_LABELS[invite.state]} ${formatDay(day)}`;
}

/** The person in the other place, whether or not they are still in it. */
export const otherIn = (fund: AdminFund) => fund.people.find((person) => person.role !== fund.role) ?? null;

/** Why someone may not see the fund, or the other person's side of it, in a sentence or two. */
export function fundExplained(fund: AdminFund): string {
  if (fund.state === "closed") {
    const on = fund.closed_at ? ` on ${formatDay(fund.closed_at)}` : "";
    const by = { payer: "The sender", home: "The person at home", admin: "An admin" };
    return `${fund.closed_by ? by[fund.closed_by] : "Someone"} closed it${on}, so nobody sees it now. Each keeps their own records.`;
  }
  if (fund.state === "waiting") {
    const open = fund.invites.find((invite) => invite.state === "open");
    if (open) return `The other person hasn't joined. The link they were sent works once, until ${formatDay(open.until)}.`;
    return fund.invites.length
      ? "The other person hasn't joined, and no invitation works any more. Sending “home fund” to FinBoy makes a new one."
      : "The other person hasn't been invited. Sending “home fund” to FinBoy makes an invitation.";
  }
  if (fund.state === "paused") {
    return "The sender's side waits for AutoPay, so they see only the money they added. The family's side goes on as before.";
  }
  if (fund.state === "grace") return "The last payment failed. The sender's side pauses three days after that. The family isn't told.";
  if (fund.state === "preview") return "Both can see it. The sender hasn't set up AutoPay yet, and doesn't have to until the free look ends.";
  if (fund.free) return "Both can see it. An admin included it, so nobody is charged.";
  return "Both can see it.";
}

/** What the sender is shown of the family's spending. */
export function sharesLine(fund: AdminFund): string {
  if (fund.shares_categories === null) return "Nobody at home yet";
  if (fund.shares_entries) return fund.shares_categories ? "Totals, categories and entries" : "Totals and entries";
  return fund.shares_categories ? "Totals and categories" : "Totals only";
}

/** The messages the sender gets, and when the weekly one last went out. */
export function messagesLine(fund: AdminFund): string {
  const kinds =
    fund.low_messages && fund.weekly_messages
      ? "Running low and weekly"
      : fund.low_messages
        ? "Running low"
        : fund.weekly_messages
          ? "Weekly"
          : "None";
  const last = fund.last_weekly_at ? ` · last weekly ${formatDay(fund.last_weekly_at)}` : "";
  return `${kinds}${last}`;
}

/** From starting a fund to paying for it. */
export function fundSteps(funds: GrowthFunds): FunnelStep[] {
  return stepShares([
    ["started", "Started a fund", funds.started],
    ["joined", "Both people joined", funds.joined],
    ["set_up", "Sender set up AutoPay", funds.set_up],
    ["paid", "Paid at least once", funds.paid],
  ]);
}

const CAME_FROM: Record<keyof GrowthFunds["payers_from"], string> = {
  page: "The website",
  chat: "The chat",
  offer: "FinBoy's mention",
  invitation: "An invitation from home",
};

/** Where the senders came from, most common first. */
export function sendersFrom(funds: GrowthFunds): { label: string; count: number }[] {
  return (Object.keys(CAME_FROM) as (keyof typeof CAME_FROM)[])
    .map((key) => ({ label: CAME_FROM[key], count: funds.payers_from[key] ?? 0 }))
    .filter((row) => row.count > 0)
    .sort((a, b) => b.count - a.count);
}
