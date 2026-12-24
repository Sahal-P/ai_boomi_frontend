# Safety-net round — contract (24 December 2026)

The human asked for the next round of Jira tickets. No ad was running, so this round fixes what would
hurt most once people arrive: SCRUM-86, 87 and 88, plus switching on SCRUM-23.

Branch `feat/finboy-safety-net` from `8ec0d04`, migration `0031_watch`, no new dependency.

## Why
- **Outages went unnoticed.** The WhatsApp token expired on 23 December 2026 at 12:07 IST. FinBoy
  could send nothing for 17 hours, and nothing told the owner. Health checks and logs looked fine.
- **Every backup sat on the server it protects**, for seven days.
- **"Cancel anytime" wasn't true in WhatsApp.** The three households that set AutoPay up there in
  December could only stop it on the website.
- **Malayalam speakers got written replies only**, though they sent 105 of the 133 voice notes from 7
  to 23 December.
- **SCRUM-17 and 30 are parked:** of 861 messages kept since 22 November, none is in Tamil, Kannada
  or Telugu script.

## The human's choices
- Nobody is told before their first AutoPay charge, and FinBoy doesn't bring up stopping by itself.
  The one exception is the line after STOP.
- kavitha is the Malayalam voice.
- Warnings and feedback reports go to one address, which stays out of the repository.
- The copy outside the server also holds the production settings, encrypted to the owner's key.
- The AutoPay wording, in all three languages.

## Warnings (SCRUM-86)
`python -m finboy.services.watch` runs every 10 minutes (`finboy-watch.timer`). Each check is one row in
`watch_checks`: a state, times and a count, nothing else.

| Check | A problem is |
| --- | --- |
| `replies` | two or more messages or evening sends in a row that got nowhere, or stuck for 10 minutes |
| `token` | Meta says the WhatsApp token ends in 14 days, in 3 days, or no longer works |
| `evening` | the 8 pm job hasn't run by 21:15 IST |
| `backup` | no copy has left the server for 26 hours |

- A question back, like "How much for tea?", is a reply. One lost message alone isn't a problem.
- A failure has no time limit: it lasts until something gets through, however quiet FinBoy is.
- The token is asked about every 6 hours, and at every run while something is wrong. When Meta can't
  answer, nothing changes.
- The evening job and the backup copy mark their own runs (`watch.beat`).
- What is switched off isn't watched, and starts afresh when it is switched on again.

**Emails** go to `WARNING_EMAIL`: a new problem at once, a lasting failure once a day, and its end once.
An expired token and the replies it stops are one email. An email Resend doesn't take is tried again
on the next run. If the database can't be reached, that is emailed once a day too, from a marker file
in `/var/lib/finboy`.

**Admin System** shows the same rows in a Health card, and says when the job itself hasn't looked for
half an hour.

**From outside:** `.github/workflows/uptime.yml` opens the website and the API every 30 minutes,
because a job on the server can't report that the server is down. GitHub emails whoever last changed
the schedule. It stops schedules in a public repository after 60 days without a push.

## A backup outside the server (SCRUM-88)
- `deploy/finboy-backup.sh` makes the nightly dump as before. Then it packs the dump with
  `production.env`, encrypts both to the owner's public key (`/etc/finboy/backup-cert.pem`) and hands
  the result to `finboy.services.backup_copy`. Without that key file, no copy is made.
- Copies sit in `finboy-backups/` in the private R2 bucket. A new one removes those older than seven
  days. If copying stops, the last ones stay, and the owner is warned after 26 hours.
- The uploader takes only an encrypted message, never a readable dump or settings file.
- The private key never reaches the server or R2. The owner makes it with
  `deploy/make-backup-key.sh` and checks a copy with `deploy/open-backup.sh`, which opens it in
  memory and compares its database with the one the server saved.

## Stopping AutoPay in WhatsApp (SCRUM-87)
- "stop autopay", "cancel premium", "cancel subscription" and their Hindi, Malayalam and romanised
  forms bring a card with the day Premium lasts to: Yes, stop it, or Keep it. Typed yes and no count.
- Yes cancels at Razorpay through `billing/mandates.turn_off`, as the website does. If Razorpay can't be
  reached, FinBoy says AutoPay is still on, and the card stays open.
- It works while the diary is paused. No trial line or reminder card follows the answer.
- Someone on AutoPay who sends STOP hears that it is still on. Replies are then off and no button
  works, so typing "stop autopay" stops it at once and is answered once.

## Voice and own categories (SCRUM-23, 16)
The voice is settings only: the three Malayalam lines in [voice](../voice.md), with kavitha. She read all 25 fixed Malayalam lines and eight amounts from ₹20
to ₹2,05,000; turned back into text, every one was right.

Own categories stay switched off until their Hindi and Malayalam lines have had a native read. This round
only rewords two of the Malayalam ones.

## Data
- **Stored:** `watch_checks`, `stop_autopay` cards (IDs and expiry), and the encrypted copies.
- **Logged:** `watch.changed`, `watch.emailed`, `watch.email_failed`, `backup.copied`,
  `backup.copy_failed` and `billing.autopay_stop`, with stages, outcomes and counts only.
- **Emailed:** counts, times and fixed words. Never a name, number, message, amount or token.

## Not in this round
- What an AI call costs (SCRUM-43, 39): 98 households made 566 AI calls and sent 178 voice notes in
  seven weeks. The providers' dashboards are enough until an ad runs.
- SCRUM-14, 18, 22 and 85 wait for an ad's traffic to be measured.
