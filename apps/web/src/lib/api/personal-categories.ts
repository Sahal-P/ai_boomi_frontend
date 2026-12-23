import { z } from "zod";
import { apiFetch, failure, jsonBody, requestJson } from "./http.ts";
import { categorySchema, type Category } from "./money.ts";

// A household's own categories (docs/personal-categories/contract.md): names it typed on WhatsApp,
// like "kuri", each counted under one main category. The website renames, regroups and removes them.
export const PERSONAL_NAME_LIMIT = 24;

export const personalCategorySchema = z.object({
  id: z.uuid(),
  // The server counts characters; a name with an emoji can be longer in UTF-16 units.
  name: z.string().min(1).max(100),
  category: categorySchema,
});
export type PersonalCategory = z.infer<typeof personalCategorySchema>;

export const personalCategoriesSchema = z.object({
  enabled: z.boolean(),
  limit: z.number().int().positive(),
  items: z.array(personalCategorySchema),
});
export type PersonalCategories = z.infer<typeof personalCategoriesSchema>;

export const listPersonalCategories = (signal?: AbortSignal) =>
  requestJson("/api/v1/personal-categories", personalCategoriesSchema, { signal });

/** Rename a category or count it under another group; its records move with it. */
export const changePersonalCategory = (id: string, change: { name: string } | { category: Category }) =>
  requestJson(`/api/v1/personal-categories/${encodeURIComponent(id)}`, personalCategorySchema, {
    method: "PATCH",
    ...jsonBody(change),
  });

/** Remove a category; its records keep counting under its group. */
export async function removePersonalCategory(id: string): Promise<void> {
  const response = await apiFetch(`/api/v1/personal-categories/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!response.ok) throw await failure(response);
}
