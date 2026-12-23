# Totals, lists and the day line — contract (1 December 2026)

On 1 December 2026 the human approved a plan for five Jira items. This round, Round A, takes these:
- **SCRUM-36:** raise the sign-up cap. This was an ops step, done that day.
- **SCRUM-28:** answer "total" and "balance" from the money engine.
- **SCRUM-13:** save lists of items.
- **SCRUM-64:** the day line, part of SCRUM-19.

The evening check-in (SCRUM-18) and the Sunday summary (SCRUM-65) are Round B. They wait for Meta to
approve their templates.

All of Round A is in `apps/api`, cut from production release `ef0ad5a`. There is no migration, no
flag and no new dependency. Nothing new is stored. Logs carry outcomes and counts, never message
text, payees or amounts.

## Why
These come from the 29 November production analysis.
- **Places were running out.**
  - 79 of the 100 self-serve places were taken, and 4 more people had signed up but not agreed.
  - One ad day had brought 56 households.
- **"What's my total" was the most-asked question.**
  - It came in words like total, ആകെ തുക, ഇതുവരെ എത്ര, ടോട്ടൽ, ബാക്കി and balance.
  - It went to the advisor model, and 30% of those answers had no ₹ figure.
- **Lists were lost.**
  - A probe on 1 December ran made-up lists through production's own parser (DeepSeek
    `deepseek-flash`).
  - Comma, "and", newline and Hindi lists now save correctly. Three cases still failed:
    - **"മീൻ 400ഉം പച്ചക്കറി 150ഉം":** both amounts failed grounding, because a letter follows the
      digits, so nothing was saved.
    - **"2 chai 40":** the model copied "40" for two items, so two ₹40 records were saved.
    - **"veg 100+200, fish 300":** one ₹300 record was saved, and the fish was lost.
- **Households stopped after day 1.** 57% saved a record on day 1, and only 18% came back on a later
  day. The saved card was all they got back.

## What changes

### The sign-up cap (SCRUM-36)
- `SIGNUP_LIMIT=300` was added to `/etc/finboy/production.env` on 1 December 2026. The line wasn't
  set before, so 100 was the code default.
- Only `finboy.service` was restarted. `accounts.cli counts` then showed limit 300.

### Totals and balance (SCRUM-28)
- **The reader.** `services/assistant/totals.py` reads a whole message in English, Hindi, Hinglish,
  Malayalam or Manglish.
  - It counts only when each word is one of:
    - a total phrase: total, कुल, कितना खर्च हुआ, ആകെ, ഇതുവരെ എത്ര, ടോട്ടൽ, എത്ര ചെലവായി and
      others;
    - a balance phrase: balance, बाकी, ബാക്കി and others;
    - a period;
    - a filler word, such as my, so far, बताओ or പറയൂ.
  - These stay where they were:
    - an amount ("total 500" is a diary entry);
    - a category or payee ("how much on food", "swiggy total"), which goes to the advisor. Since
      3 December 2026, code answers one spending category's total; payees still go to the advisor
      (`docs/period-questions/contract.md`);
    - a future or unclear period.
- **The answer.**
  - **No period:** spent today, this week (Monday to today) and this month, money in this month,
    and the top 3 categories this month, without savings.
  - **A period** ("last week", "October"): that period's figures.
  - **Balance:**
    - when an overall budget is set, what is left of it;
    - otherwise, money in minus spending, labelled as coming from FinBoy's records, not the bank
      balance;
    - with no money in recorded, it asks for income.
- **On WhatsApp.**
  - `cfo.asked` answers before the diary reader, with no model call. It is free, like the other
    check-ups.
  - A total for exactly today, this week or this month gets that check-up's own reply.
- **In Ask.**
  - The advisor answers totals with no model call. It reads through its own toolbox
    (`money_summary`, `month_plan`), so production and `pnpm eval:advisor`'s synthetic household
    read the same way.
  - The turn is kept in the chat like any other, and the log outcome is `totals`.
  - The rules answer (`answer_question`) answers them first too.

### Lists of items (SCRUM-13)
- **The split.** `statement.list_items` splits a message where it breaks:
  - a new line, or ";";
  - a comma that isn't inside an amount ("1,200" stays whole);
  - and, &, और, aur, പിന്നെ or pinne;
  - ഉം right after an amount.
- **When the split counts.**
  - Each part must hold exactly one amount and some words, and the message must be spent or received
    money: never a due or a bank SMS.
  - A part without its own amount, or with two ("2 chai 40"), leaves the message to the model's
    reading.
- **The items.**
  - The code's amounts win, so "veg 100+200, fish 300" is ₹300 and ₹300.
  - Each item's kind, name, category and day come from the model's item whose amount phrase is in
    that part. Without one, the category is `categories.named` or "other".
- **The model's own reading.**
  - An amount phrase may be followed by ഉം.
  - One amount the model copied for two items counts as many times as the message says it, so
    "2 chai 40" is one tea.
- **The prompt** shows the list shapes and says that each amount belongs to one payment.

### The day line (SCRUM-64)
- The reply that brings the household's records made today to three gets one more line:
  "📊 Today so far: ₹X on N things. Most on Food & dining: ₹Y." It is in the household's language.
- Records made today count in any status, so the count only grows: Undo and saving again can't
  show the line twice.
- It must fit the 1,024 characters a card with buttons holds.

## What this supersedes
- **"Questions go to the advisor"** (the advisor round), only for whole-message total and balance
  questions: code answers them from the engine, as it already declines security picks.
- **"With several items, each amount must be said for that item"** (the money manager round), only
  where the code splits a list: the code's amounts win.

## Checks
- `pnpm check` and `pnpm build`.
- `pnpm test:integration` against `finboy_signup`.
- `pnpm eval:advisor --check`. The 9 new total and balance cases, and the existing total case, pass
  through the real advisor loop with no model, in 29–57 ms each.
- `pnpm eval:diary --check`: 97/97. It has 16 new list cases in English, Hindi, Hinglish and
  Malayalam, with a quantity, a sum, thousands and "and" inside an item.
- The live `eval:diary` gate (95% exact, 0 wrong) runs with production's parser on the new release
  before the switch.
- `eval:triage`:
  - three gate cases were check-ups in other words that the new rule now answers, so they became
    other phrasings of the same check-ups;
  - the live d1-ultra gate isn't rerun, because `TRIAGE_ENABLED` is off in production.

## Open
- A native speaker reads the new Hindi and Malayalam lines:
  - `hindi.py` and `malayalam.py`: `totals`, `span_totals`, `balance` and `day_line`;
  - the Ask templates and labels.
- Round B: the evening check-in, the Sunday summary and their measurement (SCRUM-18, 60–63, 65).
