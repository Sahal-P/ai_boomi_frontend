# Day-two round — contract (24 December 2026)

The human asked for the next round of Jira tickets. The top open one is SCRUM-85: households stop
after their first entry. This round changes a new household's first day on WhatsApp and adds three
things people asked for in the chat: SCRUM-29, 33 and 34.

It builds on `feat/finboy-next-ad` (`9ee01a2`, not released yet). Branch `feat/finboy-day-two`,
migration `0030_first_evening`, no new dependency.

## Why
Read-only counts on production, 23 December 2026, by message, so a list is one entry:

| Households that saved a first entry | Joined 16 Nov – 1 Dec | Joined 12 – 16 Dec |
| --- | --- | --- |
| Trial card | None | Right after the first entry |
| Saved another within a day | 24 of 47 (51%) | 17 of 71 (24%) |

- The drop holds for Malayalam (46% to 19%), English (57% to 35%) and typed entries (54% to 24%).
  The ads were different too, so the card may be only part of the reason.
- 8 households reached the limit of two free entries, and 1 started a trial. The pause also stopped
  their 8 pm check-in.
- 17 tapped Amount after their first entry, and 12 of them wrote nothing in the next ten minutes.
- 13 first entries were ₹20 for food, like FinBoy's own "chai 20". Only 2 of those went on.
- 31 of the 102 saved nothing, and 18 of them sent just one message.
- None of the 3 households that started a trial has written since 13 December.

## The human's choices
- **The trial card** comes after the third entry, and entries pause after five.
- **One message at 8 pm** on the first evening, to everyone new, without being asked.
- **"Clear today"** may take a day's entries out after one tap (SCRUM-34 needed this agreement).
- The wording, in all three languages. One example differs from what was approved: "बस 30" also means
  "just 30" in Hindi, and after the Amount button it would have changed the first entry's amount. So
  the Hindi example is "ऑटो 30".

## The first day
1. **Welcome:** it asks what the household last spent on, with "chai 20" as the example.
2. **First entry:** its card asks what else they spent today. "Add one more" takes Category's place on
   that card only, and says how to send one. The card stays open, so Undo and Amount still work. No
   trial card and no check-in offer follow it.
3. **Amount:** the question names the saved amount and says to send the next spend if it is right. A
   new spend sent as the answer is its own entry.
4. **Third entry:** Start My Free Trial follows it, once. An entry corrected or put back isn't a new
   one. With fewer free entries than that, the last free one brings it.
5. **8 pm:** the first-evening message, below.
6. **Sixth entry:** it waits for the trial, as the third did before.

**Settings:** `WHATSAPP_TRIAL_CARD_AFTER` (default 3) and `WHATSAPP_TRIAL_FREE_ENTRIES` (default 5, was
2). Setting them to 1 and 2 restores the earlier timing without a release. Households paused after two
entries can write three more, and any that had switched the 8 pm check-in on get it again.

## The first evening
- **Who:** a household that joined by itself in the last 48 hours, wrote in the last 23½, and has
  been quiet for an hour.
- **Never:** after STOP, once it has seen or answered an offer, while the check-in is on, while its
  entries wait for the trial, or on a day FinBoy already sent it something unasked.
- **What:** "Today so far: ₹50 on 2 things. Anything else today?", or "What did you spend on today?"
  when nothing is saved. Buttons: Add now, Ask me daily (the usual check-in) and No, thanks.
- **Once ever.** The row in `whatsapp_evening_sends`, kind `first`, is written before the send, and
  `evening_offered_at` is set with it. A failed send leaves the offer's card for a later entry.
- **When:** the evening job at 20:00 and 20:30 IST. A new run at 19:00 is only for households that
  joined too late the evening before, whose 24 hours end before 20:00.
- **The offer's card** holds back for those 48 hours, and never follows a first entry.
- **Switch:** `EVENING_FIRST_ENABLED`, off by default. It also needs `EVENING_CHECKIN_ENABLED`.
- The privacy policy now names this one message.

