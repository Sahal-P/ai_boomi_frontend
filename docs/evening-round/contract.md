# The evening check-in — contract (2 December 2026)

This is Round B of the plan the human approved on 1 December 2026. It covers:
- **SCRUM-18:** an evening check-in for households that started, with its offer (SCRUM-61) and its
  sender (SCRUM-62);
- **SCRUM-65:** the weekly summary, folded into Sunday's check-in as the human chose.

The human's choices were these:
- the offer goes to new **and existing** households, once, on their next saved entry;
- the weekly summary replaces Sunday's ask, with no separate opt-in;
- check-ins **pause after 7 unanswered sends** and restart when the household writes.

It is cut from production release `4b8ce31`, as migration `0026_evening_checkin`.
`EVENING_CHECKIN_ENABLED` stays false, so nothing is offered or sent, until the human releases it.

**Since 24 December 2026:** a household that joins by itself also gets one message on its first
evening without asking, and the offer's card waits until after it
([day-two round](../day-two-round/contract.md)).

## Why
- 57% of households saved a record on day 1, but only 18% came back on a later day.
- Activity peaks at 7–9 pm IST.
- No household had opted in to reminders, and no check-in template had been approved.

## What it does
- **The offer.**
  - After the reply to a message that saved an entry, a household never asked gets one card:
    "🔔 Shall I remind you at 8 pm to add the day's spending?" with Yes and No.
  - It is the reply's own second card, a new delivery kind `offer`, once per inbound message.
  - A failed send is offered again next time. `evening_offered_at` records that it was asked.
- **Switching.**
  - Yes sets `evening_opt_in_at`. No only declines.
  - "evening on" and "evening off" switch it any time. So do "शाम रिमाइंडर चालू/बंद" and
    "ഓർമ്മപ്പെടുത്തൽ ഓൺ/ഓഫ്", with their romanised forms.
  - STOP still ends everything.
- **The send.** `python -m finboy.services.pilot.cli evening` runs from `finboy-evening.timer` at
  20:00 and 20:30 IST, and sends only between 19:00 and 21:00 IST. A household gets one check-in
  when all of these hold:
  - it opted in, is consented and enabled, and isn't suspended or deleted;
  - it has sent nothing since IST midnight;
  - it has had nothing else from FinBoy today: no coach nudge, monthly check-in or due reminder (the
    coach also skips a household after its evening check-in);
  - fewer than 7 check-ins have gone out since its last message.
- **What it says.** "Hi 👋 Your FinBoy evening check-in, as you asked. So far this month you've
  spent ₹X. Anything to add from today? Just reply, like *tea 20*." It comes with three buttons:
  Add now, Nothing today and Stop check-ins.
  - Inside WhatsApp's 24-hour window it is a message, which costs nothing.
  - Outside the window it is the approved template `WHATSAPP_EVENING_TEMPLATE`, whose quick replies
    carry the same `fb1:` buttons. Without a template, only households inside the window get one.
- **Sunday.**
  - When anything went out that week, the week's summary takes the ask's place: what was spent,
    where most of it went, and the change from last week.
  - Outside the window it is `WHATSAPP_WEEKLY_TEMPLATE`. Without that template, Sunday gets the
    usual check-in.
- **The buttons.**
  - Add now and Nothing today answer briefly and leave the card open, so its Stop still works.
  - Stop clears the opt-in.
- **Exactly once.** A `whatsapp_evening_sends` row, unique per number and day, is written before
  the send. Meta's sent, delivered and read statuses land on it.

## Stored
- On `whatsapp_bindings`: `evening_offered_at` and `evening_opt_in_at`.
- In `whatsapp_evening_sends`: the day, kind (`evening` or `weekly`), via (`message` or
  `template`), state, Meta's message ID and status.
- No message text, figure, payee or phone number is stored. The words sent go to the kept messages,
  as every send does.
- Bindings cascade, so erasure removes both.
- Logs carry `whatsapp.evening` with the kind and outcome only.

## What this supersedes
- The money manager round's "the check-in timer is enabled only after Meta approves its
  template" applies to this timer. Its templates were approved on 1 December.
- "At most one message a day that the household didn't ask for, counting check-ins" (SCRUM-19) now
  covers the evening send too.

## Templates (approved 1 December 2026)
- `finboy_evening_checkin` and `finboy_weekly_summary`, in en, hi and ml, with quick replies Add
  now / Nothing today / Stop check-ins.
- Meta filed three of the six as MARKETING: evening `hi`, weekly `en` and weekly `ml`. Marketing
  sends cost more and fall under Meta's marketing limits.
- The human decides before release whether to send them as they are or reword and resubmit those
  three.
- Leaving `WHATSAPP_WEEKLY_TEMPLATE` unset avoids the two weekly ones.

## Checks
- Unit tests (`tests/pilot/test_evening.py`, 19 cases):
  - the offer: once, off, nothing saved, Yes, No, the commands;
  - the window and its hours;
  - the template and its quick replies, and no template;
  - a day they wrote, STOP, one unasked message a day counting the coach;
  - the 7-send pause and its restart;
  - Sunday, with and without the weekly template;
  - Stop after Nothing today.
- PostgreSQL (`tests/whatsapp/test_postgres.py`): the offer's own delivery, once per message;
  statuses on an evening send; one send per number a day.
- `0026` down and up, and `alembic check` with no drift.

## Open
- The MARKETING decision above.
- A native read of the new Hindi and Malayalam lines.
- **SCRUM-63, measurement:** day 1, 3 and 7 return for households that opted in and those that
  didn't. The offer, opt-in and send rows hold what it needs. The report comes once two weeks of
  data exist.

## Households waiting for their trial (13 December 2026)

`docs/first-day-round/contract.md`:
- **The offer.** A WhatsApp sign-up waiting to start its trial is offered the check-in after
  Start My Free Trial, in the reply's follow-up slot, while it still has free entries.
- **The send.** The 8 pm job skips a household whose entries wait for the trial, until the trial
  starts.

