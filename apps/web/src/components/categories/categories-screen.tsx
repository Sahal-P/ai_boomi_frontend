"use client";

import { Check, Pencil, Tags, Trash2, X } from "lucide-react";
import { useId, useState } from "react";
import { PageHeader } from "@/components/app-shell/page-header";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { LoadingPanel } from "@/components/feedback/states";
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
import { useResource } from "@/hooks/use-resource";
import { categories } from "@/lib/api/money";
import {
  changePersonalCategory,
  listPersonalCategories,
  PERSONAL_NAME_LIMIT,
  removePersonalCategory,
  type PersonalCategory,
} from "@/lib/api/personal-categories";
import { nameProblem } from "@/lib/category-choice";
import { categoryLabels } from "@/lib/labels";
import { describeProblem, type Problem } from "@/lib/messages";

/** One name: rename in place, choose the group it counts under, or remove it. */
function NameRow({
  item,
  onSaved,
  onRemove,
  onStart,
  onProblem,
  onNotice,
}: {
  item: PersonalCategory;
  onSaved: (item: PersonalCategory) => void;
  onRemove: (item: PersonalCategory) => void;
  /** A change starts: earlier notices and problems no longer apply. */
  onStart: () => void;
  onProblem: (problem: Problem) => void;
  onNotice: (notice: string) => void;
}) {
  const id = useId();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(item.name);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function rename() {
    const problem = nameProblem(draft);
    if (problem) {
      setError(problem);
      return;
    }
    const name = draft.trim().split(/\s+/u).join(" ");
    if (name === item.name) {
      setEditing(false);
      return;
    }
    setBusy(true);
    onStart();
    try {
      const saved = await changePersonalCategory(item.id, { name });
      onSaved(saved);
      onNotice(`Renamed to ${saved.name}.`);
      setEditing(false);
    } catch (reason) {
      onProblem(describeProblem(reason, "That name couldn't be changed"));
    } finally {
      setBusy(false);
    }
  }

  async function regroup(value: string) {
    const category = categories.find((option) => option === value);
    if (!category || category === item.category) return;
    setBusy(true);
    onStart();
    try {
      const saved = await changePersonalCategory(item.id, { category });
      onSaved(saved);
      onNotice(`${saved.name} now counts under ${categoryLabels[saved.category]}, and so do its records.`);
    } catch (reason) {
      onProblem(describeProblem(reason, "That group couldn't be changed"));
    } finally {
      setBusy(false);
    }
  }

  if (editing) {
    return (
      <li className="py-4">
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            void rename();
          }}
        >
          <label htmlFor={`${id}-name`} className="text-xs font-semibold">
            New name for {item.name}
          </label>
          <Input
            id={`${id}-name`}
            value={draft}
            maxLength={PERSONAL_NAME_LIMIT}
            autoComplete="off"
            autoFocus
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? `${id}-error` : undefined}
            onChange={(event) => {
              setDraft(event.target.value);
              setError(null);
            }}
            className="mt-1.5"
          />
          {error && (
            <p id={`${id}-error`} className="mt-1 text-xs font-medium text-destructive">
              {error}
            </p>
          )}
          <div className="mt-2 flex flex-wrap gap-2">
            <Button type="submit" size="sm" disabled={busy}>
              <Check aria-hidden="true" /> {busy ? "Saving…" : "Save"}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={busy}
              onClick={() => {
                setDraft(item.name);
                setError(null);
                setEditing(false);
              }}
            >
              <X aria-hidden="true" /> Cancel
            </Button>
          </div>
        </form>
      </li>
    );
  }
  return (
    <li className="py-4">
      <div className="flex items-center gap-1">
        <p className="min-w-0 flex-1 text-[15px] font-semibold break-words text-ink">{item.name}</p>
        <Button
          variant="ghost"
          size="icon"
          className="size-11 shrink-0"
          aria-label={`Rename ${item.name}`}
          disabled={busy}
          onClick={() => setEditing(true)}
        >
          <Pencil aria-hidden="true" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          className="size-11 shrink-0"
          aria-label={`Remove ${item.name}`}
          disabled={busy}
          onClick={() => onRemove(item)}
        >
          <Trash2 aria-hidden="true" />
        </Button>
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <label htmlFor={`${id}-group`} className="text-sm text-ink-soft">
          Counts under
        </label>
        <select
          id={`${id}-group`}
          value={item.category}
          disabled={busy}
          onChange={(event) => void regroup(event.target.value)}
          className="field field-select h-11 min-w-0 flex-1 rounded-lg px-3 text-sm sm:max-w-64"
        >
          {categories.map((value) => (
            <option key={value} value={value}>
              {categoryLabels[value]}
            </option>
          ))}
        </select>
      </div>
    </li>
  );
}

