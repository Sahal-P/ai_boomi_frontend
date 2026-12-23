"use client";

import { Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { FileFormat } from "@/lib/api/exports";

const formats: { format: FileFormat; name: string; hint: string }[] = [
  { format: "xlsx", name: "Excel", hint: "Opens in Excel and Google Sheets" },
  { format: "csv", name: "CSV", hint: "Plain text for other apps" },
];

/** Excel or CSV of what the list shows; the screen says when the file is saved or failed. */
export function DownloadMenu({
  period,
  busy,
  disabled,
  onChoose,
}: {
  period: string;
  busy: boolean;
  disabled: boolean;
  onChoose: (format: FileFormat) => void;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" disabled={disabled || busy} aria-label={busy ? "Preparing your file" : "Download"}>
          <Download aria-hidden="true" />
          <span aria-hidden="true">{busy ? "Preparing…" : "Download"}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" collisionPadding={16} className="w-64">
        <DropdownMenuLabel className="px-2 pt-1.5 pb-1 text-xs font-medium text-ink-soft">
          Records for {period}
        </DropdownMenuLabel>
        {formats.map(({ format, name, hint }) => (
          <DropdownMenuItem key={format} className="min-h-11 px-2" onSelect={() => onChoose(format)}>
            <span className="min-w-0">
              <span className="block">{name}</span>
              <span className="block text-xs text-ink-soft">{hint}</span>
            </span>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
