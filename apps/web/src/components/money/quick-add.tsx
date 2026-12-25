"use client";

import { Check, House, Mic, Plus, RotateCcw, Square } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";
import { useHouseholdAccess } from "@/components/app-shell/household-context";
import { PremiumPill } from "@/components/billing/premium-pill";
import { usePremium } from "@/components/billing/premium-provider";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { ThinkingOrb } from "@/components/feedback/thinking-orb";
import { PrivateSwitch } from "@/components/fund/private-switch";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { useAction } from "@/hooks/use-action";
import { useMediaQuery } from "@/hooks/use-media-query";
import { useVoiceRecorder } from "@/hooks/use-voice-recorder";
import {
  type EntryFields,
  type EntryPreview,
  type EntrySaved,
  previewEntry,
  saveEntry,
} from "@/lib/api/entries";
import { addMoney, changeMoney } from "@/lib/api/fund";
import { categories, formatMoney, inputPaise, updateObligation } from "@/lib/api/money";
import { decide } from "@/lib/api/transactions";
import { istDate } from "@/lib/dates";
import { categoryLabels } from "@/lib/labels";

const EXAMPLES: { text: string; lang?: string }[] = [
  { text: "Paid the milkman 500" },
  { text: "Got salary 25,000" },
  { text: "School fees 2,000 due on the 10th" },
  { text: "दूधवाले को 500 दिए", lang: "hi" },
  { text: "പാൽക്കാരന് 500 കൊടുത്തു", lang: "ml" },
];

type Draft = {
  kind: EntryFields["kind"];
  amount: string;
  who: string;
  category: EntryFields["category"];
  date: string;
  /** At home in a Home Fund: not paid from it. */
  private: boolean;
};

function draftFrom(preview: EntryPreview): Draft {
  const kind = preview.kind === "received" || preview.kind === "due" ? preview.kind : "spent";
  return {
    kind,
    amount: preview.amount_minor ? String(preview.amount_minor / 100) : "",
    who: (kind === "due" ? preview.label ?? preview.counterparty : preview.counterparty) ?? "",
    category: preview.category,
    // A due whose date wasn't read stays empty, so it is chosen rather than silently today.
    date: (kind === "due" ? preview.due_date ?? "" : preview.day ?? istDate(new Date())),
    private: preview.private,
  };
}

const kindNames: Record<Draft["kind"], string> = {
  spent: "Money out",
  received: "Money in",
  due: "To pay later",
};

const ENTRY_DATE_WINDOW_MS = 366 * 86_400_000;
const MAX_ENTRY_PAISE = 1_000_000_000;

/**
 * Quick add shares one draft and save flow for a sentence preview and manual entry.
 * Undo rejects a transaction or dismisses an upcoming payment.
 */
