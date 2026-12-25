"use client";

import { ChevronRight, Pencil } from "lucide-react";
import Link from "next/link";
import { useId, useState, type FormEvent, type ReactNode } from "react";
import { useHouseholdAccess } from "@/components/app-shell/household-context";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useAction } from "@/hooks/use-action";
import { changeFund, leaveFund, renameInFund, type Fund, type FundPage, type FundSettings as Changes } from "@/lib/api/fund";
import { inputPaise } from "@/lib/api/money";
import { fundName, lowLine, otherPerson } from "@/lib/fund";
import { statusLine } from "@/lib/plan";

export type Farewell = { role: Fund["role"]; name: string; autopay: "off" | "stopping" | null };

function Row({
  title,
  detail,
  checked,
  disabled,
  onChange,
  children,
}: {
  title: string;
  detail: string;
  checked: boolean;
  disabled: boolean;
  onChange: (value: boolean) => void;
  children?: ReactNode;
}) {
  const id = useId();
  return (
    <li className="py-3.5">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p id={id} className="text-sm font-medium">
            {title}
          </p>
          <p className="mt-0.5 text-xs leading-relaxed text-ink-soft">{detail}</p>
        </div>
        <Switch className="mt-0.5" aria-labelledby={id} checked={checked} disabled={disabled} onCheckedChange={onChange} />
      </div>
      {children}
    </li>
  );
}

function LimitForm({ fund, busy, onSave, onCancel }: { fund: Fund; busy: boolean; onSave: (change: Changes) => void; onCancel: () => void }) {
  const id = useId();
  const [amount, setAmount] = useState(fund.low?.limit_minor ? String(fund.low.limit_minor / 100) : "");
  const paise = inputPaise(amount);
  const valid = paise !== null && paise >= 100 && paise <= 1_000_000_000;
  return (
    <form
      className="mt-3 space-y-3 rounded-2xl bg-white/55 p-4"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (valid && paise !== null) onSave({ low_minor: paise });
      }}
    >
      <div className="space-y-1.5">
        <label htmlFor={id} className="text-sm font-semibold">
          Tell me when less than this is left (₹)
        </label>
        <Input
          id={id}
          autoFocus
          inputMode="decimal"
          autoComplete="off"
          value={amount}
          aria-invalid={(amount !== "" && !valid) || undefined}
          onChange={(event) => setAmount(event.target.value)}
        />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={!valid || busy}>
          Save
        </Button>
        {fund.low?.automatic === false && (
          <Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => onSave({ low_automatic: true })}>
            Let FinBoy choose
          </Button>
        )}
        <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function NameRow({ fund, onChanged }: { fund: Fund; onChanged: (page: FundPage) => void }) {
  const id = useId();
  const action = useAction();
  const [name, setName] = useState<string | null>(null);
  const clean = name === null ? null : fundName(name);
  const who = otherPerson(fund, true);
  return (
    <li className="py-3.5">
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <p className="text-sm font-medium">Your name here</p>
          <p className="mt-0.5 text-xs break-words text-ink-soft">
            {fund.my_name ? `${who} sees “${fund.my_name}”` : `${who} doesn't see a name yet`}
          </p>
        </div>
        {name === null && (
          <Button variant="ghost" size="icon-sm" aria-label="Change your name here" onClick={() => setName(fund.my_name ?? "")}>
            <Pencil aria-hidden="true" />
          </Button>
        )}
      </div>
      {name !== null && (
        <form
          className="mt-3 space-y-3 rounded-2xl bg-white/55 p-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (!clean) return;
            void action.run("name", "Your name wasn't changed", () => renameInFund(clean)).then((page) => {
              if (!page) return;
              setName(null);
              onChanged(page);
            });
          }}
        >
          <div className="space-y-1.5">
            <label htmlFor={id} className="text-sm font-semibold">
              Name
            </label>
            <Input id={id} autoFocus autoComplete="off" maxLength={40} value={name} aria-invalid={(name !== "" && !clean) || undefined} onChange={(event) => setName(event.target.value)} />
            {name !== "" && !clean && <p className="text-xs text-ink-soft">Letters only, up to three words.</p>}
          </div>
          {action.problem && <ProblemNotice problem={action.problem} />}
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={!clean || action.busy !== null}>
              Save
            </Button>
            <Button type="button" size="sm" variant="ghost" disabled={action.busy !== null} onClick={() => setName(null)}>
              Cancel
            </Button>
          </div>
        </form>
      )}
    </li>
  );
}

/** What each person decides for themselves: the payer's messages and limit, or what the home
 *  shares. Ending the fund is here too. */
