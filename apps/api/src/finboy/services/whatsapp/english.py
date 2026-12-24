"""Plain English copy for the WhatsApp money diary, mirroring `hindi.py` name for name.

Same rules as the Hindi copy: one idea per line, picture cues, buttons that say what they do,
amounts written the way they are said, and a spoken twin for every card.
"""

from datetime import date

from finboy.core.clock import today_ist
from finboy.services.assistant.language import money, spoken_money
from finboy.services.assistant.periods import whole_month
from finboy.services.money.budgets import BudgetStatus

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
CATEGORY = {
    "salary": "Salary",
    "other_income": "Other income",
    "rent": "Rent",
    "food_dining": "Food & dining",
    "groceries": "Groceries",
    "transport": "Transport",
    "shopping": "Shopping",
    "utilities": "Power, water, gas",
    "subscriptions": "Subscriptions",
    "travel": "Travel",
    "health": "Health",
    "education": "Education",
    "investments": "Savings",
    "loan_emi": "Loan or EMI",
    "fees": "Fees",
    "transfer": "Own account",
    "farming": "Farming",
    "livestock": "Livestock",
    "phone_recharge": "Phone recharge",
    "family_events": "Family events",
    "work": "Work",
    "friends": "Friends & outings",
    "remittance": "Family money",
    "wages": "Wages",
    "farm_sales": "Farm sales",
    "govt_benefit": "Government money",
    "other": "Other",
}

# Reply-button titles (Meta allows 20 characters; these stay under).
YES, CHANGE, NO = "✅ Yes, correct", "✏️ Change", "❌ No"
UNDO = "↩️ Undo"
PAID, LATER = "✅ Paid", "⏰ Not yet"
REMIND, AGAIN = "🔔 Yes, remind me", "✅ Yes, next month"
SIGN_IN_YES, CREATE_YES, LINK_YES = "✅ Yes, it's me", "✅ Yes, create it", "✅ Yes, link it"

# One task first (docs/ad-journey-round/contract.md); the month and budget hints follow the first
# saved entry (FIRST_SAVED).
WELCOME = (
    "Thank you! 🙏 Now just send me what you spend.\n"
    "👉 What did you spend on last? Send it like *chai 20*\n"
    "🎤 Or say it in a voice note\n"
    "📸 A bill photo or UPI screenshot works too\n"
    "I'll save it at once and show you ✅"
)
WELCOME_SPEECH = (
    "Thank you! What did you spend on last? Send it like chai twenty, or just say it. "
    "I save it at once."
)
# Someone with no entries yet who wrote "ok", "hi" or "how does this work"
# (docs/first-day-round/contract.md).
HOW_TO = (
    "I keep your money diary 📒\n"
    "👉 Just send what you spend, like *chai 20*\n"
    "🎤 Or say it in a voice note\n"
    "Send *today* any time to see today's total."
)
HOW_TO_SPEECH = "Just tell me what you spend, like chai twenty. I keep the account for you."
FIRST_SAVED = (
    "🎉 Your first entry is saved! What else did you spend on today?\n"
    "Send it the same way, like *bus 30*."
)
# "Add one more" on that first card (docs/day-two-round/contract.md).
ADD_MORE = "➕ Add one more"
ADD_MORE_REPLY = "✍️ What else did you spend on? Send it like *bus 30*, or say it."
ADD_MORE_SPEECH = "What else did you spend on? Send it or say it, like bus thirty."
# After "ok", "thanks" or "hi" from a household with entries (docs/day-two-round/contract.md).
NEXT_SPEND = "Send your next spend any time, like *bus 30*."
NEXT_SPEND_SPEECH = "Send your next spend any time, like bus thirty."
EXPIRED = "This button doesn't work any more. Send a new message."
CHANGED = "This record has already changed. Send a new message."
UNDO_REFUSED = "This can't be undone now — something else changed after it."
CHANGE_ASK = (
    "✏️ This is saved as {amount}. Send the right amount, like 400.\n"
    "If {amount} is right, just send your next spend."
)
CHANGE_ASK_SPEECH = "Say the right amount, like four hundred."
AMOUNT_UNCLEAR_PREFIX = "I didn't get the amount."
AMOUNT_UNCLEAR = f"{AMOUNT_UNCLEAR_PREFIX} Say or type just the amount, like: 400"
UNAVAILABLE = "That didn't work right now. Please send it again in a little while."
VOICE_UNCLEAR = "I couldn't hear that clearly. Please say it again or type it."
VOICE_DOWN = "🎤 I can't listen to voice notes right now. Please type it, like *chai 20*."
ADDED_SPEECH, NOT_ADDED_SPEECH = "Added.", "Not added."
REMEMBERED_SPEECH = "I'll remember it."
PAID_REPEAT_SPEECH = "Added. Is the same due next month too?"
DUE_LABEL = "Payment"
STOP_REPLY = 'FinBoy replies are off. Send "START" to turn them back on.'
START_REPLY = 'FinBoy is back on. Just tell me, like: "Paid the milkman 500".'
LANGUAGE_CHOSEN = "English it is ✅\nJust send what you spend, like: *chai 20* ✍️ or a voice note 🎤"


def day_label(day: date, today: date) -> str:
    if day == today:
        return "Today"
    if (today - day).days == 1:
        return "Yesterday"
    return f"{day.day} {MONTHS[day.month - 1]}"