export function QuickAdd({
  open,
  onOpenChange,
  onSaved,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSaved: () => void;
}) {
  const ids = useId();
  const wide = useMediaQuery("(min-width: 640px)");
  const action = useAction();
  const [text, setText] = useState("");
  const [hint, setHint] = useState<"question" | "unclear" | "cash" | null>(null);
  // "sent 50000 home" by someone in a Home Fund: money for the fund, never an entry.
  const [sentHome, setSentHome] = useState<EntryPreview["sent_home"]>(null);
  const [added, setAdded] = useState<{ id: string; amount: number; waiting: boolean; undone: boolean } | null>(null);
  const { homeFund } = useHouseholdAccess();
  const atHome = homeFund?.role === "home";
  const [draft, setDraft] = useState<Draft | null>(null);
  const [saved, setSaved] = useState<{ result: EntrySaved; summary: string } | null>(null);
  const [undone, setUndone] = useState(false);
  const voice = useVoiceRecorder((transcript) => setText(transcript));
  const premium = usePremium();
  const listening = voice.state.step === "requesting" || voice.state.step === "recording";
  const amount = draft ? inputPaise(draft.amount) : null;
  const today = istDate(new Date());
  const due = draft?.kind === "due";
  const todayMs = Date.parse(today);
  const minDate = due ? today : new Date(todayMs - ENTRY_DATE_WINDOW_MS).toISOString().slice(0, 10);
  const maxDate = due ? new Date(todayMs + ENTRY_DATE_WINDOW_MS).toISOString().slice(0, 10) : today;
  const validDate = draft !== null && draft.date >= minDate && draft.date <= maxDate;
  const validAmount = amount !== null && amount <= MAX_ENTRY_PAISE;
  const showAmountError = Boolean(draft?.amount) && !validAmount;

  function reset() {
    setText("");
    setHint(null);
    setSentHome(null);
    setAdded(null);
    setDraft(null);
    setSaved(null);
    setUndone(false);
    action.clear();
    voice.cancel();
  }

  function changeOpen(next: boolean) {
    if (!next && (action.busy === "save" || action.busy === "undo")) return;
    if (!next) reset();
    onOpenChange(next);
  }

  async function read() {
    const sentence = text.trim();
    if (!sentence) return;
    setHint(null);
    setSentHome(null);
    const preview = await action.run("read", "FinBoy couldn't read that", () => previewEntry(sentence));
    if (!preview) return;
    if (preview.kind === "home_fund" && preview.sent_home) {
      setSentHome(preview.sent_home);
      return;
    }
    if (preview.kind === "question" || preview.kind === "unclear" || preview.kind === "cash" || !preview.amount_minor) {
      setHint(preview.kind === "question" || preview.kind === "cash" ? preview.kind : "unclear");
      return;
    }
    setDraft(draftFrom(preview));
  }

  async function addToFund() {
    if (!sentHome?.amount_minor) return;
    const { amount_minor, day, foreign_amount, foreign_currency } = sentHome;
    const result = await action.run("save", "The money wasn't added", () =>
      addMoney({ amount_minor, day, ...(foreign_amount && foreign_currency ? { foreign_amount, foreign_currency } : {}) }),
    );
    if (!result) return;
    setAdded({ id: result.topup_id, amount: amount_minor, waiting: result.same_as !== null, undone: false });
    onSaved();
  }

  async function undoAdded() {
    if (!added) return;
    const page = await action.run("undo", "It wasn't taken out", () => changeMoney(added.id, { action: "remove" }));
    if (!page) return;
    setAdded({ ...added, undone: true });
    onSaved();
  }

  async function save() {
    if (!draft || !validAmount || !validDate) return;
    const result = await action.run("save", "This entry wasn't saved", () =>
      saveEntry({
        kind: draft.kind,
        amount_minor: amount,
        counterparty: draft.who.trim() || null,
        label: draft.who.trim() || null,
        category: draft.category,
        day: draft.kind === "due" ? null : draft.date,
        due_date: draft.kind === "due" ? draft.date : null,
        ...(atHome && draft.kind === "spent" && draft.private ? { private: true } : {}),
      }),
    );
    if (!result) return;
    setSaved({
      result,
      summary: `${formatMoney(amount)} · ${draft.who.trim() || kindNames[draft.kind]}`,
    });
    onSaved();
  }

  async function undo() {
    if (!saved) return;
    const { result } = saved;
    const ok = await action.run("undo", "This entry couldn't be undone", async () => {
      if (result.kind === "record" && result.transaction_id) {
        // Undoing the Save itself would only send the entry back to Review.
        await decide(result.transaction_id, { action: "reject", expected_version: result.data_version });
      } else if (result.obligation_id) {
        await updateObligation(result.obligation_id, {
          expected_version: result.data_version,
          status: "dismissed",
        });
      }
      return true;
    });
    if (ok) {
      setUndone(true);
      onSaved();
    }
  }

  return (
    <Sheet open={open} onOpenChange={changeOpen}>
      <SheetContent
        side={wide ? "right" : "bottom"}
        className="gap-0 overflow-y-auto p-5 data-[side=bottom]:max-h-[92dvh] sm:max-w-md sm:p-6"
        aria-describedby={saved || added ? undefined : `${ids}-description`}
      >
        <SheetHeader className="p-0">
          <SheetTitle className="text-xl">Add money in or out</SheetTitle>
          {!saved && !added && (
            <SheetDescription id={`${ids}-description`}>
              {draft
                ? "Nothing is added until you save."
                : "Type or say what happened, or enter the details yourself."}
            </SheetDescription>
          )}
        </SheetHeader>

        {added ? (
          <div className="mt-5 space-y-4" role="status">
            <p className="flex items-center gap-3 rounded-2xl bg-sunflower/50 p-4 text-base font-semibold">
              <House className="size-5 shrink-0" aria-hidden="true" />
              {added.undone
                ? `Taken out of the Home Fund: ${formatMoney(added.amount)}`
                : added.waiting
                  ? `Is ${formatMoney(added.amount)} the same money that was already added? Answer on the Home Fund page.`
                  : `Added to the Home Fund: ${formatMoney(added.amount)}`}
            </p>
            {action.problem && <ProblemNotice problem={action.problem} />}
            <div className="flex flex-wrap gap-2">
              {!added.undone && !added.waiting && (
                <Button variant="outline" onClick={() => void undoAdded()} disabled={action.busy !== null}>
                  <RotateCcw aria-hidden="true" /> {action.busy === "undo" ? "Undoing…" : "Undo"}
                </Button>
              )}
              <Button asChild>
                <Link href="/fund" onClick={() => changeOpen(false)}>
                  Open the Home Fund
                </Link>
              </Button>
              <Button variant="ghost" onClick={() => changeOpen(false)} disabled={action.busy !== null}>
                Done
              </Button>
            </div>
          </div>
        ) : saved ? (
          <div className="mt-5 space-y-4" role="status">
            <p className="flex items-center gap-3 rounded-2xl bg-sunflower/50 p-4 text-base font-semibold">
              <Check className="size-5 shrink-0" aria-hidden="true" />
              {undone ? `Undone: ${saved.summary}` : `Added: ${saved.summary}`}
            </p>
            {action.problem && <ProblemNotice problem={action.problem} />}
            <div className="flex flex-wrap gap-2">
              {!undone && (
                <Button variant="outline" onClick={() => void undo()} disabled={action.busy !== null}>
                  <RotateCcw aria-hidden="true" /> {action.busy === "undo" ? "Undoing…" : "Undo"}
                </Button>
              )}
              <Button onClick={reset} disabled={action.busy !== null}>
                <Plus aria-hidden="true" /> Add another
              </Button>
              <Button variant="ghost" onClick={() => changeOpen(false)} disabled={action.busy !== null}>
                Done
              </Button>
            </div>
          </div>
        ) : draft ? (
          <form
            className="mt-5 space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              void save();
            }}
          >
            <fieldset>
              <legend className="text-sm font-semibold">What is it?</legend>
              <div className="mt-2 grid grid-cols-3 gap-2">
                {(Object.keys(kindNames) as Draft["kind"][]).map((kind) => (
                  <label
                    key={kind}
                    className="flex min-h-11 cursor-pointer items-center justify-center rounded-full border px-2 text-center text-xs font-semibold has-checked:border-ink has-checked:bg-ink has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2"
                  >
                    <input
                      type="radio"
                      name={`${ids}-kind`}
                      className="sr-only"
                      checked={draft.kind === kind}
                      onChange={() =>
                        setDraft({
                          ...draft,
                          kind,
                          date: kind === "due" && draft.date < today ? today : kind !== "due" && draft.date > today ? today : draft.date,
                        })
                      }
                    />
                    {kindNames[kind]}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor={`${ids}-amount`} className="text-sm font-semibold">
                  Amount (₹)
                </label>
                <Input
                  id={`${ids}-amount`}
                  inputMode="decimal"
                  autoComplete="off"
                  value={draft.amount}
                  aria-invalid={showAmountError || undefined}
                  aria-describedby={showAmountError ? `${ids}-amount-error` : undefined}
                  onChange={(event) => setDraft({ ...draft, amount: event.target.value })}
                />
                {showAmountError && (
                  <p id={`${ids}-amount-error`} className="text-xs text-ink-soft">
                    Enter ₹0.01 to ₹1 crore with up to two decimal places.
                  </p>
                )}
              </div>
              <div className="space-y-1.5">
                <label htmlFor={`${ids}-date`} className="text-sm font-semibold">
                  {draft.kind === "due" ? "Due on" : "Date"}
                </label>
                <Input
                  id={`${ids}-date`}
                  type="date"
                  value={draft.date}
                  min={minDate}
                  max={maxDate}
                  aria-invalid={!validDate || undefined}
                  aria-describedby={!validDate ? `${ids}-date-error` : undefined}
                  onChange={(event) => setDraft({ ...draft, date: event.target.value })}
                />
                {!validDate && (
                  <p id={`${ids}-date-error`} className="text-xs text-ink-soft">
                    {due ? "Choose a date within the next year." : "Choose a date within the past year through today."}
                  </p>
                )}
              </div>
            </div>
            <div className="space-y-1.5">
              <label htmlFor={`${ids}-who`} className="text-sm font-semibold">
                {draft.kind === "due" ? "What it's for" : draft.kind === "received" ? "From" : "To or for"}{" "}
                <span className="font-normal text-ink-soft">(optional)</span>
              </label>
              <Input
                id={`${ids}-who`}
                maxLength={60}
                value={draft.who}
                onChange={(event) => setDraft({ ...draft, who: event.target.value })}
              />
            </div>
            {!due && (
              <div className="space-y-1.5">
                <label htmlFor={`${ids}-category`} className="text-sm font-semibold">
                  Category
                </label>
                <select
                  id={`${ids}-category`}
                  value={draft.category}
                  onChange={(event) =>
                    setDraft({ ...draft, category: event.target.value as Draft["category"] })
                  }
                  className="field field-select h-11 w-full rounded-lg pl-3 text-sm"
                >
                  {categories.map((category) => (
                    <option key={category} value={category}>
                      {categoryLabels[category]}
                    </option>
                  ))}
                </select>
              </div>
            )}
            {atHome && draft.kind === "spent" && (
              <PrivateSwitch checked={draft.private} onChange={(value) => setDraft({ ...draft, private: value })} />
            )}
            {action.problem && <ProblemNotice problem={action.problem} />}
            <div className="flex flex-wrap gap-2">
              <Button type="submit" size="lg" disabled={action.busy !== null || !validAmount || !validDate}>
                <Check aria-hidden="true" /> {action.busy === "save" ? "Saving…" : "Save"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                disabled={action.busy !== null}
                onClick={() => {
                  action.clear();
                  setDraft(null);
                }}
              >
                Back
              </Button>
            </div>
          </form>
        ) : (
          <form
            className="mt-5 space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              void read();
            }}
          >
            <label htmlFor={`${ids}-text`} className="sr-only">
              What happened?
            </label>
            <Textarea
              id={`${ids}-text`}
              rows={3}
              maxLength={500}
              placeholder="Paid the milkman 500"
              enterKeyHint="next"
              value={text}
              onChange={(event) => {
                setText(event.target.value);
                setHint(null);
                setSentHome(null);
              }}
              onKeyDown={(event) => {
                // One sentence, so Enter works like Next. Shift+Enter still breaks the line, and
                // Enter that picks a word in a Hindi input method (229 in Safari) is left alone.
                if (event.key !== "Enter" || event.shiftKey) return;
                if (event.nativeEvent.isComposing || event.keyCode === 229) return;
                event.preventDefault();
                if (text.trim() && action.busy === null && !listening) void read();
              }}
              className="text-base"
            />
            <div className="flex flex-wrap gap-2">
              {EXAMPLES.map((example) => (
                <button
                  key={example.text}
                  type="button"
                  lang={example.lang}
                  className="rounded-full bg-well px-3 py-1.5 text-xs font-medium ring-1 ring-ink/5 hover:bg-white"
                  onClick={() => {
                    setText(example.text);
                    setHint(null);
                    setSentHome(null);
                  }}
                >
                  {example.text}
                </button>
              ))}
            </div>
            {hint === "question" && (
              <p role="status" className="rounded-2xl bg-white/70 p-3 text-sm leading-relaxed">
                That sounds like a question.{" "}
                <Link href="/assistant" className="font-semibold underline underline-offset-4">
                  Ask FinBoy instead
                </Link>
                .
              </p>
            )}
            {hint === "cash" && (
              <p role="status" className="rounded-2xl bg-white/70 p-3 text-sm leading-relaxed">
                Taking out cash isn&apos;t spending, so there&apos;s nothing to add. Add what you spend it on.
              </p>
            )}
            {sentHome && (
              <div role="status" className="space-y-3 rounded-2xl bg-white/70 p-3 text-sm leading-relaxed">
                <p>
                  {sentHome.amount_minor ? (
                    <>
                      That&apos;s money for the Home Fund: <strong>{formatMoney(sentHome.amount_minor)}</strong>
                      {sentHome.foreign_amount && ` (${Number(sentHome.foreign_amount).toLocaleString("en-US")} ${sentHome.foreign_currency})`}.
                    </>
                  ) : (
                    "That's money for the Home Fund. Add the rupees too, like “sent 2000 AED home, 46000”."
                  )}
                </p>
                {sentHome.amount_minor && (
                  <Button type="button" size="sm" disabled={action.busy !== null} onClick={() => void addToFund()}>
                    <House aria-hidden="true" /> {action.busy === "save" ? "Adding…" : "Add it to the Home Fund"}
                  </Button>
                )}
              </div>
            )}
            {hint === "unclear" && (
              <p role="status" className="rounded-2xl bg-white/70 p-3 text-sm leading-relaxed">
                Say it with an amount, like <strong>&ldquo;Spent 500 on milk&rdquo;</strong>,{" "}
                <strong>&ldquo;Got 2,000 from PM Kisan&rdquo;</strong> or{" "}
                <strong lang="ml">&ldquo;പാൽക്കാരന് 500 കൊടുത്തു&rdquo;</strong>.
              </p>
            )}
            {voice.state.step === "error" && <ProblemNotice problem={voice.state.problem} />}
            {action.problem && <ProblemNotice problem={action.problem} />}
            <div className="flex flex-wrap items-center gap-2">
              <Button type="submit" size="lg" disabled={!text.trim() || action.busy !== null || listening}>
                {action.busy === "read" ? "Reading…" : "Next"}
              </Button>
              {listening ? (
                <Button type="button" variant="outline" size="lg" onClick={voice.stop}>
                  <Square aria-hidden="true" /> Stop
                </Button>
              ) : (
                <Button
                  type="button"
                  variant="outline"
                  size="lg"
                  onClick={() => {
                    if (premium.premium) return void voice.start();
                    // One sheet at a time keeps the blur budget: close this one, then explain Premium.
                    onOpenChange(false);
                    premium.open("voice");
                  }}
                  disabled={action.busy !== null || voice.state.step === "transcribing"}
                >
                  <Mic aria-hidden="true" /> {voice.state.step === "transcribing" ? "Listening…" : "Say it"}
                  {premium.sells && <PremiumPill />}
                </Button>
              )}
              <Button
                type="button"
                variant="ghost"
                size="lg"
                disabled={action.busy !== null || listening || voice.state.step === "transcribing"}
                onClick={() => {
                  action.clear();
                  setDraft({ kind: "spent", amount: "", who: "", category: "other", date: today, private: false });
                }}
              >
                Enter manually
              </Button>
              {(listening || voice.state.step === "transcribing" || action.busy === "read") && (
                <ThinkingOrb state={listening ? "listening" : "working"} size={20} />
              )}
            </div>
          </form>
        )}
      </SheetContent>
    </Sheet>
  );
}