## Short replies (SCRUM-29)
- "ok", "thanks", 👍, "yes" and "hi" (Hindi and Malayalam too) from a household with entries get one
  line asking for the next spend. "How does this work?" gets the how-to. There is no model call.
- When the last thing FinBoy said, in the past half hour, was Ask asking something, "yes" and "ok"
  still go to Ask.
- **FinBoy's own questions.** "Yes" or "no" typed to "Shall I remind you at 8 pm?", an evening message
  or "Remove today's 5 entries?" counts as its button, when that was the last thing FinBoy sent.
  "Nothing" and "ഒന്നുമില്ല" count as no. Before this round a typed yes went to Ask and switched
  nothing on.
- Log: `diary.short_reply`, with the stage `ok` or `hello`; `whatsapp.question_answered`, with the
  question's kind and yes or no.

## A list by date (SCRUM-33)
- "list", "list yesterday", "list this week", "ഇന്നത്തെ ലിസ്റ്റ്" and "कल की लिस्ट" show the entries in the
  chat, newest day first, with each day's total. "list" alone is this month, or last month while this
  one is empty.
- It uses the Transactions page's filters and the money engine's rule for totals. An entry waiting for
  a check is marked ⚠️ and not counted.
- At most 20 entries, then "…and 12 more. Send *excel* for all of them", with the same days.
- It is free for every household, like "excel", before the trial too.
- "excel" and "list" share `services/whatsapp/asking.py`. "excel" now also reads "ഇന്നത്തെ" and "कल".
- **Not built:** the website's By-day view. The ticket stays open for it.

## Clear today (SCRUM-34)
- "clear today", "delete today's entries", "आज की एंट्री हटाओ" or "ഇന്നത്തെ എൻട്രികൾ മാറ്റൂ" asks first: how
  many entries and how much money, with Remove all and Keep them.
- **Nothing is deleted.** Each entry is rejected through a versioned decision, recorded in
  `review_decisions`, and stops counting.
- **One tap puts them back** for a day, each as it was: one that waited for a check waits again.
- **Only today's entries** that were typed, said or photographed. One that an import also holds stays.
- If those entries changed after the card was sent, FinBoy removes nothing and says so.
- Undone entries still count as free entries.
- **Not built:** "start fresh from today", because it isn't clear what people meant by it.

## Measuring it
- **Admin Growth** has a new tile, "Saved a second entry": of the first savers whose first 24 hours are
  over, how many saved another in that time. It leaves out entries undone since, so December's figure
  by this rule is 14 of 67 (21%), and November's 23 of 44 (52%).
- **A week after the next ad,** compare that tile with 21%, trial starts with December's 3 of 71, and
  count replies to `whatsapp_evening_sends` rows of kind `first`.
- Everything goes out together, so the numbers show whether the new first day works, not which part
  did it.

## What this supersedes
- **First-day round:** "Start My Free Trial after the first entry", the check-in's offer after it, and
  two free entries.
- **Evening round:** "opt-in" and "the offer follows the next saved entry", only for the one message on
  the first evening and the days before it.
- **Ad journey round:** the welcome's "Try it now" and the first card's "this month" and budget hints.
- **`docs/whatsapp.md`:** "ok" and "hi" from a household with entries reached Ask.

## Stored and logged
- **Stored:** the first evening's send row (date, kind, delivery state), and `first_evening` and
  `clear_day` cards (IDs, a keyed fingerprint, expiry). No text or amounts.
- **Logged:** `whatsapp.evening` with the stage `first`, `diary.short_reply`,
  `whatsapp.question_answered`, `records.listed` and `records.cleared`, with stages, outcomes and
  counts only.

## Also fixed
- Six browser tests that failed on main too. One was a real bug: admin Growth scrolled sideways on
  phones.

## Open
- A native read of the Hindi and Malayalam lines, including the short ones that weren't in the approved
  table: "Put them back", "Your entries changed", "No entries then" and "Not counted yet".
