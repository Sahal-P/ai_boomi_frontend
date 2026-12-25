"use client";

import { LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";
import { HouseholdContext } from "@/components/app-shell/household-context";
import { NameStep } from "@/components/app-shell/name-step";
import { SessionExpiredDialog } from "@/components/app-shell/session-expired";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { useHouseholdSession } from "@/hooks/use-household";

export function HouseholdGate({ children }: { children: ReactNode }) {
  const session = useHouseholdSession();
  if (session.state !== "ready") {
    return (
      <main className="bg-field bg-wallpaper grid min-h-dvh place-items-center p-6">
        {session.state === "checking" || !session.problem ? (
          <p role="status" className="surface flex items-center gap-3 rounded-3xl p-6 text-sm">
            <LoaderCircle className="size-4 motion-safe:animate-spin" aria-hidden="true" />
            Checking private access…
          </p>
        ) : (
          <div className="w-full max-w-md">
            <ProblemNotice problem={session.problem} onRetry={session.retry} />
            <p className="mt-3 text-center text-xs text-ink-soft">Your records remain private.</p>
          </div>
        )}
      </main>
    );
  }
  // A self-serve household names itself once. The owner and pilots are named already, and a
  // household the server couldn't look up (no joined_via) is never asked.
  const household = session.household;
  if (household && household.joined_via !== null && household.name === null) {
    return <NameStep onSaved={session.refresh} />;
  }
  return (
    <HouseholdContext
      value={{
        required: session.required,
        household: session.household,
        signIn: session.signIn,
        statementImport: session.statementImport,
        advisor: session.advisor,
        coach: session.coach,
        personalCategories: session.personalCategories,
        homeFund: session.homeFund,
        plan: session.plan,
        refresh: session.refresh,
        updatePlan: session.updatePlan,
      }}
    >
      {children}
      <SessionExpiredDialog />
    </HouseholdContext>
  );
}
