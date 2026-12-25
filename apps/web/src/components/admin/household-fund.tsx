import Link from "next/link";
import { day, Facts } from "@/components/admin/admin-bits";
import { HouseholdActions } from "@/components/admin/household-actions";
import {
  FUND_ROLE_LABELS,
  FUND_SOURCE_LABELS,
  FUND_STATE_LABELS,
  fundExplained,
  inviteLine,
  messagesLine,
  otherIn,
  sharesLine,
} from "@/lib/admin-fund";
import { FUND_ACTIONS, type AdminFund, type HouseholdDetail } from "@/lib/api/admin";

/** The household's Home Fund: who, when and in what state, enough to answer "why can't they see it?".
 * Never its amounts, balance, categories or entries (docs/home-fund-round/contract.md). */
export function HouseholdFund({
  detail,
  fund,
  onUpdated,
  announce,
}: {
  detail: HouseholdDetail;
  fund: AdminFund;
  onUpdated: (next: HouseholdDetail) => void;
  announce: (message: string) => void;
}) {
  const other = otherIn(fund);
  const me = fund.people.find((person) => person.household_id === detail.id);
  const closed = fund.state === "closed";
  return (
    <>
      <p className="mb-3 text-sm leading-relaxed text-ink-soft">{fundExplained(fund)}</p>
      <Facts
        items={[
          ["State", FUND_STATE_LABELS[fund.state]],
          ["Their side", FUND_ROLE_LABELS[fund.role]],
          ["Started", `${day(fund.started_at)}, ${FUND_SOURCE_LABELS[fund.source]}`],
          ...(me ? ([["Joined", day(me.joined_at)]] as [string, string][]) : []),
          [
            "Other person",
            other ? (
              <Link
                href={`/admin/households?selected=${other.household_id}`}
                className="underline underline-offset-4"
              >
                {other.name ?? other.short_id}
              </Link>
            ) : closed ? (
              "Account deleted, or never joined"
            ) : (
              "Not joined yet"
            ),
          ],
          ...(other ? ([["They joined", day(other.joined_at)]] as [string, string][]) : []),
          ["Invitation", fund.invites[0] ? inviteLine(fund.invites[0]) : "None sent"],
          ["Sender can see", sharesLine(fund)],
          ["Messages to sender", messagesLine(fund)],
        ]}
      />
      {detail.actions.some((action) => FUND_ACTIONS.includes(action)) && (
        <div className="mt-4">
          <HouseholdActions detail={detail} only="fund" onUpdated={onUpdated} announce={announce} />
        </div>
      )}
    </>
  );
}
