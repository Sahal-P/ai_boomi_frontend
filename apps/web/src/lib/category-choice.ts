import type { Transaction } from "@/lib/api/money";
import type { PersonalCategory } from "@/lib/api/personal-categories";
import type { Correction } from "@/lib/api/transactions";
import { categories } from "./api/money.ts";
import { categoryLabels } from "./labels.ts";

// A record's category in the correction form (docs/personal-categories/contract.md): one select
// holds the household's own names (`own:<id>`) and the main categories. A record with an own name
// always counts under that name's group, so choosing a main category takes the name away.

const OWN = "own:";

type Named = Pick<Transaction, "category" | "personal_category">;

export const ownValue = (id: string) => `${OWN}${id}`;

export function ownId(value: string): string | null {
  return value.startsWith(OWN) ? value.slice(OWN.length) : null;
}

/** The record's category as the select's value. */
export function categoryChoice(tx: Named): string {
  return tx.personal_category ? ownValue(tx.personal_category.id) : tx.category;
}

/** The household's choice as correction fields; empty when nothing changed. */
export function categoryCorrection(tx: Named, value: string): Pick<Correction, "category" | "personal_category_id"> {
  const current = tx.personal_category?.id ?? null;
  const own = ownId(value);
  if (own !== null) return own === current ? {} : { personal_category_id: own };
  const result: Pick<Correction, "category" | "personal_category_id"> = {};
  const main = categories.find((item) => item === value);
  if (main && main !== tx.category) result.category = main;
  if (current !== null) result.personal_category_id = null;
  return result;
}

/**
 * The select's "Your categories" options: the household's names, each with the group it counts
 * under, and the record's own name even before the list loads or after it was removed.
 */
export function ownOptions(tx: Named, names: readonly PersonalCategory[]): { value: string; label: string }[] {
  const options = names.map((item) => ({
    value: ownValue(item.id),
    label: `${item.name} · ${categoryLabels[item.category]}`,
  }));
  const current = tx.personal_category;
  if (current && !names.some((item) => item.id === current.id)) {
    options.unshift({ value: ownValue(current.id), label: `${current.name} · ${categoryLabels[tx.category]}` });
  }
  return options;
}

/** A record's category as the household says it: its own name, with the group it counts under. */
export function categoryText(row: Named): string {
  const group = categoryLabels[row.category] ?? categoryLabels.other;
  return row.personal_category ? `${row.personal_category.name} (${group})` : group;
}

/**
 * The server's naming rule, checked before a rename is sent: 1 to 3 words and up to 24 letters,
 * without numbers or links. The server still decides (it also refuses chat replies like "ok").
 */
export function nameProblem(text: string): string | null {
  const name = text.trim().split(/\s+/u).join(" ");
  if (!name) return "Type a name.";
  if ([...name].length > 24) return "Use up to 24 letters.";
  if (name.split(" ").length > 3) return "Use up to 3 words.";
  if (/\p{Nd}/u.test(name)) return "Leave out numbers.";
  if (/[/@:]/u.test(name) || /http|www\./iu.test(name)) return "Leave out links.";
  if (!/\p{L}/u.test(name)) return "Use letters.";
  return null;
}