/**
 * The household's own categories (docs/personal-categories/contract.md): names typed on WhatsApp,
 * like kuri or maid, each counted under one main category so reports and budgets stay the same.
 */
export function CategoriesScreen() {
  const ids = useId();
  const names = useResource("personal-categories", (signal) => listPersonalCategories(signal));
  const [problem, setProblem] = useState<Problem | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [removing, setRemoving] = useState<PersonalCategory | null>(null);
  const data = names.data;

  function update(change: (items: PersonalCategory[]) => PersonalCategory[]) {
    if (data) names.replace({ ...data, items: change(data.items) });
  }

  function start() {
    setProblem(null);
    setNotice(null);
  }

  async function remove(item: PersonalCategory) {
    start();
    try {
      await removePersonalCategory(item.id);
      update((items) => items.filter((row) => row.id !== item.id));
      setNotice(`${item.name} is removed. Its records still count under ${categoryLabels[item.category]}.`);
    } catch (reason) {
      setProblem(describeProblem(reason, "That category couldn't be removed"));
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Your categories"
        description="Names you gave on WhatsApp, like kuri or maid. Each one counts under a main category, so reports and budgets stay the same."
      />
      <div role="status" aria-live="polite">
        {notice && <p className="rounded-2xl bg-white/60 p-4 text-sm font-medium">{notice}</p>}
      </div>
      {problem && <ProblemNotice problem={problem} />}
      {names.status === "loading" && <LoadingPanel label="Loading your categories…" />}
      {names.error !== null && (
        <ProblemNotice problem={describeProblem(names.error, "Your categories couldn't be loaded")} onRetry={names.reload} />
      )}

      {data && (
        <section aria-labelledby={`${ids}-names`} className="surface max-w-2xl rounded-3xl p-5 sm:p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 id={`${ids}-names`} className="text-lg font-semibold">
                Your names
              </h2>
              <p className="mt-1 text-sm text-ink-soft">
                {data.items.length} of {data.limit}.
                {data.enabled && " To add one, tap Category on a saved entry in WhatsApp and type a name."}
              </p>
            </div>
            <Tags className="mt-1 size-5 shrink-0 text-ink-soft" aria-hidden="true" />
          </div>
          {data.items.length === 0 ? (
            <p className="mt-4 text-sm text-ink-soft">
              {data.enabled
                ? "No names yet. Names work best for things you pay often, like kuri or maid."
                : "Your own categories aren't available yet."}
            </p>
          ) : (
            <ul className="mt-2 divide-y">
              {data.items.map((item) => (
                <NameRow
                  key={item.id}
                  item={item}
                  onStart={start}
                  onProblem={setProblem}
                  onNotice={setNotice}
                  onRemove={setRemoving}
                  onSaved={(saved) => update((items) => items.map((row) => (row.id === saved.id ? saved : row)))}
                />
              ))}
            </ul>
          )}
        </section>
      )}

      <AlertDialog open={removing !== null} onOpenChange={(open) => !open && setRemoving(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Remove {removing?.name}?</AlertDialogTitle>
            <AlertDialogDescription>
              Its records stay and keep counting under {removing ? categoryLabels[removing.category] : "their group"}.
              FinBoy stops offering it on WhatsApp, where you can type it again any time.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              onClick={() => {
                const item = removing;
                setRemoving(null);
                if (item) void remove(item);
              }}
            >
              Remove
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
