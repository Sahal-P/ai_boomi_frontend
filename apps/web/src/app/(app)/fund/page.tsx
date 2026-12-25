import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingPanel } from "@/components/feedback/states";
import { FundScreen } from "@/components/fund/fund-screen";

export const metadata: Metadata = { title: "Home Fund" };

export default function FundPage() {
  return (
    <Suspense fallback={<LoadingPanel label="Loading your Home Fund…" />}>
      <FundScreen />
    </Suspense>
  );
}