def record_card(
    *,
    amount_minor: int,
    out: bool,
    counterparty: str | None,
    day: date,
    category: str,
    today: date,
) -> tuple[str, str]:
    """The confirm card (text) and its spoken twin."""
    when = day_label(day, today)
    verb = "paid" if out else "received"
    lines = [f"{'💸' if out else '💰'} {money(amount_minor)} {verb}"]
    if counterparty:
        lines.append(f"👤 {counterparty}")
    lines += [f"📅 {when}", f"🏷️ {CATEGORY.get(category, CATEGORY['other'])}", "", "Is this right?"]
    lines.append("It's only added when you tap yes.")
    speech = f"{spoken_money(amount_minor, 'en')} {verb}"
    speech += f", {counterparty}" if counterparty else ""
    speech += f", {when.lower()}. If that's right, tap yes."
    return "\n".join(lines), speech


def confirmed(amount_minor: int, out: bool, counterparty: str | None) -> str:
    who = f" · {counterparty}" if counterparty else ""
    return f"✅ Added: {money(amount_minor)} {'paid' if out else 'received'}{who}"


REJECTED = "❌ Not added."
UNDONE = "↩️ Undone."

UNCLEAR = (
    'I didn\'t understand. Say it like:\n🎤 "Paid the milkman 500"\n'
    '🎤 "How much did I spend this week?"'
)
UNCLEAR_SPEECH = "I didn't understand. Say it like, paid the milkman five hundred."
AMOUNT_MISSING = "How many rupees? Say or type just the amount, like: 500"
AMOUNT_MISSING_SPEECH = "How many rupees? Just say the amount."
NAMED_AMOUNT = "How much for {item}? Send just the number, like 20."
NAMED_AMOUNT_SPEECH = "How much for {item}? Just say the amount."
HOLDING_SPEECH = "I haven't saved that. FinBoy notes money you get and spend, not what's in hand."
AMOUNT_FOR = "What was {amount} for? Say or type it, like: tea"
AMOUNT_FOR_SPEECH = "What was {amount} for? Just say it."
DUE_DAY_MISSING = (
    'Which date is it due? Say it like: "Loan instalment 1200, every month on the 10th"'
)
DUE_DAY_MISSING_SPEECH = "Which date is it due? Say it again with the date."
ALREADY = "✅ This is already in your records."
BUSY = "I'm still writing down your last message. Send it again in a minute."
REMIND_ASK = "Shall I remind you on WhatsApp before the date?"
REMINDERS_ON = "🔔 OK, I'll remind you 2 days before and on the day."


def date_label(day: date) -> str:
    """A date, with its year when that is not this year ("1 January 2027")."""
    year = f" {day.year}" if day.year != today_ist().year else ""
    return f"{day.day} {MONTHS[day.month - 1]}{year}"


def due_on(due: date) -> str:
    """A due's date, or that it has passed."""
    return date_label(due) if due >= today_ist() else f"Was due {date_label(due)}"


def due_card(*, amount_minor: int, label: str, due: date) -> tuple[str, str]:
    """A spoken due, waiting for "yes" before it counts or is reminded."""
    text = "\n".join(
        [
            f"📌 {money(amount_minor)} to pay",
            f"🏷️ {label}",
            f"📅 {due_on(due)}",
            "",
            "Is this right?",
            "I only remember it when you tap yes.",
        ]
    )
    speech = (
        f"{spoken_money(amount_minor, 'en')}, {label}, due on {date_label(due)}. "
        "If that's right, tap yes."
    )
    return text, speech


def due_saved(amount_minor: int, label: str, due: date) -> str:
    return f"📌 I'll remember: {money(amount_minor)} · {label} · {date_label(due)}"


REPEAT_ASK = "Is the same due next month too?"
LATER_OK = "OK. When you've paid, tap ✅ Paid above."
ALREADY_PAID = "✅ This is already paid."
OK = "OK."


def paid_done(amount_minor: int, label: str) -> str:
    return f"✅ {money(amount_minor)} paid — {label} — added to your records."


def due_notice(amount_minor: int, label: str, due: date, today: date) -> str:
    """A reminder card: what, how much and when, then the one thing to tap."""
    if due < today:
        when = f"📅 Was due on {date_label(due)}"
    else:
        relative = {0: "Today", 1: "Tomorrow", 2: "Day after tomorrow"}.get((due - today).days)
        when = f"📅 {relative + ', ' if relative else ''}{date_label(due)} — to pay"
    lines = ["📌 Reminder", f"{money(amount_minor)} · {label}", when, "If you've paid, tap ✅."]
    return "\n".join(lines)


WEEK_EMPTY = 'Nothing added this week yet.\nJust tell me, like:\n🎤 "Paid the milkman 500"'
WEEK_EMPTY_SPEECH = (
    "Nothing added this week yet. Just tell me, like, paid the milkman five hundred."
)


