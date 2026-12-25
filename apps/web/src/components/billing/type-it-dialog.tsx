"use client";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import type { Feature } from "@/lib/plan";

const LINES: Record<Feature, string> = {
  voice: "Voice notes are paused for now. Type what you spent instead, like fish 500.",
  photos: "Reading photos is paused for now. Type what you spent instead, like fish 500.",
  statement: "Reading statements is paused for now. Type what you spent instead, like fish 500.",
  ask: "Questions are paused for now. Your entries and totals go on as before.",
};

/** For someone at home in a Home Fund whose payer isn't paying: what to do instead, with no price
 *  and no reason (docs/home-fund-round/contract.md). */
export function TypeItDialog({ open, onOpenChange, feature }: { open: boolean; onOpenChange: (open: boolean) => void; feature: Feature | null }) {
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Please type it for now</AlertDialogTitle>
          <AlertDialogDescription>{LINES[feature ?? "voice"]}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogAction>OK</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
