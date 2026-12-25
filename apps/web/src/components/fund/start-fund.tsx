"use client";

import { useId, useState, type FormEvent } from "react";
import { useHouseholdAccess } from "@/components/app-shell/household-context";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { EmptyState } from "@/components/feedback/states";
import { ChoicePills } from "@/components/fund/choice-pills";
import { HomeFundArt } from "@/components/illustrations/scenes";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAction } from "@/hooks/use-action";
import { startFund, type FundPage, type FundRole } from "@/lib/api/fund";
import { fundName, NAME_HINT } from "@/lib/fund";
import { HOME_FUND_PRICE } from "@/lib/pricing";

const ROLES = [
  { value: "payer", label: "I send money" },
  { value: "home", label: "I'm at home" },
] as const;

/** No fund yet: what it is, and the two things FinBoy has to know to start one. */
export function StartFund({ onStarted }: { onStarted: (page: FundPage) => void }) {
  const ids = useId();
  const { household, plan } = useHouseholdAccess();
  const action = useAction();
  const [role, setRole] = useState<FundRole | null>(null);
  const [name, setName] = useState(() => fundName(household?.name ?? "") ?? "");
  const clean = fundName(name);
  const wrong = name.trim() !== "" && clean === null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!role || !clean) return;
    const page = await action.run("start", "The Home Fund wasn't started", () => startFund(role, clean));
    if (page) onStarted(page);
  }

  return (
    <EmptyState illustration={<HomeFundArt />} title="Know what's left at home, without asking">
      <p>
        One balance for you and the family at home. The person who sends money adds it, the family sends what it spends on WhatsApp, and
        you both see what&apos;s left.
      </p>
      <form onSubmit={(event) => void submit(event)} className="mt-5 max-w-md space-y-4 text-ink">
        <ChoicePills name={`${ids}-role`} legend="Which one are you?" options={ROLES} value={role} onChange={setRole} onYellow />
        {role && (
          <>
            <div className="space-y-1.5">
              <label htmlFor={`${ids}-name`} className="text-sm font-semibold">
                {NAME_HINT[role].label}
              </label>
              <Input
                id={`${ids}-name`}
                value={name}
                maxLength={40}
                autoComplete="off"
                placeholder={NAME_HINT[role].example}
                aria-invalid={wrong || undefined}
                aria-describedby={wrong ? `${ids}-name-error` : undefined}
                onChange={(event) => setName(event.target.value)}
              />
              {wrong && (
                <p id={`${ids}-name-error`} className="text-xs text-sunflower-ink">
                  Letters only, up to three words.
                </p>
              )}
            </div>
            {/* The person at home never sees a price, so only the sender's choice shows one. */}
            <p className="text-sm text-sunflower-ink">
              {role === "payer" && plan !== null
                ? `Free to start. Later it's ${HOME_FUND_PRICE.month} a month or ${HOME_FUND_PRICE.year} a year for you, after 30 days free. Your family never pays.`
                : role === "home"
                  ? "It's free for you. They'll see totals, never your messages, voice notes or each thing you buy."
                  : "You can close it any time."}
            </p>
            {action.problem && <ProblemNotice problem={action.problem} />}
            <Button type="submit" size="lg" disabled={!clean || action.busy !== null}>
              {action.busy ? "Starting…" : "Start the Home Fund"}
            </Button>
          </>
        )}
      </form>
    </EmptyState>
  );
}