def week(
    *,
    income: int,
    outflow: int,
    top: list[tuple[str, int]],
    dues: list[tuple[int, str, date]],
    overdue: int,
    waiting: int,
) -> tuple[str, str]:
    """The reply to "summary": money in and out this week, where it went, what is due next."""
    lines = ["📒 This week (Monday to today)", f"💰 In: {money(income)}"]
    lines.append(f"💸 Out: {money(outflow)}")
    names = [(CATEGORY.get(category, CATEGORY["other"]), amount) for category, amount in top]
    if names:
        lines.append("🏷️ Most on: " + " · ".join(f"{name} {money(a)}" for name, a in names))
    lines += [f"📌 Coming up: {money(a)} · {label} · {date_label(day)}" for a, label, day in dues]
    if overdue:
        lines.append(f"⚠️ Past the date, still to pay: {money(overdue)}")
    if waiting:
        lines.append(f"⏳ {waiting} not added yet — tap ✅ Yes on their messages.")
    speech = (
        f"This week {spoken_money(income, 'en')} came in "
        f"and {spoken_money(outflow, 'en')} went out."
    )
    if names:
        speech += f" The most went on {names[0][0].lower()}."
    if dues:
        speech += f" {spoken_money(sum(a for a, _, _ in dues), 'en')} is due soon."
    return "\n".join(lines), speech


# Sign-up and sign-in (docs/signup-round/contract.md).
FULL = "FinBoy is full for now 🙏\nSend JOIN and we'll keep your place in line."
JOINED = "✅ You're on the list. We'll message you here when there's a place."
SIGNED_IN = "✅ Done. Go back to FinBoy in your browser."
LINKED = "✅ Linked. Go back to FinBoy in your browser."
LOGIN_DECLINED = "OK. Nobody was signed in."
LOGIN_EXPIRED = "That code has expired. Start again on the FinBoy website."
WEB_NOT_PILOT = "The FinBoy website isn't part of the pilot. Keep using FinBoy here on WhatsApp."
ALREADY_LINKED = "This WhatsApp already belongs to another FinBoy account, so it can't be linked."
USAGE_LIMIT = "You've used FinBoy a lot today 🙏 Please try again tomorrow."
SAFETY = (
    "Only tap yes if you started this yourself on the FinBoy website just now. "
    "Never send a code that someone else gave you."
)


def sign_in_card(device: str) -> str:
    return f"🔐 Sign in to FinBoy on {device}?\n\n{SAFETY}"


def signup_card(device: str) -> str:
    return f"🔐 Create your account and sign in on {device}?\n{SAFETY}"


def link_card(device: str) -> str:
    return f"🔗 Link this WhatsApp to your FinBoy account on {device}?\n\n{SAFETY}"


# Saved at once (docs/money-manager-round/contract.md). Buttons and list menus stay within
# WhatsApp's limits: 20 characters for a button, 24 for a list row or section title.
AMOUNT, CATEGORY_BUTTON = "✏️ Amount", "🏷️ Category"
PUT_BACK, UNDO_ALL, FIX_ONE = "↩️ Put it back", "↩️ Undo all", "✏️ Fix one"
CHECKIN_YES, CHECKIN_NO = "🔔 Monthly check-in", "🔕 Stop check-ins"
CATEGORY_OPEN, CATEGORY_SECTION = "Choose category", "Categories"
FIX_OPEN, FIX_SECTION = "Choose entry", "Saved entries"
ASK_BIG = "💡 That's a big amount, so please check it first.\n\n"
ASK_SAME = "⚠️ This looks like one you already added.\n\n"
CATEGORY_ASK = "🏷️ Which category? Pick one from the list, or type it, like: Groceries"
FIX_ASK = "✏️ Which entry do you want to change?"
NOTHING_TO_FIX = "These entries have already changed. Send a new message."
PUT_BACK_DONE = "↩️ Put back."
AMOUNT_CHANGED = "✏️ Amount changed."
REMOVED_SPEECH = "Removed."
TOTAL = "All spending"


def label(category: str) -> str:
    return TOTAL if category == "total" else CATEGORY.get(category, CATEGORY["other"])


def budget_line(status: BudgetStatus) -> str:
    """🟢 under 80% of the limit, 🟡 from 80%, 🔴 once over it."""
    spent, limit = money(status.spent_minor), money(status.limit_minor)
    name = label(status.category)
    if status.level == "over":
        over = money(status.spent_minor - status.limit_minor)
        return f"🔴 {name}: {spent} of {limit} — {over} over this month"
    if status.level == "near":
        left = money(status.limit_minor - status.spent_minor)
        return f"🟡 {name}: {spent} of {limit} — {left} left this month"
    return f"🟢 {name}: {spent} of {limit} this month"


def _budget_speech(status: BudgetStatus | None) -> str:
    if status is None or status.level == "ok":
        return ""
    return " Over your budget." if status.level == "over" else " Close to your budget."


def saved(
    *,
    amount_minor: int,
    out: bool,
    counterparty: str | None,
    day: date,
    category: str,
    today: date,
    budget: BudgetStatus | None,
    own: str | None = None,
) -> tuple[str, str]:
    """A saved entry (text) and its spoken twin."""
    verb = "paid" if out else "received"
    lines = [f"✅ Saved: {money(amount_minor)} {verb}", f"🏷️ {own or label(category)}"]
    if counterparty:
        lines.append(f"👤 {counterparty}")
    lines.append(f"📅 {day_label(day, today)}")
    if budget is not None:
        lines.append(budget_line(budget))
    speech = f"Saved, {spoken_money(amount_minor, 'en')} {verb}"
    speech += f", {counterparty}." if counterparty else "."
    return "\n".join(lines), speech + _budget_speech(budget)


Item = tuple[int, bool, str | None, str]  # amount, paid out, payee, category


def entry_line(item: Item, own: str | None = None) -> str:
    """One entry of a list; `own` is the household's own category name for it."""
    amount, out, payee, category = item
    return f"• {money(amount)}{'' if out else ' received'} · {own or label(category)}" + (
        f" · {payee}" if payee else ""
    )


