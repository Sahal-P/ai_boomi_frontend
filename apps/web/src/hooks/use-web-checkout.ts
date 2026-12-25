"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { type Checkout, confirmCheckout } from "@/lib/api/billing";
import { describeProblem, type Problem } from "@/lib/messages";
import { loadRazorpay, openRazorpay } from "@/lib/razorpay";

/** Razorpay from a sheet in the signed-in app: the sheet steps aside for Razorpay's window, comes
 *  back if that is closed unfinished, and the Plan page shows the result. */
export function useWebCheckout(onOpenChange: (open: boolean) => void) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);

  async function pay(start: () => Promise<Checkout>, description?: string) {
    setBusy(true);
    setProblem(null);
    try {
      await loadRazorpay();
      const checkout = await start();
      onOpenChange(false);
      // Remove the sheet and its focus trap before Razorpay mounts the secure dialog.
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
      const authorization = await openRazorpay(checkout, description ? { description } : {});
      if (!authorization) {
        onOpenChange(true);
        return;
      }
      try {
        await confirmCheckout(authorization);
      } finally {
        router.push(`/plan?payment=${checkout.checkout_id}`);
      }
    } catch (error) {
      setProblem(describeProblem(error, "AutoPay couldn't start"));
      onOpenChange(true);
    } finally {
      setBusy(false);
    }
  }

  return { busy, problem, pay, clear: () => setProblem(null) };
}
