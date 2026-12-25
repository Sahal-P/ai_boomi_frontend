"use client";

import { createContext, useContext } from "react";
import type { Household, SessionView } from "@/lib/api/auth";
import type { Plan } from "@/lib/api/billing";

/**
 * `required` is true when the server enforces sign-in (production). `household` names how this
 * household signs in (masked); `signIn` is the server's public sign-in configuration;
 * `statementImport` says whether Google Pay statements can be imported. `plan` is FinBoy Premium
 * (null while billing is off, when every household has everything); `refresh` re-reads the session
 * after a payment and `updatePlan` applies a plan the API just returned. `advisor` turns on the
 * advisor round: Ask for every household, its chats and the Memory page; `coach` its proactive
 * coach (Home's "For you"). `personalCategories` turns on a household's own categories (the
 * "Your categories" page and its names in the correction form). `homeFund` is their side of a Home
 * Fund and whether FinBoy may bring it up; null until released.
 */
export const HouseholdContext = createContext<{
  required: boolean;
  household: Household | null;
  signIn: SessionView["sign_in"] | null;
  statementImport: boolean;
  advisor: boolean;
  coach: boolean;
  personalCategories: boolean;
  homeFund: SessionView["home_fund"];
  plan: Plan | null;
  refresh: () => Promise<void>;
  updatePlan: (plan: Plan) => void;
}>({
  required: false,
  household: null,
  signIn: null,
  statementImport: false,
  advisor: false,
  coach: false,
  personalCategories: false,
  homeFund: null,
  plan: null,
  refresh: async () => {},
  updatePlan: () => {},
});

export function useHouseholdAccess() {
  return useContext(HouseholdContext);
}