def saved_many(
    *, saved: list[Item], unsure: list[Item], budgets: list[BudgetStatus]
) -> tuple[str, str]:
    """Several entries from one message: what was saved, and what waits for a check."""
    lines = []
    if saved:
        total = sum(amount for amount, _, _, _ in saved)
        lines.append(f"✅ Saved {len(saved)} · {money(total)}")
        lines += [entry_line(item) for item in saved]
    if unsure:
        lines.append("⚠️ Not added yet — check with ✏️ Fix one:")
        lines += [entry_line(item) for item in unsure]
    lines += [budget_line(status) for status in budgets]
    speech = f"Saved {len(saved)}." if saved else ""
    if unsure:
        speech += f" {len(unsure)} to check."
    return "\n".join(lines), speech.strip()


def removed(amount_minor: int, out: bool, counterparty: str | None) -> str:
    who = f" · {counterparty}" if counterparty else ""
    return f"↩️ Removed: {money(amount_minor)} {'paid' if out else 'received'}{who}"


def flow(out: int, received: int) -> str:
    """Money out and in together: "₹50 spent, ₹500 received"."""
    parts = [f"{money(out)} spent"] if out else []
    return ", ".join(parts + ([f"{money(received)} received"] if received else []))


def removed_many(count: int, total_minor: int, received_minor: int = 0) -> str:
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    return f"↩️ Removed {count} {'entry' if count == 1 else 'entries'} ({amount})."


def put_back_many(count: int, total_minor: int, received_minor: int = 0) -> str:
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    return f"↩️ Put back {count} {'entry' if count == 1 else 'entries'} ({amount})."


def clear_ask(count: int, total_minor: int, received_minor: int = 0) -> str:
    """Before "clear today" takes anything out (docs/day-two-round/contract.md)."""
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    entries = "entry" if count == 1 else f"{count} entries"
    them = "it" if count == 1 else "them"
    return f"🧹 Remove today's {entries} ({amount})? You can put {them} back within a day."


CLEAR_ASK_SPEECH = "Shall I remove all of today's entries?"
CLEAR_YES, CLEAR_NO = "Remove all", "Keep them"
CLEAR_CHANGED = (
    "Today's entries changed since then, so I removed nothing. Send *clear today* again."
)
PUT_ALL_BACK = "↩️ Put them back"
# "list" (docs/day-two-round/contract.md).
LIST_EMPTY = "No entries then. Send one any time, like *tea 20*."
LIST_MORE = "…and {count} more. Send *{excel}* for all of them."
LIST_WAITING = "⚠️ Not counted yet"
LIST_SPEECH = "Here are your entries."


def category_changed(category: str, counterparty: str | None) -> str:
    text = f"🏷️ Changed to {label(category)}."
    return text + (f" Next time, {counterparty} goes there too." if counterparty else "")


TODAY_EMPTY = 'Nothing added today yet.\nJust send it, like:\n✍️ "chai 20, auto 50"'
TODAY_EMPTY_SPEECH = "Nothing added today yet."


