# Period questions — contract (3 December 2026)

From main `91e1126` (release `d166690` in production) the human asked to fix, properly, what one
self-serve household's WhatsApp day showed. Branch `feat/finboy-period-questions`. There is no
migration, flag or dependency, and `pnpm eval:diary` gates the reader.

## Why
The household asked for its Friends & outings total four ways in one day:
- **"Outing last 7 day"** was saved as ₹7 spent, and the household undid it.
  - The model read it as a payment.
  - The code's fallback for short entries would have saved it too.
- **"Friends 22"** was saved with "Friends" as the payee.
- **"total Friend today"** went to Ask's model, which totalled that payee: ₹22, while the category
  came to ₹59 that day.
- **"Friends total expenses"**, sent at 01:42, was answered for that day only, which was still
  empty.
- **"Past weeks"** was answered for last calendar week, before the household joined.

## What changes
### Lengths of time are not amounts
- `services/ingestion/durations.py` reads lengths of time, such as:
  - "last 7 days", "3 months" and "7-day";
  - "पिछले 7 दिन", "15 दिनों" and "pichle 7 din";
  - "കഴിഞ്ഞ 7 ദിവസത്തെ" and "kazhinja 7 divasam".
- A count is a length of time up to 366 days, 104 weeks, 120 months or 30 years.
- Without a lead word ("last", "for", "पिछले", "കഴിഞ്ഞ"), an English singular unit needs a small
  count. So "maid 200 day" and "rent 500 month" keep their amounts.
- The diary reader blanks them before reading any amount, as it does dates. That covers:
  - the model's copied phrase;
  - the code's entry fallback;
  - the fast path;
  - lists.
- A message whose only number is a length of time is a question. Code reads it, without a model.

### A category word is not a payee
- A payee that is only a category's name, label or everyday word is dropped: "Friends", "food",
  "राशन", "ഭക്ഷണം", "chai". It says what the money was for, not who got it.
- Businesses that are also category words stay payees: Swiggy, Zomato, Uber, Ola, Amazon, Flipkart
  and Netflix.

### One category's total, answered by code
- **What the totals reader accepts.** `services/assistant/totals.py` takes one spending category in
  a whole message, singular or plural: "Friends total", "total Friend today", "how much did I spend
  on food", "खाने का कुल खर्च", "ഭക്ഷണം ആകെ എത്ര".
- **Without a total word.** These still ask for a total:
  - a category with today, this week, this month, last week, last month or a length of time
    ("outing last 7 days", "food this week");
  - a spending word with a length of time, for all spending ("pichle 7 din ka kharch").
- **What stays with the advisor:**
  - a payee or business;
  - two categories;
  - money coming in;
  - a category's budget;
  - a category alone, which may be an entry missing its amount;
  - a month name alone, since "जनवरी का खर्च" in December may mean the coming January.
- **The answer.** With no period: the category today, this week and this month. With one: its
  amount and entries in that period. The figures come from the engine, as in Reports.
- **Where.** WhatsApp and the advisor answer it this way. The older rules-based Ask keeps its own
  category answer, which lists the payments.

### Periods
- "past week" is the 7 days up to today; "last week" stays Monday to Sunday.
- "last 2 weeks", "पिछले 2 हफ्ते" and "കഴിഞ്ഞ 2 ആഴ്ച" end today.
- A possessive, as in "today's total", reads as its period.

### A due with two dates asks
- The release gate's DeepSeek run found "pay 400 on 5 jan or 10 jan" saved for 5 Jan about half
  the time, on the live release as well. The reader trusted the date phrase the model copied.
- The reader now reads the whole message first. When it names two different dates, the due asks
  which one, whatever date the model copied. A list of dues keeps each item's own date.

### Ask's model
- **Periods.** Its period gains `last_n_days` (2 to 366), and code works out the dates.
- **Payees.** `find_payments` reads a payee that names a category as that category, and says so.
- **Instructions:**
  - no period means this month;
  - "past week" and "last 7 days" end today, and "past weeks" with no number is 28 days;
  - `last_week` is the calendar week;
  - a category word is a category.

## What this supersedes
- **"A category or payee goes to the advisor"** (`docs/totals-round/contract.md`), only for one
  spending category: code answers its total. Payees still go to the advisor.

## Stored and logged
Nothing new is stored. Logs are unchanged: events and counts, never text, payees or amounts.

## Checks
- **Unit tests:**
  - lengths of time: `tests/ingestion/test_durations.py`;
  - the reader, including a due with two dates: `tests/pilot/test_statement.py`;
  - totals, with the household's questions replayed: `tests/assistant/test_totals.py` and
    `tests/pilot/test_totals.py`;
  - Ask's tools: `tests/advisor/test_tools.py`.
- **`pnpm eval:diary`** gains 11 cases:
  - six questions with a length of time, in English, Hindi, Hinglish and Malayalam;
  - four entries beside a length of time;
  - "Friends 22".
- **`pnpm eval:triage --check`** still finds no case answered by a rule before d1-ultra.

## Open
- A native read of the new Hindi and Malayalam category total lines.
