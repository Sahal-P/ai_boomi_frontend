# First-day round — contract (13 December 2026)

From release `f178f4d` the human asked to fix what the 11–13 December ad cohort showed, properly
and without breaking anything. Branch `feat/finboy-first-day`; backend only, with no migration,
flag or dependency.

## Why

A click-to-WhatsApp ad brought 97 new households in two and a half days; 71 of them write in
Malayalam. Read-only checks of production found:
- **No source.** None came through FinBoy's pages, so no ref came with them, and the admin's
  "Where sign-ups came from" listed every one as a direct sign-up.
- **The evening check-in never reached them.** A household waiting to start its trial never
  heard the check-in offer: Start My Free Trial took its slot, and the offer was kept for after
  the trial. 3 of the 97 were offered it; 69 of 82 never made a second entry.
- **Malayalam voice notes came back in Tamil script.** `gpt-transcribe` wrote three voice notes
  in Tamil script, which the reader can't read ("How many rupees?" to "chai 25, snack 30, juice
  50"). One was also reported as Hindi, so a Malayalam speaker got a Hindi reply.
- **Openers got a generic answer.** "ok", "ready", "FinBoy" and "how does this work, explain in
  Malayalam" went to the advisor, which asked "What would you like help with?", often in English.
- **Free entries counted records, not messages.** Two households wrote one two-item message and
  were refused their second free entry.
- **A message was lost.** One household sent two entries nine seconds apart. The second ran
  while the model was still reading the first. It hit the 3-second database statement limit,
  failed, and the household got no reply.

## What changes

### One message at a time per household
- Each WhatsApp message waits until that household's earlier messages are answered, in the order
  they arrived (`services/whatsapp/turns.py`). Other households never wait.
- A message waits at most 120 seconds, then goes ahead anyway. That is far beyond the slowest
  reply.
- A household queues at most four messages: the one being answered and three waiting. A waiting
  message holds a worker thread shared with the web API, so a burst beyond that, like dozens
  forwarded at once, goes ahead as messages did before.
- While it waits, a message holds no database connection.
- The API runs one worker process, so the queue is in memory.
- A failure is logged with its exception type, never its message.
- A message that failed before any reply went out gets "That didn't work right now. Please send
  it again in a little while." in the household's language. Nothing is sent when a reply already
  went out, so a saved entry is never sent twice.

### Voice notes in a script FinBoy can't read
- `gpt-transcribe`'s single reported language counts only when the transcript is written in its
  script, as Sarvam's and Groq's already did. A Tamil-script transcript reported as Hindi names
  no language, so it gets no Hindi reply.
- When no language was chosen and a transcript comes back in a script FinBoy doesn't read, it is
  heard once more in the nearest supported language:
  - Tamil, Telugu or Kannada script → Malayalam;
  - Bengali, Gurmukhi, Gujarati, Odia or Arabic script → Hindi.

  The second transcript is kept only when it is in a script FinBoy reads; otherwise the first
  stays. A failed second pass keeps the first. This applies to OpenAI and Sarvam.
- When speech-to-text names no single language but the transcript is written only in Malayalam,
  the reply is in Malayalam, as for typed Malayalam. Devanagari isn't trusted this way: a
  Malayalam speaker must never get a Hindi reply from a misread script.
- Logs carry `speech.script_retry` with an outcome only, never the words.

### The evening check-in reaches households waiting for their trial
- After a waiting household's first saved entry, Start My Free Trial still comes first, in the
  reply's offer slot. The check-in's offer follows in the follow-up slot.
- A household is not offered the check-in, and the 8 pm job sends it no check-in, while its
  entries wait for the trial. That covers a waiting household that used its free entries, and
  one whose trial ended without a plan. It resumes when the trial starts.
- Everything else about the check-in is unchanged (`docs/evening-round/contract.md`).

### Openers get a how-to
A household with no entries yet hears a two-line how-to in its language when a whole typed or
spoken message is one of these, with no model call:
- an acknowledgement, a greeting or thanks;
- FinBoy's name, or "ChatGPT";
- "help", or emoji alone;
- a question about how FinBoy works.

The how-to: send what you spend, like *chai 20*, or say it in a voice note; send *today* for
today's total. Money questions ("how can I save 5000 a month?") and anything else still reach
the advisor. Once a household has an entry, openers read as before.

### A language asked for in words
"Malayalathil para", "malayalam mathi", "in English", "english please", "हिंदी में बोलो" and the
like choose that reply language, as `ml`, `english` and `हिंदी` already did.

### Free entries count messages
Each WhatsApp diary message that saved something counts as one free entry, however many items it
listed. Any other record counts on its own, and undone entries still count.

### Where a household came from: click-to-WhatsApp ads
- When Meta says a new household's first message came from a click-to-WhatsApp ad (the
  message's `referral`), a sign-up visit is recorded:
  - source `meta`, medium `whatsapp_ad` (or `whatsapp_post` for a boosted post);
  - the ad's ID as the campaign, and the app it ran in (Instagram, Facebook or other);
  - page `/whatsapp-ad`, and the message's time as open, tap and sign-up.
- Admin shows it as "meta · whatsapp_ad · <ad ID>".
- Only the ad's ID, kind and app are read. The click ID (`ctwa_clid`), the ad's words and its
  media are never kept or logged, as the ad journey contract requires.
- A referral FinBoy can't read never costs the message. The visit is written in its own
  savepoint, so a failure only loses the attribution.

## What this supersedes
- **The evening round's offer:** "Start My Free Trial uses the slot the evening check-in's offer
  takes after the trial starts" (`docs/whatsapp.md`), only for a waiting household that still has
  free entries.
- **The free-entries rule** "every record counts", only as above: a message counts once.

## Stored and logged
- **Stored:** a click-to-WhatsApp sign-up's visit row, as above; nothing else new.
- **Logged:** `whatsapp.turn_waited`, `speech.script_retry`, `diary.how_to`,
  `whatsapp.apology_failed` and `signup.ad_visit_failed`, with outcomes and stages only; and
  `error_type` on `whatsapp.processing_failed`.

## Checks
- **Unit tests:**
  - `tests/whatsapp/test_turns.py` and `tests/whatsapp/test_processor.py`: the queue, and
    "please send it again";
  - `tests/speech/test_speech.py` and `tests/speech/test_sarvam.py`: the script check and the
    second pass;
  - `tests/whatsapp/test_openers.py`: openers, languages in words and the ad referral;
  - `tests/pilot/test_first_day.py` and `tests/pilot/test_evening.py`: the how-to, the reply
    language and the offer's slot.
- **Integration**, against a disposable database: `tests/accounts/test_first_day_postgres.py`:
  - two messages sent together are both answered, in order;
  - the trial, then the check-in, after the first free entry;
  - a two-item list is one free entry;
  - the ad visit;
  - a language asked for in words.
- `pnpm eval:diary --check`, `pnpm eval:triage --check` and `pnpm eval:advisor --check`; the
  reader is unchanged.

## Open
- A native read of the new Hindi and Malayalam how-to lines.
- Whether the ad was set up as click-to-WhatsApp. Messages from it carry a referral only if so;
  otherwise its households stay direct sign-ups.
- Win-back messages for the households whose AutoPay link expired or who hit the free-entry
  limit need the human's approval of the wording first.
