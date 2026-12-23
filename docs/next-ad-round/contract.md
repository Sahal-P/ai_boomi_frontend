# Next-ad round — contract (23 December 2026)

The human asked to check the pending Jira tickets, choose the major ones, plan them and build them.
On 23 December FinBoy was quiet: 3 households had written in the last 7 days, and of the 117 that
had joined since 7 December, 46 had saved nothing and 45 one entry. So this round fixes what the
next ad's households will run into, releases finished work and keeps the logs to measure that ad.

It is built on main `6c3f984` plus `feat/finboy-own-categories`
([contract](../personal-categories/contract.md)), whose migration becomes
`0029_personal_categories`. One commit per ticket, on `feat/finboy-next-ad`.

## The human's choices
- "excel" on WhatsApp sends the file into the chat, not a link.
- The wording below, in all three languages.

## Cash in hand (SCRUM-84)
- "I have ₹500 in hand", "मेरे पास ₹500 हैं", "എന്റെ കയ്യിൽ ₹500 ഉണ്ട്" and their romanised forms
  are never saved. The reply says so and gives two examples.
- **By code** (`services/whatsapp/holding.py`): only a message that says nothing else. Any other
  word leaves it to the reader, so "got 500 in hand" is still income, and money that left the hand
  (കയ്യിൽ നിന്ന്) is still spending.
- **Money that moved** is read by code too, when the message says nothing else: "got 500 in hand" and
  "gave 500 in hand" save as cash. At the release check production's reader took them for money
  already there.
- **By the model:** a `holding` type for other wordings. A thing with its price ("purse 500") is
  spending.
- d1-ultra's fast path and the short-entry rule leave a message that mentions money in hand to the
  model.
- The website's quick add treats it as not understood.
- Log: `diary.not_saved` with the stage `holding`.

## The amount question (SCRUM-14, 55, 56)
- It names the item: "How much for tea? Send just the number, like 20." The item is the due's or
  payee's own words, else the message's everyday word, else the category.
- Anything with a digit, or that the kept messages would mask, gets "How many rupees?" instead.
- An amount or item that never came is logged as `diary.amount_abandoned`: `replaced` by another
  message, or `expired`. The recovery rate is `diary.amount_recovered` against both.
- **The wait stays ten minutes.** The ticket suggested thirty. Of 11 questions between 2 and
  23 December, 5 were answered within ten minutes and none between ten and thirty.

