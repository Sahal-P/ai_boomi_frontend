# Home Fund round — contract (25 December 2026)

The human asked for the Home Fund as a full feature: SCRUM-92 and 11 of its 12 tickets. Someone who
sends money home (the **payer**) and the person at home who spends it (the **home**) share one balance.
The payer adds what they sent, the home logs its spending in its own WhatsApp chat, and both see what's
left.

Branch `feat/finboy-home-fund` from `e2b100b`, loopback 8061/3061, disposable `finboy_advisor` and
`finboy_billing`, migration `0033_home_fund`, no new dependency. Two switches, both off:
`HOME_FUND_ENABLED` lets people start and join funds, and `HOME_FUND_OFFERED` lets FinBoy mention it.
Project wallets (SCRUM-102) are the next round.

## The human's choices
- The payer pays ₹299 a month or ₹2,999 a year, with Premium for both people. The home never pays and
  never sees a price.
- "personal" means an entry wasn't paid from the fund: the balance stays the same and the payer never
  sees it.
- The payer sees category totals unless the home turns them off, and single entries only if the home
  shares them.
- One payer and one home per fund, and one fund per person, in this round.
- The start card comes after the home's third entry. After five entries and the first weekly summary the
  payer's side waits for AutoPay, then has 30 days free, once per payer.
- "Running low" is a fifth of the last money added, at most ₹10,000, unless the payer sets a limit.
- An invited person can join when FinBoy's places are full.
- The wording, in all three languages.

## What it replaces
Only for people in a fund, and only as described here:
- "Money sent home counts as spending";
- "no unasked message except the check-ins a household switched on": the payer also gets a running-low
  message and a weekly summary, both of which they can switch off;
- one household, one plan: the home's Premium comes from the payer's plan;
- one open Razorpay enrollment per household: there may be one for Premium and one for the Home Fund
  while someone moves over.

## Records
| Table | What it holds |
| --- | --- |
| `funds` | How it began, the payer's limit and message settings, whether it is included free, closed when and by whom |
| `fund_members` | Who is in it, as payer or home, the name the other person sees, and what the home shares |
| `fund_invites` | One-time invitations: role, language, a keyed digest of the code, expiry, used or cancelled |
| `fund_topups` | Money sent: rupees, day, who added it, the foreign amount as a note, and each person's own entry for the same money |
| `transactions.fund_id` | The fund an entry was paid from. Empty is private, or no fund |

- Money sent is never an entry, so it can't be counted as spending. What's left is money added minus the
  home's confirmed spending in the fund, worked out from the records each time (`services/funds/totals.py`).
  It carries over from month to month and may go below zero.
- The database allows one open fund per person, and one payer and one home per fund. Two people who use
  one invitation at the same moment can't both join.
- New typed, spoken, photo and website entries of the home join the fund in one place
  (`whatsapp/capture.py`, `funds/entries.py`). Statement and email imports stay out.
- When both people log the same rupees within three days, the second waits for "is this the same money?"
  and counts nowhere until they answer.
- A person's own entry for money already added, from a screenshot or a statement, becomes a transfer: it
  counts neither as the payer's spending nor as the home's income. Only entries filed as family money,
  transfer, other or other income are matched, so a shop payment of the same amount never is.
- FinBoy records what was sent and spent. It never holds or moves money, and never turns foreign money
  into rupees.

## Who sees what
`services/funds/views.py` decides it once. The chat, the website, the file, the messages FinBoy sends and
Ask all read from it.

| What | The payer |
| --- | --- |
| Added, spent and left | Always |
| Totals by category | Unless the home turned them off |
| Single entries: day, payee, category, amount | Only if the home shares them |
| Private entries, undone ones, ones waiting for a check | Never |
| Messages, voice notes and photos | Never |

- **Whole months.** Until the home shares its entries, the payer's totals cover whole months, whatever period
  the page, the file or Ask is asked for: one day's total is often one purchase. The balance and the weekly
  summary are the only finer figures.
- A shared entry has no ID, so the payer has nothing to ask another route for. A refund never borrows the
  category of a private purchase.
