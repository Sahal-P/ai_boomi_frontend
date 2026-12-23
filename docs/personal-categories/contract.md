# Your own categories — contract (2 December 2026)

This is Jira **SCRUM-16**. From main `918d856` the human asked for category choice that is dynamic
and customisable, but simple, instead of fixed. The human chose:
- **scope:** WhatsApp plus the web's records. Reports, budgets, totals, Ask and triage stay by main
  category;
- **six refinements on 2 December:** protect the 10-row list, state the fallback group, a better
  group list, an Indian-chat stoplist, a way out at the cap on WhatsApp, and local spellings.

It is migration `0029_personal_categories`. `PERSONAL_CATEGORIES_ENABLED` stays false, so WhatsApp
and the web behave as before, until the human releases it.

## Why
- 14 of 162 diary records (9%) had their category corrected, and the "Pick a category" list was
  answered only 47% of the time.
- A WhatsApp list holds at most 10 rows, so 17 of the 27 main categories could never appear in it.
- Local item words (chaya, meen, pachakkari) weren't recognised.
- A word typed while the list was open only counted when it named a main category. Anything else
  was read as a new diary message.

## The model
- Every record keeps one of the 27 main categories.
- A household's own name ("kuri") sits on top and counts under one of them, its **group**. A record
  with a name always has that name's group as its category.
- So reports, budgets, totals, Ask, triage and the admin panel keep working by main category,
  unchanged.

## WhatsApp
- **The list** (Category on a saved card) still holds at most 10 rows:
  - up to 4 of the household's own names, most recently used first;
  - then at least 5 main categories, by the household's 90-day use and then the usual order;
  - "Other" last.

  The list text adds "Not here? Type a name, like: kuri". Any other own name can be typed: case and
  Malayalam chillu forms don't matter.
- **A new name**, typed while the list is open:
  - 1 to 3 words and at most 24 characters (WhatsApp's row limit), with a letter and without digits,
    `/`, `@`, `:` or links;
  - not a question and not a main category's name (those work as before);
  - not a chat reply. The stoplist covers hi, hello, ok, okay, thanks, thank you, stop, help, undo,
    yes, no, cancel, wrong, sheri, seri, ശരി, accha, अच्छा, haan, हाँ, hmm, theek, ठीक, nahi, नहीं,
    venda, വേണ്ട, pinne, പിന്നെ, ruko, रुको, baad mein and बाद में. Emoji-only replies (👍 🙏 👌 ❌)
    have no letter.

  The record takes the name at once, and the reply states the fallback: "🏷️ Saved as kuri, counted
  under Other for now. Which group should kuri count under?" A typed entry with an amount
  ("kuri 500") stays a new entry.
- **The group card** (`pick_group`, valid for 24 hours):
  - for money out: up to 5 of the household's most-used spending categories, then Savings, Loan or
    EMI, Own account and Family money;
  - for money in: the income categories, then Own account and Family money;
  - "✖️ Not a category" last. It removes the name, and the record keeps its category.

  A tap after 24 hours changes nothing. It gets "That question has expired. kuri stays under Other;
  you can change it on the website."
- **The first name** a household makes adds one line: "💡 Tip: own categories work best for things
  you pay often, like kuri or maid, not one-off shops."
- **The cap is 10 names.** An 11th gets "You have 10 own categories. Tap one to remove it and add
  maid instead", on a card (`drop_personal`, 1 hour) listing all 10, least recently used first.
  - A tap removes that name, whose records keep their group, and adds the new one.
  - The new name waits in the API's memory for an hour, never stored. If it's gone, the reply asks
    to tap Category and type it again.
  - Ignoring the card keeps all 10.
- **Learning.** Payee memory keeps the name with the category. The next entry from the same payee or
  item gets the name whenever it gets that remembered category: in the diary, quick add and
  statement import. Choosing a main category later takes the name away from the payee too.
- **Local words.** Food gains chaya and chaaya; groceries gain meen, മീൻ, pachakkari, pachakari and
  doodh. Chai, sabzi and kirana were already known.
- **Keys.** Names are compared in NFC, with legacy Malayalam chillus (consonant, virama, zero-width
  joiner) read as the atomic ones, joiners dropped, case-folded, with single spaces.

## Web
- Records show the name with its group, such as "kuri (Investments)".
- The correction form's category select gets a "Your categories" group. Picking a name moves the
  record to its group; picking a main category takes the name away, even under the same group.
- "Your categories" in the account menu lists the names: rename, change the group (open records and
  the payees that remember the name move too, each change in the record's history) or remove (its
  records keep their group). Names are created only on WhatsApp.
- The record's history shows name changes as "Your category".

## Ask's changes
Ask's proposals (`docs/advisor-edits-round/contract.md`) keep the rule that a name counts under
its group:
- a change that moves a record or a payee to another category takes its own name away;
- Undo gives the name back while it still exists under the category Undo restores.

## API (additive)
- `GET /api/v1/personal-categories` returns `{enabled, limit, items: [{id, name, category}]}`,
  sorted by name.
- `PATCH /api/v1/personal-categories/{id}` takes `{name?, category?}` (at least one) and returns the
  item. `DELETE /api/v1/personal-categories/{id}` returns 204.
- Errors: `category_not_found` 404, `category_name_invalid` 422, `category_name_taken` 409.
- Transaction views gain `personal_category: {id, name} | null`.
- A correction gains `personal_category_id` (a name's id, or null to take it away). With a name, the
  category becomes its group.
- The session gains `personal_categories: boolean`.

## Stored
- `personal_categories`: per household, a number (1–10, used in button IDs as `own_<n>`), the name
  and its key, the group, when it was last used and timestamps. The number and the key are unique
  per household.
- `transactions.personal_category_id` and `merchant_categories.personal_category_id`, set to null
  when a name is removed.
- Record revisions keep the name's id, never the name.
- Two card purposes: `pick_group` and `drop_personal`.
- Erasure removes the names, and they cascade with the household.
- Logs carry `category.list_opened`, `category.picked` (with its stage: `list`, `own`, `typed` or
  `new`), `category.personal_created`, `category.group_set`, `category.group_expired`,
  `category.not_a_category` and `category.personal_dropped`, as events and counts only.
- Names are never logged and never shown to admins.

## Checks
- Unit tests (`tests/pilot/test_personal_categories.py`): the list's rows, a typed name and its
  fallback line, the group card for money out and in, Not a category, the 24-hour expiry, the
  stoplist and emoji, digits and links, chillu keys, the cap and its card, the tip, learning, a
  typed main category, a typed entry with an amount, the flag off, logs without names, local
  words and the session flag.
- PostgreSQL (`tests/money/test_personal_categories_postgres.py` and quick add in
  `tests/accounts/test_entries_postgres.py`): decisions and undo, a name removed before undo, the
  API's rename, regroup and remove, the unique and capped names, erasure, quick add keeping the
  payee's name, and an Ask change and its Undo (`tests/advisor/test_changes_postgres.py`).
- `0029` up, down and up again, and `alembic check` with no drift.
- Web (`src/lib/category-choice.test.ts`): the select's value, the correction it sends, its
  options, the row text, the rename rule and the API module.

## Open
- A native read of the new Hindi and Malayalam lines before the flag goes on.
- **Measurement around 16 December:** corrections under 5% of diary records over two weeks, and
  the list's answer rate above 47%.
