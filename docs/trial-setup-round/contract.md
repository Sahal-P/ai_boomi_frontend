# Trial set-up round — contract (24 December 2026)

The human asked for the next round of Jira tickets. No ad was running, so this round fixes what
December's ad ran into: SCRUM-89, 90 and 91.

Branch `feat/finboy-trial-setup` from `feat/finboy-safety-net` (`3e8a1a4`, not released yet), migration
`0032_trial_setup`, no new dependency.

## Why
Read-only counts from production and Razorpay on 24 December 2026, for households that joined since
3 December, when WhatsApp sign-ups began to need AutoPay before their free month:

| Step | Households |
| --- | --- |
| Sent Start My Free Trial | 87 |
| Opened Razorpay's window | 14 |
| Tried to pay | 4 |
| Finished | 3 |

- **The window starts with a form.** On the live account it demands a phone number and an email address,
  in English, before it shows any payment app. Ten people left there without choosing one. None tried
  again, and all were Malayalam speakers.
- **FinBoy couldn't see that.** It knew the window had opened, and nothing after.
- **It isn't Google Pay.** Razorpay's help page says its window can't use Google Pay for subscriptions in
  a phone's browser, but two of the three set-ups used it.
- **One provider down stopped the diary.** Voice notes went only to Sarvam and entries only to DeepSeek.
  When Sarvam failed, people were told "I couldn't hear that clearly", and the watch job counted that
  as an answer.
- **The list could fill in a week.** 198 of 300 places were taken, and December's ad brought 102
  households in five days.

## The human's choices
- **AutoPay stays first.** They were shown that 10 of November's 77 households, whose free month simply
  started, saved more than the five entries allowed now, and kept the rule.
- **1,000 places.**
- FinBoy gives Razorpay the household's WhatsApp number. This replaces the rule of 2 December, which did
  so only for households signed in on the website.
- OpenAI may take over voice notes and entries. This replaces "never retried with another provider".
- FinBoy keeps how far each household got.
- The wording, in all three languages.

## Finishing the set-up (SCRUM-89)
1. **The email question is still there.** This round first took it for a switch in Razorpay's dashboard
   (Accounts & Settings > Checkout Features > Collect email from customers). The owner found it already off.
   In test mode, which reports the same settings as the live account, a one-time payment then opens straight
   on Google Pay, while a subscription still asks for an email address. Hiding the field from our side
   (`hidden.email`) doesn't work either.
   - **What would work:** FinBoy filling in an address of its own, such as support@finboy.io. The window then
     opens on the payment apps, and Razorpay's emails about the household's payments go to FinBoy.
   - **The human's choice, 24 December 2026:** ask Razorpay's support to make the email optional for
     subscriptions first. FinBoy fills in nothing until the human says so.
2. **The number.** A pay link's holder gets the household's WhatsApp number with the checkout, and the page
   says so first. The link goes only to that household's own chat. It ends after seven days, with "sign out
   everywhere" and after STOP. The number is never in the page's own data or in a log.
3. **The page** is a yellow moment like the rest of `/pay` (`docs/design-system.md`), and says in the
   person's language what comes next: choose an app, approve ₹5, nothing more until the date. The button
   stays in reach at the bottom of the screen. Razorpay's window opens in Hindi for Hindi chats; it has
   no Malayalam.
4. **A closed window** brings one question, "What stopped you?", with four answers. If the payment had gone
   through after all, or does within two minutes, the page shows that instead.
5. **An app's own browser** often can't open a payment app. There the link stays in the address, so "Open
   in Chrome" works. Elsewhere it is removed as before.

With the number and an email address known, the window opens straight on Google Pay and PhonePe (seen in
Razorpay's test mode).

**The record.** `trial_setups` has one row per household:

| Column | Meaning |
| --- | --- |
| `created_at` | Start My Free Trial was first sent |
| `opened_at`, `browser` | the pay page was first opened; the kind of browser used last |
| `started_at` | Start was first tapped |
| `closed_at` | Razorpay's window was last closed unfinished |
| `failed_at`, `failure` | Razorpay last refused a payment: `cancelled`, `declined`, `timed_out`, `pin`, `funds` or `other` |
| `reason` | what stopped them: `app`, `amount`, `autopay` or `later` |
| `finished_at` | Razorpay confirmed the set-up |

`POST /billing/link/step` takes only these codes, and only for a window the page opened. Admin Growth shows
the totals. Counting starts with this release; the table above is the baseline.

## When a provider is down (SCRUM-90)
- `services/standby.py`: the first provider gets one try of 8 seconds (the slowest of 13 readings in
  December took 3.1). If it fails, OpenAI does the job, and for the next minute every message goes straight
  there. The website's voice input uses the same path.
- If nobody can hear a voice note, FinBoy says so and asks the person to type, instead of blaming the
  recording. The receipt says `speech_unavailable`.
- The watch job has a check each for voice notes and entries. One failure is a hiccup. After two in a row
  the owner is emailed: once when OpenAI has taken over, daily when nobody can do it, and once when the
  usual provider is back.
- **The backup is a stopgap.** In a live check with made-up voice notes it got 7 of 8 amounts right, and
  heard "साठ" (60) as "सात" (7). Sarvam was also better in the test of 14 December.
- Photos and Ask still depend on OpenAI alone. Ask has its own fallback.

## Places (SCRUM-91)
`SIGNUP_LIMIT=1000` in production. The owner is emailed at 50 places left and when the list is full. Admin
System shows how many are left.

## Data
- **Stored:** `trial_setups` and the three new `watch_checks` rows. Times and fixed codes; no User-Agent,
  amount, bank or UPI ID. A household's row goes with its account.
- **Logged:** `standby.first_failed`, `watch.changed` and `watch.emailed`, with the job's name only.
- **To Razorpay:** the household's WhatsApp number, when it taps Start.

## Not in this round
- Asking for AutoPay later than the third entry. The record will show whether the form or the rule was the
  problem.
- What an AI call costs (SCRUM-43, 39): an estimate from public prices is about ₹1 for a household like
  December's.
- SCRUM-24, 32, 33 and 35 are parked: what is left of them is for the website, where 5 of 196 households
  have ever signed in, or needs a decision nobody is asking for.