- Ask never singles out an amount, hints that something is hidden or guesses what a payment was.
- The home sees all of its own fund, what the payer added, and nothing about paying: its view has no plan.
- While the payer's side is paused the payer sees only the money they added.
- Either person can leave at any time, which closes the fund for both. Nobody sees anything of the
  other's from that moment, and the home keeps its diary. Whoever didn't end it is told once, under their next
  reply (`fund_members.ended_told_at`); a payer also hears that its AutoPay is off.
- Erasing the home's account removes the money added to its fund. Erasing the payer's leaves the home's
  diary alone.

## The chat
Only for people in a fund, apart from the words "home fund" (`whatsapp/fund.py`, `funds/said.py`):

| They say | FinBoy does |
| --- | --- |
| "home fund", "होम फंड", "ഹോം ഫണ്ട്" | Says what it is and asks which side they're on; in a fund, shows what's left and its settings |
| "sent 50000 home", "घर 50000 भेजे", "വീട്ടിലേക്ക് 50000 അയച്ചു" | Adds money. With only a foreign amount it asks for the rupees |
| "tea 20 personal", or 🔒 Private under an entry | Keeps that entry out of the fund |
| "ATM 10000", "took out 5000 cash" | Saves nothing: taking out cash isn't spending |
| "how much is left?", "this month" | Answers from the fund, with no model. "This month" from a payer with a diary of their own answers from that, with what's left under it |

- **Rules, not a model.** A message about money sent home counts only when every word of it is a known one, in
  the three languages and in English letters. Anything else goes to the diary's reader exactly as before, whose
  instructions didn't change. A caption on a photo isn't read, so a photo's entry is made private with the button.
- **A name and an amount, nothing else.** "Arjun 50000" at home, or "Amma 50000" from the payer, says neither sent nor
  paid, and the AI readers don't agree on it. By rule it is read as the money sent home (received at home, paid by the
  payer), whatever the reader made of it. From ₹1,000 FinBoy then asks whether it is money for the fund, or the same
  money when it was already added. When a voice note lost the word for "sent", the reader's entry stays and FinBoy asks
  too; "Yes" turns it into a transfer that came in.
- **Names in any script** (`funds/names.py`). A payer who typed "Arjun" is recognised when the family writes or says
  അർജുൻ or अर्जुन, with Malayalam's endings. Each spelling becomes its sounds; Raj stays apart from Rajan.
- **Joining.** The invitation is a link that opens WhatsApp with "Join Home Fund" and a one-time code typed in; it
  works once, for seven days. The person sees what will be shared and taps Join. For someone new, joining is also
  their sign-up; "No, thanks" keeps nothing about them. A code is removed before a message is kept.
- **Entries from before they joined** stay outside the fund.
- **Under each entry at home:** "🏠 Home Fund: ₹14,200 left", said aloud too for a voice note.
- **FinBoy mentions it once per person, ever,** and only with `HOME_FUND_OFFERED`: after someone logs money sent to
  family or got from family. "home fund" in the help follows the same switch.

## Paying
- Starting, inviting and joining are free. The payer's side is a free look until the home has made five entries
  and the first weekly summary has gone out (or eight days have passed since both joined). Then it waits for
  AutoPay: the payer sees the money they added and the start card, and the home sees no difference.
- The start card comes after the home's third entry. Its page shows 30 free days, the date the price starts, and
  a choice of ₹299 a month or ₹2,999 a year. The free days come once per payer, also for someone who has had
  FinBoy's trial. A payment is never taken inside free or paid time they already have.
- Someone on ₹99 keeps it until Razorpay approves the Home Fund's AutoPay; then the old one is cancelled. If
  Razorpay doesn't confirm that, the billing job retries within a minute, and nothing of either is charged for the
  same time.
- Every invoice is checked against the price of its own plan. A wrong amount is never recorded as a payment.
- While a payer's plan covers the fund, the home has Premium too. When it doesn't, the home keeps its typed diary
  and the balance line, and a voice note or photo gets "Please type it for now". No message, page or API answer for
  the home has a price, a trial or a payment in it.
- A home that pays for its own ₹99 Premium keeps it until it stops it: FinBoy never cancels it unasked.
- A failed payment pauses the payer's side three days after it was due. Nothing is deleted.
- Closing a fund ends its AutoPay whoever closes it: at once, and again from the billing job until Razorpay
  confirms. The payer keeps the time they paid for.
- An admin can include a fund free, which first cancels its AutoPay.

