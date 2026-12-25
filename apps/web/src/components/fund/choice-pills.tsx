"use client";

import { cn } from "@/lib/utils";

/** A few choices as one row of radio pills, like quick add's. */
export function ChoicePills<T extends string>({
  name,
  legend,
  options,
  value,
  onChange,
  onYellow = false,
}: {
  name: string;
  legend: string;
  options: readonly { value: T; label: string; lang?: string }[];
  value: T | null;
  onChange: (value: T) => void;
  onYellow?: boolean;
}) {
  return (
    <fieldset className="min-w-0">
      <legend className="text-sm font-semibold">{legend}</legend>
      <div className="mt-2 grid auto-cols-fr grid-flow-col gap-2">
        {options.map((option) => (
          <label
            key={option.value}
            lang={option.lang}
            className={cn(
              "flex min-h-11 cursor-pointer items-center justify-center rounded-full border px-3 text-center text-sm font-semibold transition-colors has-checked:border-ink has-checked:bg-ink has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2",
              onYellow ? "border-ink/55 bg-white/45 hover:bg-white/70" : "border-ink/45 bg-white/40 hover:bg-white/70",
            )}
          >
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={value === option.value}
              onChange={() => onChange(option.value)}
              className="sr-only"
            />
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
