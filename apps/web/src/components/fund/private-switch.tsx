"use client";

import { useId } from "react";
import { Switch } from "@/components/ui/switch";

/** "Keep private", for someone at home in a Home Fund: on one of their entries, or a new one. */
export function PrivateSwitch({
  checked,
  disabled = false,
  onChange,
}: {
  checked: boolean;
  disabled?: boolean;
  onChange: (value: boolean) => void;
}) {
  const id = useId();
  return (
    <div className="flex items-start justify-between gap-4 rounded-2xl bg-white/60 p-3.5 ring-1 ring-ink/[0.06]">
      <div className="min-w-0">
        <p id={id} className="text-sm font-semibold">
          Keep private
        </p>
        <p className="mt-0.5 text-xs leading-relaxed text-ink-soft">
          {checked
            ? "Not from the Home Fund. The person who sends money can't see it."
            : "Paid from the Home Fund, and counted in what's left."}
        </p>
      </div>
      <Switch className="mt-0.5" aria-labelledby={id} checked={checked} disabled={disabled} onCheckedChange={onChange} />
    </div>
  );
}