## Messages FinBoy sends by itself
`pilot.cli fund` runs hourly and sends only between 6 and 9 pm in the payer's own country, from their number's
country code. At most one unasked message a day, counting the evening check-in, reminders and nudges.

| Message | When | Template outside the 24-hour window |
| --- | --- | --- |
| Someone joined | At once, to the person who invited them | `WHATSAPP_FUND_JOINED_TEMPLATE` (no values) |
| Running low | Once, until money is added | `WHATSAPP_FUND_LOW_TEMPLATE` (what's left, how long it lasts), two reply buttons |
| Weekly | Sunday, or Monday when Sunday's message was used | `WHATSAPP_FUND_WEEK_TEMPLATE` (added, spent, left) |

The home gets none of these. Two weeks with nothing added or spent stop the weekly one. Each can be switched off,
and STOP, a paused side or a closed fund stops them all.

## The website
- `/fund` is for both people, from the cards and charts Home and Reports use: what's left and how long it may last,
  this month, six months, categories, money added, settings, the invitation and an Excel file of the month.
- On Home, the person at home sees the Home Fund in place of "Left this month", which would sit far below zero
  because money from the payer isn't income. The payer gets a line that opens the fund.
- Entries have a "Keep private" switch, in Transactions and quick add. Quick add also reads money sent home, ATM cash and
  "personal". Transactions, Reports and its files stay the household's own.
- `GET /fund`, `POST /fund`, `/fund/invite`, `/fund/invite/cancel`, `/fund/topups`, `/fund/leave`, `PATCH /fund/name`,
  `/fund/settings`, `/fund/topups/{id}`, `/fund/entries/{id}` and `GET /fund/export`. All are 404 while the switch is off.
- "Export my data" has each person's own side of every fund they were in, and nothing of the other person's.

## Finding it
`/home-fund` and `/ml/home-fund` show both chats side by side, what the sender can and can't see, and the price. They
exist only in a web build made with `FINBOY_HOME_FUND_PAGE=on`, as do the links to them on the home page, `/ml`,
Pricing, the footer and the sitemap. The button's greeting is "Hi FinBoy, Home Fund", and visits and taps are counted
like the other ad pages'. The chats on the page are FinBoy's own replies, pinned by
`tests/whatsapp/test_fund_page_chat.py`.

## Admin
- A household's page says which side it's on, who the other person is, when each joined, the last invitation, whether
  it is a free look, free month, paid, failed, paused, included or closed (and by whom), and in a sentence why someone
  may not see it.
- Five audited actions: cancel invitations, remove the household from its fund, close the fund, include it free, and
  stop including it.
- Growth counts funds started, joined, set up and paid for, families still adding entries after four weeks, page
  visits and taps, and where payers came from. The owner's own fund is left out.
- No admin model has a field for a fund's amount, balance, category or entry.
- Suspending or erasing one household leaves the other's diary working.

## Not in this round
- Project wallets (SCRUM-102): they need bill photos the payer can open, and a one-time payment.
- More than one payer or two people at home in one fund; couples and joint families; a name for a fund; a balance in
  foreign money.
- Foreign cards, until Razorpay activates them for the account. UPI AutoPay and Indian cards work.

## Tests that prove it
`apps/api/tests/funds/`:
- ₹50,000 sent and ₹50,000 spent is ₹50,000 spent and ₹0 left, for both people.
- The fund's spending equals the money engine's for every kind and state of record.
- A private entry's payee, amount, category and ID appear nowhere in what the payer gets.
- One household can't read, change or join another's fund: used, expired, cancelled and made-up
  invitations connect nobody, and two people can't take one place at the same moment.
- After either person leaves, or is erased, neither sees anything.
- The home's view never contains a price, a trial or a payment.
- Used, expired and made-up codes, both people logging one transfer, an ATM withdrawal, private entries, leaving and
  joining when FinBoy is full, played through the chat in all three languages.
- Moving from ₹99, a wrong amount, a failed payment and closing, against a stand-in for Razorpay.
- One low message until money is added, one message a day, none outside the payer's evening.
- The admin's answers contain no figure of the fund, and Growth's counts match the database.
- `e2e/fund.spec.ts`, `e2e/home-fund-page.spec.ts` and `e2e/admin.spec.ts`, at 1440, 390 and 320 px.

See [production.md](../production.md#home-fund-release) for the release.
