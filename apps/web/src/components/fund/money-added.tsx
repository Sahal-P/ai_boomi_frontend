"use client";

import { Check, Pencil, Plus, RotateCcw, Trash2 } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAction } from "@/hooks/use-action";
import {
  addMoney,
  changeMoney,
  CURRENCIES,
  type Currency,
  type Fund,
  type FundPage,
  type FundTopup,
  type MoneyChange,
} from "@/lib/api/fund";
import { formatMoney, inputPaise } from "@/lib/api/money";
import { formatDay, istDate } from "@/lib/dates";
import { otherPerson } from "@/lib/fund";

const MOST = 1_000_000_000; // ₹1 crore
const SHOWN = 5;
const YEAR_MS = 366 * 86_400_000;

/** Rupees and the day; the amount sent abroad is an optional note that is never counted. */
function AddForm({ fund, onAdded, onCancel }: { fund: Fund; onAdded: (page: FundPage) => void; onCancel: () => void }) {
  const ids = useId();
  const action = useAction();
  const today = istDate(new Date());
  const earliest = new Date(Date.parse(today) - YEAR_MS).toISOString().slice(0, 10);
  const [amount, setAmount] = useState("");
  const [day, setDay] = useState(today);
  const [abroad, setAbroad] = useState("");
  const [currency, setCurrency] = useState<Currency>("AED");
  const paise = inputPaise(amount);
  const wrong = amount !== "" && (paise === null || paise > MOST);
  const foreign = abroad.trim() === "" ? null : inputPaise(abroad);
  const wrongAbroad = abroad.trim() !== "" && foreign === null;
  const validDay = day >= earliest && day <= today;
  const ready = paise !== null && paise <= MOST && validDay && !wrongAbroad;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready || paise === null) return;
    const added = await action.run("add", "The money wasn't added", () =>
      addMoney({
        amount_minor: paise,
        day,
        ...(foreign === null ? {} : { foreign_amount: (foreign / 100).toFixed(2), foreign_currency: currency }),
      }),
    );
    if (added) onAdded(added.page);
  }

  return (
    <form onSubmit={(event) => void submit(event)} className="mt-4 space-y-4 rounded-2xl bg-white/55 p-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <label htmlFor={`${ids}-amount`} className="text-sm font-semibold">
            {fund.role === "payer" ? "Rupees they got (₹)" : "Rupees you got (₹)"}
          </label>
          <Input
            id={`${ids}-amount`}
            autoFocus
            inputMode="decimal"
            autoComplete="off"
            placeholder="50000"
            value={amount}
            aria-invalid={wrong || undefined}
            aria-describedby={wrong ? `${ids}-amount-error` : undefined}
            onChange={(event) => setAmount(event.target.value)}
          />
          {wrong && (
            <p id={`${ids}-amount-error`} className="text-xs text-ink-soft">
              Enter ₹0.01 to ₹1 crore with up to two decimal places.
            </p>
          )}
        </div>
        <div className="space-y-1.5">
          <label htmlFor={`${ids}-day`} className="text-sm font-semibold">
            Date
          </label>
          <Input id={`${ids}-day`} type="date" value={day} min={earliest} max={today} aria-invalid={!validDay || undefined} onChange={(event) => setDay(event.target.value)} />
        </div>
      </div>
      {fund.role === "payer" && (
        <div className="space-y-1.5">
          <label htmlFor={`${ids}-abroad`} className="text-sm font-semibold">
            Sent as <span className="font-normal text-ink-soft">(optional)</span>
          </label>
          <div className="flex gap-2">
            <Input
              id={`${ids}-abroad`}
              inputMode="decimal"
              autoComplete="off"
              placeholder="2000"
              value={abroad}
              aria-invalid={wrongAbroad || undefined}
              className="min-w-0 flex-1"
              onChange={(event) => setAbroad(event.target.value)}
            />
            <label htmlFor={`${ids}-currency`} className="sr-only">
              Currency
            </label>
            <select
              id={`${ids}-currency`}
              value={currency}
              onChange={(event) => setCurrency(event.target.value as Currency)}
              className="field field-select h-11 w-28 shrink-0 rounded-lg pl-3 text-sm"
            >
              {CURRENCIES.map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </select>
          </div>
          <p className="text-xs text-ink-soft">Only a note. The Home Fund counts rupees.</p>
        </div>
      )}
      {action.problem && <ProblemNotice problem={action.problem} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={!ready || action.busy !== null}>
          <Check aria-hidden="true" /> {action.busy ? "Adding…" : "Add"}
        </Button>
        <Button type="button" variant="ghost" disabled={action.busy !== null} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function AmountForm({
  topup,
  busy,
  onSave,
  onCancel,
}: {
  topup: FundTopup;
  busy: boolean;
  onSave: (paise: number) => void;
  onCancel: () => void;
}) {
  const id = useId();
  const [amount, setAmount] = useState(String(topup.amount_minor / 100));
  const paise = inputPaise(amount);
  const valid = paise !== null && paise <= MOST;
  return (
    <form
      className="mt-3 flex flex-wrap items-end gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        if (valid && paise !== null) onSave(paise);
      }}
    >
      <div className="min-w-0 flex-1 basis-36 space-y-1.5">
        <label htmlFor={id} className="text-sm font-semibold">
          Right amount (₹)
        </label>
        <Input
          id={id}
          autoFocus
          inputMode="decimal"
          autoComplete="off"
          value={amount}
          aria-invalid={!valid || undefined}
          onChange={(event) => setAmount(event.target.value)}
        />
      </div>
      <Button type="submit" className="h-11" disabled={!valid || busy}>
        {busy ? "Saving…" : "Save"}
      </Button>
      <Button type="button" variant="ghost" className="h-11" disabled={busy} onClick={onCancel}>
        Cancel
      </Button>
    </form>
  );
}

/** Every transfer into the fund. Each person fixes only what they added themselves. */
export function MoneyAdded({
  fund,
  adding,
  onAdding,
  onChanged,
}: {
  fund: Fund;
  adding: boolean;
  onAdding: (open: boolean) => void;
  onChanged: (page: FundPage) => void;
}) {
  const action = useAction();
  const [editing, setEditing] = useState<string | null>(null);
  const [removed, setRemoved] = useState<{ id: string; amount: number } | null>(null);
  const [all, setAll] = useState(false);
  const other = otherPerson(fund, true);
  const rows = all ? fund.topups : fund.topups.slice(0, SHOWN);

  async function change(id: string, request: MoneyChange, title: string) {
    const page = await action.run(id, title, () => changeMoney(id, request));
    if (!page) return false;
    setEditing(null);
    onChanged(page);
    return true;
  }

  return (
    <section id="money-added" aria-labelledby="money-added-title" className="surface scroll-mt-24 rounded-3xl p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="money-added-title" className="text-lg font-semibold">
          Money added
        </h2>
        {!adding && (
          <Button variant="outline" size="sm" onClick={() => onAdding(true)}>
            <Plus aria-hidden="true" /> Add
          </Button>
        )}
      </div>
      {adding && (
        <AddForm
          fund={fund}
          onCancel={() => onAdding(false)}
          onAdded={(page) => {
            onAdding(false);
            setRemoved(null);
            onChanged(page);
          }}
        />
      )}
      {removed && (
        <p role="status" className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-white/60 px-4 py-2.5 text-sm font-medium">
          Taken out: {formatMoney(removed.amount)}
          <Button
            variant="outline"
            size="sm"
            disabled={action.busy !== null}
            onClick={() => void change(removed.id, { action: "restore" }, "It wasn't put back").then((done) => done && setRemoved(null))}
          >
            <RotateCcw aria-hidden="true" /> Put it back
          </Button>
        </p>
      )}
      {action.problem && <ProblemNotice className="mt-4" problem={action.problem} />}
      {!fund.topups.length && !adding && !removed && (
        <p className="mt-3 text-sm text-ink-soft">
          {fund.role === "payer"
            ? "Nothing yet. Add each transfer here, or tell FinBoy on WhatsApp: “sent 50000 home”."
            : `Nothing yet. When money comes, add it here, or tell FinBoy on WhatsApp${fund.other_name ? `: “got 50000 from ${fund.other_name}”` : ""}.`}
        </p>
      )}
      {rows.length > 0 && (
        <ul className="mt-2 divide-y">
          {rows.map((topup) => (
            <li key={topup.id} className="py-3">
              <div className="flex items-center gap-3">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium">{formatDay(topup.day)}</p>
                  <p className="mt-0.5 text-xs text-ink-soft">
                    {topup.mine ? "Added by you" : `Added by ${other}`}
                    {topup.foreign && ` · ${topup.foreign}`}
                  </p>
                </div>
                <strong className="text-sm tabular-nums">{formatMoney(topup.amount_minor)}</strong>
                {topup.mine && !topup.waiting && editing !== topup.id && (
                  <span className="flex">
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Fix the amount added on ${formatDay(topup.day)}`}
                      disabled={action.busy !== null}
                      onClick={() => setEditing(topup.id)}
                    >
                      <Pencil aria-hidden="true" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Take out ${formatMoney(topup.amount_minor)} added on ${formatDay(topup.day)}`}
                      disabled={action.busy !== null}
                      onClick={() =>
                        void change(topup.id, { action: "remove" }, "It wasn't taken out").then(
                          (done) => done && setRemoved({ id: topup.id, amount: topup.amount_minor }),
                        )
                      }
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </span>
                )}
              </div>
              {editing === topup.id && (
                <AmountForm
                  topup={topup}
                  busy={action.busy === topup.id}
                  onCancel={() => setEditing(null)}
                  onSave={(paise) => void change(topup.id, { amount_minor: paise }, "The amount wasn't changed")}
                />
              )}
              {topup.waiting && topup.mine && (
                <div className="mt-3 rounded-2xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950">
                  <p>
                    {other} already added {formatMoney(topup.amount_minor)} around that day. Is this the same money? It isn&apos;t counted yet.
                  </p>
                  <div className="mt-2.5 flex flex-wrap gap-2">
                    <Button size="sm" disabled={action.busy !== null} onClick={() => void change(topup.id, { action: "same" }, "That wasn't saved")}>
                      Same money
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={action.busy !== null}
                      onClick={() => void change(topup.id, { action: "both" }, "That wasn't saved")}
                    >
                      No, add it too
                    </Button>
                  </div>
                </div>
              )}
              {topup.waiting && !topup.mine && <p className="mt-1.5 text-xs text-ink-soft">Not counted yet: FinBoy asked {other} about it.</p>}
            </li>
          ))}
        </ul>
      )}
      {fund.topups.length > SHOWN && (
        <Button variant="ghost" size="sm" className="mt-2" aria-expanded={all} onClick={() => setAll((value) => !value)}>
          {all ? "Show fewer" : `Show all ${fund.topups.length}`}
        </Button>
      )}
    </section>
  );
}
