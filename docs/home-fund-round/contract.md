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

- A shared entry has no ID, so the payer has nothing to ask another route for. A refund never borrows the
  category of a private purchase.
- The home sees all of its own fund, what the payer added, and nothing about paying: its view has no plan.
- While the payer's side is paused the payer sees only the money they added.
- Either person can leave at any time, which closes the fund for both. Nobody sees anything of the
  other's from that moment, and the home keeps its diary.
- Erasing the home's account removes the money added to its fund. Erasing the payer's leaves the home's
  diary alone.

## Tests that prove it
`apps/api/tests/funds/`:
- ₹50,000 sent and ₹50,000 spent is ₹50,000 spent and ₹0 left, for both people.
- The fund's spending equals the money engine's for every kind and state of record.
- A private entry's payee, amount, category and ID appear nowhere in what the payer gets.
- One household can't read, change or join another's fund: used, expired, cancelled and made-up
  invitations connect nobody, and two people can't take one place at the same moment.
- After either person leaves, or is erased, neither sees anything.
- The home's view never contains a price, a trial or a payment.
