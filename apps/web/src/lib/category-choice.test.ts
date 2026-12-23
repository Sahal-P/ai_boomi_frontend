import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { transactionSchema } from "./api/money.ts";
import {
  changePersonalCategory,
  listPersonalCategories,
  personalCategoriesSchema,
  removePersonalCategory,
} from "./api/personal-categories.ts";
import { categoryChoice, categoryCorrection, categoryText, nameProblem, ownOptions, ownValue } from "./category-choice.ts";

const KURI = "6a0c3a4e-1f1b-4c55-9a43-6c1f8f6d2b10";
const MAID = "0d8e8a9b-5b0e-4f1e-8f7b-2a7c3d4e5f60";
const plain = { category: "groceries", personal_category: null } as const;
const named = { category: "investments", personal_category: { id: KURI, name: "kuri" } } as const;

const originalFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = originalFetch;
});

test("a record's own name is the select's value, and a main category is itself", () => {
  assert.equal(categoryChoice(plain), "groceries");
  assert.equal(categoryChoice(named), `own:${KURI}`);
});

test("choosing an own name sends only the name; the server moves the record to its group", () => {
  assert.deepEqual(categoryCorrection(plain, ownValue(MAID)), { personal_category_id: MAID });
  assert.deepEqual(categoryCorrection(named, ownValue(MAID)), { personal_category_id: MAID });
  assert.deepEqual(categoryCorrection(named, ownValue(KURI)), {});
});

test("choosing a main category takes the own name away, even under the same group", () => {
  assert.deepEqual(categoryCorrection(named, "food_dining"), { category: "food_dining", personal_category_id: null });
  assert.deepEqual(categoryCorrection(named, "investments"), { personal_category_id: null });
  assert.deepEqual(categoryCorrection(plain, "food_dining"), { category: "food_dining" });
  assert.deepEqual(categoryCorrection(plain, "groceries"), {});
  assert.deepEqual(categoryCorrection(plain, "salary_bonus"), {});
});

test("the select lists the household's names with their group, keeping the record's own", () => {
  const names = [{ id: MAID, name: "maid", category: "wages" }] as const;
  assert.deepEqual(ownOptions(plain, names), [{ value: `own:${MAID}`, label: "maid · Wages" }]);
  // The record's own name stays an option before the list loads and after it was removed.
  assert.deepEqual(ownOptions(named, names), [
    { value: `own:${KURI}`, label: "kuri · Investments" },
    { value: `own:${MAID}`, label: "maid · Wages" },
  ]);
  assert.deepEqual(ownOptions(named, []), [{ value: `own:${KURI}`, label: "kuri · Investments" }]);
  assert.deepEqual(ownOptions(plain, []), []);
});

test("rows say the own name with the group it counts under", () => {
  assert.equal(categoryText(plain), "Groceries");
  assert.equal(categoryText(named), "kuri (Investments)");
});

test("a rename is checked like the server checks it", () => {
  for (const good of ["kuri", "Chitty fund", "maid salary", "മീൻ", "किटी"]) assert.equal(nameProblem(good), null, good);
  assert.equal(nameProblem("  "), "Type a name.");
  assert.equal(nameProblem("kuri 500"), "Leave out numbers.");
  assert.equal(nameProblem("कुरी ५००"), "Leave out numbers.");
  assert.equal(nameProblem("one two three four"), "Use up to 3 words.");
  assert.equal(nameProblem("a".repeat(25)), "Use up to 24 letters.");
  assert.equal(nameProblem("www.kuri.in"), "Leave out links.");
  assert.equal(nameProblem("👍"), "Use letters.");
});

test("records from older servers have no own name", () => {
  const record = transactionSchema.shape.personal_category.parse(undefined);
  assert.equal(record, null);
  assert.equal(transactionSchema.shape.personal_category.safeParse({ id: "kuri", name: "kuri" }).success, false);
});

test("the household's names are read, changed and removed through the API", async () => {
  const calls: { url: string; method: string; body: string | null }[] = [];
  const list = { enabled: true, limit: 10, items: [{ id: KURI, name: "kuri", category: "investments" }] };
  globalThis.fetch = async (input, init) => {
    calls.push({ url: String(input), method: init?.method ?? "GET", body: typeof init?.body === "string" ? init.body : null });
    if (init?.method === "DELETE") return new Response(null, { status: 204 });
    if (init?.method === "PATCH") return Response.json({ id: KURI, name: "Chitty", category: "investments" });
    return Response.json(list);
  };
  assert.deepEqual(await listPersonalCategories(), list);
  assert.equal((await changePersonalCategory(KURI, { name: "Chitty" })).name, "Chitty");
  await removePersonalCategory(KURI);
  assert.deepEqual(
    calls.map(({ url, method, body }) => [new URL(url).pathname, method, body]),
    [
      ["/api/v1/personal-categories", "GET", null],
      [`/api/v1/personal-categories/${KURI}`, "PATCH", JSON.stringify({ name: "Chitty" })],
      [`/api/v1/personal-categories/${KURI}`, "DELETE", null],
    ],
  );
  assert.equal(personalCategoriesSchema.safeParse({ ...list, items: [{ id: KURI, name: "", category: "other" }] }).success, false);
  assert.equal(personalCategoriesSchema.safeParse({ ...list, items: [{ id: KURI, name: "kuri", category: "kuri" }] }).success, false);
});

test("a refused rename keeps its fixed code", async () => {
  globalThis.fetch = async () =>
    Response.json({ error: { code: "category_name_taken", message: "x", request_id: "abc" } }, { status: 409 });
  await assert.rejects(changePersonalCategory(KURI, { name: "maid" }), (error: unknown) => {
    assert.equal((error as { code?: string }).code, "category_name_taken");
    return true;
  });
});