export function FundSettings({
  fund,
  onChanged,
  onLeft,
}: {
  fund: Fund;
  onChanged: (page: FundPage) => void;
  onLeft: (page: FundPage, farewell: Farewell) => void;
}) {
  const { plan } = useHouseholdAccess();
  const action = useAction();
  const [limiting, setLimiting] = useState(false);
  const [asking, setAsking] = useState<"entries" | "leave" | null>(null);
  const payer = fund.role === "payer";
  const other = otherPerson(fund);
  const Other = otherPerson(fund, true);
  const busy = action.busy !== null;

  async function change(settings: Changes) {
    const page = await action.run("settings", "That wasn't saved", () => changeFund(settings));
    if (page) {
      setLimiting(false);
      onChanged(page);
    }
  }

  async function leave() {
    const left = await action.run("leave", payer ? "The Home Fund wasn't closed" : "You haven't left the Home Fund", leaveFund);
    setAsking(null);
    if (left) onLeft(left.page, { role: fund.role, name: Other, autopay: left.autopay });
  }

  return (
    <section aria-labelledby="fund-settings-title" className="surface rounded-3xl p-5 sm:p-6">
      <h2 id="fund-settings-title" className="text-lg font-semibold">
        {payer ? "Settings" : `What ${other} sees`}
      </h2>
      {!payer && (
        <p className="mt-1 text-sm leading-relaxed text-ink-soft">
          Always: money added, what&apos;s spent and what&apos;s left. Never: private entries, your messages, voice notes or photos.
        </p>
      )}
      <ul className="mt-1 divide-y">
        {payer && fund.messages && (
          <>
            <Row title="Tell me when it runs low" detail={lowLine(fund)} checked={fund.messages.low} disabled={busy} onChange={(value) => void change({ low_alerts: value })}>
              {fund.messages.low && !limiting && fund.low?.limit_minor != null && (
                <Button variant="outline" size="sm" className="mt-2.5" onClick={() => setLimiting(true)}>
                  Change the limit
                </Button>
              )}
              {limiting && <LimitForm fund={fund} busy={busy} onCancel={() => setLimiting(false)} onSave={(value) => void change(value)} />}
            </Row>
            <Row
              title="One summary a week"
              detail="On Sunday evening, on WhatsApp"
              checked={fund.messages.weekly}
              disabled={busy}
              onChange={(value) => void change({ weekly: value })}
            />
          </>
        )}
        {!payer && (
          <>
            <Row
              title="Totals like groceries or bills"
              detail="Not each thing you buy"
              checked={fund.shares.categories}
              disabled={busy}
              onChange={(value) => void change({ shares_categories: value })}
            />
            <Row
              title="Each entry"
              detail="What it was for, the day and the amount"
              checked={fund.shares.entries}
              disabled={busy}
              onChange={(value) => (value ? setAsking("entries") : void change({ shares_entries: false }))}
            />
          </>
        )}
        <NameRow fund={fund} onChanged={onChanged} />
        {payer && plan && (
          <li>
            <Link href="/plan" className="-mx-2 flex items-center justify-between gap-4 rounded-xl px-2 py-3.5 transition-colors hover:bg-white/50">
              <span className="min-w-0">
                <span className="block text-sm font-medium">Plan</span>
                <span className="mt-0.5 block text-xs text-ink-soft">{statusLine(plan)}</span>
              </span>
              <ChevronRight className="size-4 shrink-0 text-ink-soft" aria-hidden="true" />
            </Link>
          </li>
        )}
      </ul>
      {payer && fund.joined && (
        <p className="mt-2 text-xs leading-relaxed text-ink-soft">
          You see what&apos;s added, spent and left{fund.shares.categories ? ", and totals by category" : ""}. You never see private entries,
          messages, voice notes or photos.
        </p>
      )}
      {action.problem && <ProblemNotice className="mt-3" problem={action.problem} />}
      <Button variant="outline" size="sm" className="mt-4" disabled={busy} onClick={() => setAsking("leave")}>
        {payer ? "Close the Home Fund" : "Leave the Home Fund"}
      </Button>

      <AlertDialog open={asking !== null} onOpenChange={(open) => !open && !busy && setAsking(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {asking === "entries" ? `Share each entry with ${other}?` : payer ? "Close the Home Fund?" : "Leave the Home Fund?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {asking === "entries"
                ? "They'll see what it was for, the day and the amount. Private entries, your messages and your voice notes stay hidden."
                : payer
                  ? `You won't see what's left at home any more. ${Other} keeps their own diary, and nothing is deleted.${plan ? " If the fund has AutoPay, it stops too, so nothing more is charged." : ""}`
                  : `${Other} won't see anything from now on. You keep your diary.`}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={busy}>{asking === "entries" ? "Leave as it is" : "Stay"}</AlertDialogCancel>
            <AlertDialogAction
              variant={asking === "entries" ? "default" : "destructive"}
              disabled={busy}
              onClick={(event) => {
                event.preventDefault();
                if (asking === "entries") void change({ shares_entries: true }).then(() => setAsking(null));
                else void leave();
              }}
            >
              {asking === "entries" ? "Share" : action.busy === "leave" ? "One moment…" : payer ? "Close it" : "Leave"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </section>
  );
}