## Time by part (SCRUM-22)
- `whatsapp.processed` gains `stages`, in milliseconds: `wait` (the household's earlier messages),
  `download`, `speech`, `read`, `save`, `answer`, `reply` and `spoken`.
- The written reply goes first, so its time is `duration_ms` less `spoken`.
- Between the switch to Sarvam and 23 December, voice replies took a median of 3.5 s and 88% came
  within 8 s, but that is 8 notes.

## Excel and CSV (SCRUM-32, 79, 80, 81)
- `GET /api/v1/exports?format=xlsx|csv` takes the filters of `/transactions/page`, without paging.
  - Columns: Date, Details, Category, Money in, Money out, Added from, Status. Oldest first.
  - Status is Counted, To review or Own transfer. Rejected and merged records are left out unless
    that status is asked for.
  - Dates and amounts are real values. An own category shows with its group, "kuri (Investments)".
  - A name can't run as a formula: Excel cells are text, and a risky CSV cell starts with `'`.
  - At most 10,000 records (`export_too_large`, 413). `no-store`, never stored; logs hold counts.
- **Website:** Download beside Refresh on Transactions, for what the filters show.
- **WhatsApp:** a whole message such as "excel", "send november excel" or "എക്സൽ അയക്കൂ".
  - This month unless it names a month, a year, "last 3 months" or everything. In a month with no
    entries yet, a plain "excel" sends last month's.
  - Free for every household, before the trial gate too, and an entry waiting for its amount keeps
    waiting.
  - The file is uploaded to Meta to send it, and Meta keeps uploads for up to 30 days. The kept
    conversation holds the caption, never the file.
- "ഈ മാസത്തെ" and "കഴിഞ്ഞ മാസത്തെ" (this and last month's), and the same for years, now count as
  periods in Ask too.

## Logs (SCRUM-41)
- `finboy-logs.timer` runs daily at 00:20 UTC. It copies each finished day's structured events from
  the journal to `/var/log/finboy/<day>.jsonl.gz`, readable by root only, and removes files after
  90 days.
- The journal keeps 7 days. Its settings are shared with other applications, so they don't change.
- The events are the ones already logged: codes, counts and times, never message content.

## Malayalam voice replies (SCRUM-23)
- The human picks one of the four voices, and it goes on with the release:
  [voice](../voice.md#sarvam-ai-malayalam-voice-round-28-october-2026).

## Wording
| When | English | Hindi | Malayalam |
|---|---|---|---|
| Amount missing | How much for {item}? Send just the number, like 20. | ‘{item}’ की रकम कितनी है? सिर्फ़ रकम भेजिए, जैसे 20। | ‘{item}’ എത്ര രൂപയാണ്? തുക മാത്രം അയയ്ക്കൂ, ഉദാഹരണത്തിന് 20. |
| Cash in hand | I haven't saved that ₹500. FinBoy notes money you get and spend, not what's in hand. Like: *got 500* or *tea 20* | मैंने ये ₹500 नहीं जोड़े। FinBoy मिला और खर्च हुआ पैसा लिखता है, हाथ में कितना है यह नहीं। जैसे: *500 मिले* या *चाय 20* | ആ ₹500 ഞാൻ ചേർത്തിട്ടില്ല. കിട്ടിയതും ചെലവായതുമാണ് FinBoy എഴുതുന്നത്, കയ്യിലുള്ളത് അല്ല. ഉദാ: *500 കിട്ടി* അല്ലെങ്കിൽ *ചായ 20* |
| Excel file | 📄 Your entries for December 2026: 24 records. | 📄 दिसंबर 2026 की आपकी एंट्री: 24 रिकॉर्ड। | 📄 2026 ഡിസംബറിലെ നിങ്ങളുടെ എൻട്രികൾ: 24 എണ്ണം. |
| Nothing to export | No entries for December 2026 yet. Send one, like: *tea 20* | दिसंबर 2026 में अभी कोई एंट्री नहीं है। भेजिए, जैसे: *चाय 20* | 2026 ഡിസംബറിൽ എൻട്രികളൊന്നുമില്ല. ഒന്ന് അയയ്ക്കൂ, ഉദാ: *ചായ 20* |

## What this supersedes
- "The assistant can't make files" and SCRUM-30's fixed answer for Excel.
- "Any other message forgets the entry" (docs/whatsapp.md, "Missing amounts"), for an Excel request.

## Measured, not built
- **SCRUM-20, the win-back:** of 49 households that had never saved an entry, 5 wrote back and 4
  saved one within a week. None of the 111 messaged started a trial.
- **SCRUM-63, the evening check-in:** 34 went out from 4 to 23 December and 13 got a reply within
  6 hours. Of the 118 households that joined 2–16 December, 99 were never offered it: 47 had saved
  nothing, and for 52 Start My Free Trial took its place until 13 December. Measure again a week
  after the next ad.
- **SCRUM-16's target is met:** 10 of 225 records since 2 December (4.4%) had their category
  changed, against a target of under 5%.

## Checks
- `pnpm eval:diary` holds 24 new cases, typed and as speech-to-text writes them, among them real
  income and spending that mention a hand, purse or bag.
- Unit: `test_holding.py`, `test_amount_question.py`, `test_export.py` (pilot and ux),
  `test_stages.py`, `test_log_archive.py`, `exports.test.ts`.
- PostgreSQL: the export against the page's own list, other households, own names, a kept caption.
- Playwright: both formats and a failed download, at desktop, 390 px and 320 px.