def today(*, income: int, outflow: int, count: int, top: list[tuple[str, int]]) -> tuple[str, str]:
    lines = [
        "📒 Today",
        f"💸 Out: {money(outflow)} · {count} {'entry' if count == 1 else 'entries'}",
    ]
    if income:
        lines.append(f"💰 In: {money(income)}")
    if top:
        lines.append("🏷️ " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"Today {spoken_money(outflow, 'en')} went out."


def totals(
    *, today: int, week: int, month: int, income: int, top: list[tuple[str, int]]
) -> tuple[str, str]:
    """ "total": today, this week and this month at once (docs/totals-round)."""
    lines = [
        "📒 Your spending so far",
        f"💸 Today {money(today)} · This week {money(week)} · This month {money(month)}",
    ]
    if income:
        lines.append(f"💰 In this month: {money(income)}")
    if top:
        lines.append("🏷️ Most this month: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"This month {spoken_money(month, 'en')} went out."


def span_totals(
    *, title: str, spent: int, count: int, income: int, top: list[tuple[str, int]]
) -> tuple[str, str]:
    """ "total last week", "October total": one period's money in and out."""
    lines = [
        f"📒 {title}",
        f"💸 Out: {money(spent)} · {count} {'entry' if count == 1 else 'entries'}",
    ]
    if income:
        lines.append(f"💰 In: {money(income)}")
    if top:
        lines.append("🏷️ Most on: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"{title}: {spoken_money(spent, 'en')} went out."


def category_totals(*, category: str, today: int, week: int, month: int) -> tuple[str, str]:
    """ "Friends total", "how much on food": one spending category today, this week and this
    month (docs/period-questions/contract.md)."""
    lines = [
        f"🏷️ {label(category)}",
        f"💸 Today {money(today)} · This week {money(week)} · This month {money(month)}",
    ]
    return "\n".join(lines), f"This month {spoken_money(month, 'en')} went on {label(category)}."


def category_span(*, category: str, title: str, spent: int, count: int) -> tuple[str, str]:
    """ "total Friend today", "outing last 7 days": one spending category in one period."""
    lines = [
        f"🏷️ {label(category)} · {title}",
        f"💸 {money(spent)} · {count} {'entry' if count == 1 else 'entries'}",
    ]
    return "\n".join(lines), f"{title}: {spoken_money(spent, 'en')} went on {label(category)}."


def balance(
    *, income: int, spent: int, budget: BudgetStatus | None, title: str | None
) -> tuple[str, str]:
    """ "balance", "what's left": the overall budget left when one is set, else money in minus
    spending, from the household's own records (never its bank balance)."""
    when = f"in {title}" if title else "this month"
    if budget is not None:
        left = budget.limit_minor - budget.spent_minor
        if left >= 0:
            return (
                f"🎯 Budget left this month: {money(left)} of {money(budget.limit_minor)}\n"
                f"💸 Spent: {money(budget.spent_minor)}",
                f"{spoken_money(left, 'en')} of this month's budget is left.",
            )
        return (
            f"⚠️ This month's budget is over by {money(-left)}\n"
            f"💸 Spent: {money(budget.spent_minor)} of {money(budget.limit_minor)}",
            f"This month's budget is over by {spoken_money(-left, 'en')}.",
        )
    if income <= 0:
        return (
            f"🧮 No money in is recorded {when} yet, so I can't work out what's left.\n"
            f"💸 Spent so far: {money(spent)}\n"
            'Add income like: "salary 30000"',
            f"Spent so far: {spoken_money(spent, 'en')}.",
        )
    left = income - spent
    if left >= 0:
        head, spoken = (
            f"🧮 Left {when}: {money(left)}",
            f"{spoken_money(left, 'en')} is left {when}.",
        )
    else:
        head = f"⚠️ {money(-left)} more went out than came in {when}"
        spoken = f"{spoken_money(-left, 'en')} more went out than came in."
    return (
        f"{head}\n💰 In {money(income)} · 💸 Out {money(spent)}\n"
        "From your FinBoy records, not your bank balance.",
        spoken,
    )


def holding(amount: str | None) -> str:
    return (
        f"I haven't saved that{f' {amount}' if amount else ''}. FinBoy notes money you get and "
        "spend, not what's in hand. Like: *got 500* or *tea 20*"
    )


def export_period(start: date, end: date) -> str:
    if whole_month(start, end):
        return f"{MONTHS[start.month - 1]} {start.year}"
    year = f" {start.year}" if start.year != end.year else ""
    return (
        f"{start.day} {MONTHS[start.month - 1]}{year} – "
        f"{end.day} {MONTHS[end.month - 1]} {end.year}"
    )


def export_ready(period: str, count: int) -> str:
    return f"📄 Your entries for {period}: {count} {'record' if count == 1 else 'records'}."


def export_empty(period: str) -> str:
    return f"No entries for {period} yet. Send one, like: *tea 20*"


def day_line(total: int, count: int, top: tuple[str, int] | None) -> str:
    """After the third record of a day (docs/totals-round)."""
    line = f"📊 Today so far: {money(total)} on {count} {'thing' if count == 1 else 'things'}."
    return line + (f" Most on {label(top[0])}: {money(top[1])}." if top else "")


MONTH_EMPTY = (
    "Nothing added this month yet.\nJust send it, like:\n"
    '✍️ "chai 20, auto 50"\n🎤 "Paid the milkman 500"\n📸 a photo of a bill'
)
MONTH_EMPTY_SPEECH = "Nothing added this month yet."
PLAN_HINT = '🎯 Set a budget: "food budget 5000" · a savings goal: "save 5000 a month"'


def goal_line(goal_minor: int, saved_minor: int, income_minor: int) -> str:
    if not income_minor:
        return (
            f"🎯 Goal {money(goal_minor)} a month — add your income to track it, "
            'like: "salary 30000"'
        )
    if saved_minor >= goal_minor:
        return f"💚 Saved {money(saved_minor)} — your {money(goal_minor)} goal is reached ✅"
    if saved_minor < 0:
        return f"💸 {money(-saved_minor)} more went out than came in — goal {money(goal_minor)}"
    gap = money(goal_minor - saved_minor)
    return f"🎯 Saved {money(saved_minor)} of your {money(goal_minor)} goal — {gap} to go"


def month(
    *,
    month: int,
    income: int,
    outflow: int,
    saved: int,
    goal: int | None,
    top: list[tuple[str, int]],
    budgets: list[BudgetStatus],
    dues: list[tuple[int, str, date]],
    waiting: int,
) -> tuple[str, str]:
    """This month so far: money in and out, where it went, budgets, the goal, bills ahead."""
    lines = [
        f"📒 {MONTHS[month - 1]} so far",
        f"💰 In: {money(income)}",
        f"💸 Out: {money(outflow)}",
    ]
    if top:
        lines.append("🏷️ Most on: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    lines += [budget_line(status) for status in budgets[:4]]
    if goal:
        lines.append(goal_line(goal, saved, income))
    elif not budgets:
        lines.append(PLAN_HINT)
    lines += [f"📌 Coming up: {money(a)} · {name} · {date_label(day)}" for a, name, day in dues]
    if waiting:
        lines.append(f"⏳ {waiting} waiting for a check — tap ✅ Yes on their messages.")
    speech = (
        f"This month {spoken_money(income, 'en')} came in "
        f"and {spoken_money(outflow, 'en')} went out."
    )
    if any(status.level == "over" for status in budgets):
        speech += " One budget is over."
    return "\n".join(lines), speech


def budget_set(status: BudgetStatus) -> str:
    return (
        f"🎯 Budget set: {label(status.category)} {money(status.limit_minor)} a month.\n"
        + budget_line(status)
    )


def budget_removed(category: str) -> str:
    return f"🎯 Budget removed: {label(category)}."


def goal_set(goal_minor: int) -> str:
    return f"🎯 Savings goal set: {money(goal_minor)} a month."


BUDGET_SET_SPEECH = "Budget set."
GOAL_SET_SPEECH = "Savings goal set."
GOAL_REMOVED = "🎯 Savings goal removed."
CHECKIN_ASK = "🔔 Want a short summary like this on the 1st of every month?"
CHECKIN_ON = "🔔 Done. On the 1st of every month I'll send you last month's summary here."
CHECKIN_OFF = "🔕 OK, no more monthly check-ins."

# FinBoy Premium (docs/subscription-round/contract.md). {link} is the household's own pay link.
PREMIUM_VOICE = (
    "🎙️ Voice notes are part of FinBoy Premium (₹99 a month).\n"
    'Type it instead — like "milk 200" — or get Premium here:\n{link}'
)
PREMIUM_PHOTO = (
    "📷 Reading photos and screenshots is part of FinBoy Premium (₹99 a month).\n"
    'Type the amount instead — like "medicine 450" — or get Premium here:\n{link}'
)
PREMIUM_STATEMENT = (
    "📄 Importing statements is part of FinBoy Premium (₹99 a month). Get Premium here:\n{link}"
)
PREMIUM_ASK = (
    "💬 Answers to questions are part of FinBoy Premium (₹99 a month).\n"
    'Send "today", "this week" or "this month" for your totals — they stay free. '
    "Get Premium here:\n{link}"
)
TRIAL_ENDING = (
    "⭐ Your free Premium ends in {days} days. Keep voice notes, photos and answers "
    "for ₹99 a month:\n{link}"
)
TRIAL_LAST_DAY = "⭐ Your free Premium ends today. Keep it for ₹99 a month:\n{link}"
TRIAL_OVER = (
    "Your free Premium has ended. Typed entries and your totals stay free. "
    "Get Premium back for ₹99 a month:\n{link}"
)
RENEWAL_FAILED = (
    "⚠️ Your FinBoy Premium payment didn't go through. Pay here to keep Premium:\n{link}"
)

# Advisor round (docs/advisor-round/contract.md): memory and chat commands.
MEMORY_UPDATED = "📝 Saved to memory"
GUIDES = "📚 From FinBoy's money guides: {guides}"
WEB = "🔎 From the web: {guides}"
MEMORY_OFF = (
    "🧠 Memory is off. I won't use or save anything about you.\n"
    'Send "memory on" to turn it back on.'
)
MEMORY_ON = (
    "🧠 Memory is on. I'll remember what helps, like your goals and plans.\n"
    'Send "memory off" to stop.'
)
MEMORY_FORGOTTEN = "🗑️ Done. I've forgotten everything I remembered about you."
CHATS_CLEARED = "🗑️ Done. Your chat history with FinBoy is cleared."

# The proactive coach (docs/advisor-round/contract.md, phase 3). Each line is one sentence or two
# without emoji or line breaks: a WhatsApp message adds an emoji, the approved template wraps the
# line, and the web's "For you" card shows it as it is.
COACH = {
    "budget_near": "{name}: {spent} of your {limit} budget spent, {left} left with {days} to go.",
    "budget_over": "{name}: {spent} spent, {over} over your {limit} budget, with {days} to go.",
    "goal_behind": (
        "Savings goal: {kept} kept of your {goal} this month, {still} still to keep with "
        "{days} to go."
    ),
    "goal_reached": "Savings goal: {kept} kept this month, so your {goal} goal is reached.",
    "due_soon": "{name}: {amount} due {when}.",
    "income_goal": (
        "{amount} came in from {name}. Setting your {goal} savings goal aside today keeps it safe."
    ),
    "income_no_goal": (
        '{amount} came in from {name}. A good day to set a savings goal, like: "save 5000 a month".'
    ),
    "unusual_payment": (
        "{name}: {amount} on {date}, more than three times the usual {usual}. If that's not "
        "right, fix it in FinBoy."
    ),
    "new_regular": (
        "{name} now looks like a regular payment: about {usual} a month, next around {next}. "
        "Your regular payments come to {total} a month."
    ),
    "weekly_recap": "This week: {income} in, {outflow} out.{most}{ahead}",
}
COACH_MOST = " Most went on {top}."
COACH_AHEAD = " Coming up: {amount} for {name} on {date}."
COACH_WHEN = {0: "today", 1: "tomorrow"}
COACH_ON_DATE = "on {date}"
COACH_YES, COACH_NO = "🔔 Coach me", "🔕 Stop coaching"
COACH_ASK = (
    "🔔 Want me to message you when something needs a look: a budget running low, a bill due, "
    "money coming in? At most once a day, never at night."
)
COACH_ON = (
    "🔔 Done. When something needs a look, I'll message you here: at most once a day, between "
    '8 am and 8 pm. Send "coach off" to stop.'
)
COACH_OFF = '🔕 OK, no more coach messages. Send "coach on" any time to start again.'
# The approved template's body (docs/production.md), kept so the chat shows what was sent.
COACH_TEMPLATE = (
    'FinBoy coach: {line} Reply here to talk it through, or send "coach off" to stop these '
    "messages."
)


def days(count: int) -> str:
    return f"{count} day" if count == 1 else f"{count} days"


# Dates and card replies (docs/whatsapp.md, "Dates and card replies").
FIX_DUE_ASK = (
    "✏️ What should change? Send the right amount, date or name.\nLike: 300 · 5 January · Rent"
)
FIX_DUE_ASK_SPEECH = "Say the right amount, date or name. Like, fifth January."
FIX_RECORD_ASK = "✏️ What should change? Send the right amount or date.\nLike: 300 · yesterday"
FIX_RECORD_ASK_SPEECH = "Say the right amount or date."
FIX_UNCLEAR = (
    "I didn't get that. Send the right amount, date or name, like 300 or 5 January. "
    "Or tap ❌ No on the card."
)
FIX_CANCELLED = "OK, nothing changed. The card above still works."
CARD_WAITING = "Your card above is still waiting for ✅ or ❌."
WHAT_WRONG = (
    "What's wrong? Send the right amount, date or name, like 300 or 5 January. "
    "Or tap ❌ No to drop it."
)
TAP_SAVED = "✅ You already saved this."
TAP_DROPPED = "❌ You already dropped this."
TAP_ANSWERED = "You already answered this card."
TAP_REPLACED = "A newer card replaced this one. Use the newest card."
TAP_OLD = "This card is too old now. Send it again."
DATE_CHANGED = "📅 Date changed."
DUE_DATE_ASK = "Which date is it due? Like: 5 January"
DUE_DATE_ASK_SPEECH = "Which date is it due? Say it like, fifth January."
DUE_DAY_ASK = "Which day in {month}? Like: 5 {month}"
DUE_DATE_INVALID = "That date doesn't exist. Which date is it due? Like: 28 February"
DUE_DATE_FAR = "That date is too far away. Which date is it due? Like: 5 January"
DUE_DATE_UNSURE = "I found two dates. Which date is it due? Like: 5 January"
DUE_REPLACED = "↩️ This replaces your earlier card."
DUE_PENDING = "📌 You haven't confirmed this yet:"
DUES_ONE_AT_A_TIME = "I've taken the first due. Send the others one by one."
DUE_ON_ITS_OWN = "Send the due on its own, like: Rent 5000 on 5 January."


def due_already(amount_minor: int, due: date) -> str:
    return f"⚠️ You already saved {money(amount_minor)} for {date_label(due)}."


# Changes Ask proposed (docs/advisor-edits-round/contract.md), applied only on a tap.
CHANGE_PAYMENTS = ("payment", "payments")
CHANGE_OWN = "Own account, not spending"
CHANGE_RENAME = "New name"
CHANGE_BUDGET = "{label} budget"
CHANGE_GOAL = "Savings goal"
CHANGE_MONTHLY = "{amount} a month"
CHANGE_REMOVED = "removed"
CHANGES_TITLE = "✏️ FinBoy can make these changes:"
CHANGES_KEPT = "🔒 {count} you set yourself stay as they are."
CHANGES_MORE = "+{count} more on the FinBoy website."
CHANGES_ASK = "Nothing changes until you tap Apply."
APPLY = "✅ Apply {count}"
NOT_NOW = "❌ Not now"
CHANGES_DECLINED = "👍 OK, nothing changed."
CHANGES_EXPIRED = "⌛ These changes have expired, so nothing changed. Ask FinBoy again."
CHANGES_OFF = "Changes from Ask are switched off right now. Nothing changed."
CHANGES_UNDONE = "↩️ Put back as it was."
CHANGES_UNDO_KEPT = "{count} changed since stay as they are."


def changes_applied(count: int, remembered: bool) -> str:
    text = f"✅ Done: {count} {'change' if count == 1 else 'changes'} made."
    return text + (" FinBoy will remember these payees." if remembered else "")


def changes_applied_speech(count: int) -> str:
    return f"Done. {count} {'change' if count == 1 else 'changes'} made."


AUTOPAY_HINT = "FinBoy Premium is ₹99/month after your free trial."
AUTOPAY_INCLUDED = "Premium is included for your household."
AUTOPAY_BUTTON = "Pay and Continue"
PAYMENT_PRICE = "FinBoy Premium is ₹99/month."
AUTOPAY_SET = "Your subscription is set up. Your next ₹99 payment is on {date}."
AUTOPAY_ON = (
    "Your subscription is set up. FinBoy will update your plan when Razorpay confirms the payment."
)
AUTOPAY_ATTENTION = "There’s a payment issue. Open Plan in FinBoy to check your subscription."
AUTOPAY_UNAVAILABLE = "Payments are temporarily unavailable."

# Stopping AutoPay (docs/safety-net-round/contract.md). Button titles hold at most 20 characters.
AUTOPAY_STOP_TRIAL = "Stop AutoPay? You won't be charged, and Premium stays free until {date}."
AUTOPAY_STOP_PAID = "Stop AutoPay? There'll be no more charges, and Premium stays until {date}."
AUTOPAY_STOP_NOW = "Stop AutoPay? There'll be no more charges."
AUTOPAY_STOP_YES, AUTOPAY_STOP_NO = "Yes, stop it", "Keep it"
AUTOPAY_STOPPED = "✅ AutoPay is off. Nothing more will be charged. Your records stay here."
AUTOPAY_KEPT = "👍 AutoPay stays on."
AUTOPAY_NOT_ON = "AutoPay isn't on, so nothing will be charged."
AUTOPAY_NOT_STOPPED = (
    "⚠️ I couldn't stop AutoPay just now, so it's still on. "
    "Please send *stop autopay* again in a few minutes."
)
AUTOPAY_AFTER_STOP = "AutoPay is still on. To stop it too, send *stop autopay*."


# The evening check-in (docs/evening-round/contract.md). Button titles hold at most 20
# characters; the check-in's three match the approved templates' quick replies.
EVENING_ASK = "🔔 Shall I remind you at 8 pm to add the day's spending?"
EVENING_YES, EVENING_NO = "🔔 Yes, at 8 pm", "No, thanks"
EVENING_ON = (
    "🔔 Done. On days you haven't written to me, I'll check in at about 8 pm.\n"
    'Send "evening off" to stop.'
)
EVENING_DECLINED = '👍 OK. Send "evening on" any time if you\'d like a reminder.'
EVENING_OFF = "🔕 OK, no more evening check-ins."
EVENING_ADD, EVENING_NOTHING, EVENING_STOP = "Add now", "Nothing today", "Stop check-ins"
EVENING_ADD_REPLY = "✍️ Go ahead: send it like *tea 20*, or as a voice note."
EVENING_NOTHING_REPLY = "👍 Noted. See you tomorrow!"
WEEK_LESS, WEEK_MORE, WEEK_SAME = "{amount} less", "{amount} more", "the same"


EVENING_DAILY = "🔔 Ask me daily"
FIRST_EVENING_ASK = "🌙 What did you spend on today? Send it like *chai 20*, or say it."


def first_evening(total: int, count: int) -> str:
    """At 8 pm on a new household's first evening, once (docs/day-two-round/contract.md)."""
    things = "thing" if count == 1 else "things"
    return f"🌙 Today so far: {money(total)} on {count} {things}. Anything else today?"


def evening(spent: str) -> str:
    """The check-in inside the 24-hour window; outside it the approved template says the same."""
    return (
        "Hi 👋 Your FinBoy evening check-in, as you asked.\n"
        f"So far this month you've spent {spent}.\n"
        "Anything to add from today? Just reply, like *tea 20*."
    )


def weekly(spent: str, category: str, amount: str, change: str) -> str:
    return (
        "Your FinBoy week 📒\n"
        f"Spent this week: {spent}\n"
        f"Most on {category}: {amount}\n"
        f"Compared with last week: {change}\n"
        "Anything to add from today? Just reply, like *tea 20*."
    )


AUTOPAY_TRIAL_ENDED = "Your free trial has ended 💛"
TRIAL_CHECKOUT_BODY = (
    AUTOPAY_TRIAL_ENDED + "\n\n"
    "Keep tracking your expenses and managing your money, right here on WhatsApp.\n\n"
    "*FinBoy Premium — ₹99/month*"
)
TRIAL_CHECKOUT_BUTTON = "Unlock Premium"
AUTOPAY_DIARY_PAUSED = "Your WhatsApp diary is paused until Premium is active again."
AUTOPAY_WELCOME = (
    "Your WhatsApp diary is free for 30 days. After that, continue here with Premium at ₹99/month."
)

START_TRIAL_BUTTON = "Start My Free Trial"
START_TRIAL_MESSAGE = (
    "*Try FinBoy Premium FREE for 30 days 💛*\n\n"
    "Track your expenses, understand your spending and take control of your money "
    "— right here on WhatsApp.\n\n"
    "30 days free, then ₹99/month. Cancel anytime.\n\n"
    "₹5 refundable payment verification may apply."
)

# A WhatsApp signup's free entries before its trial (docs/whatsapp.md): typed or spoken, so this
# welcome leaves out photos, which wait for the trial.
WELCOME_BEFORE_TRIAL = (
    "Thank you! 🙏 Now just send me what you spend.\n"
    "👉 What did you spend on last? Send it like *chai 20*\n"
    "🎤 Or say it in a voice note\n"
    "I'll save it at once and show you ✅"
)
FREE_ENTRIES_USED = "You've used your free entries. Start your free trial, then send this again."
FREE_ENTRIES_PHOTO = (
    "📷 Photos are read once your free trial starts. For now, type or say it, like *chai 20*."
)

# Personal categories (docs/personal-categories/contract.md).
CATEGORY_OWN_HINT = "Not here? Type a name, like: kuri"
PERSONAL_TIP = (
    "💡 Tip: own categories work best for things you pay often, like kuri or maid, "
    "not one-off shops."
)
GROUP_OPEN, GROUP_SECTION = "Choose group", "Groups"
NOT_A_CATEGORY = "✖️ Not a category"
DROP_OPEN, DROP_SECTION = "Remove one", "Your categories"


def personal_saved(name: str, group: str) -> str:
    return f"🏷️ Saved as {name}, counted under {group} for now."


def group_ask(name: str) -> str:
    return f"Which group should {name} count under?"


def group_set(name: str, group: str) -> str:
    return f"🏷️ {name} now counts under {group}."


def not_a_category(name: str, group: str) -> str:
    return f"OK, {name} isn't a category. The entry stays under {group}."


def group_expired(name: str, group: str) -> str:
    return (
        f"That question has expired. {name} stays under {group}; you can change it on the website."
    )


def cap_reached(name: str) -> str:
    return f"You have 10 own categories. Tap one to remove it and add {name} instead."


def dropped(name: str) -> str:
    return f"🗑️ Removed {name}."


def dropped_retype(name: str) -> str:
    return f"🗑️ Removed {name}. Tap Category again and type the new name."


def personal_changed(name: str, counterparty: str | None) -> str:
    text = f"🏷️ Changed to {name}."
    return text + (f" Next time, {counterparty} goes there too." if counterparty else "")
