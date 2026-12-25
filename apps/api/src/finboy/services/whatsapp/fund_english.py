"""Plain English copy for the Home Fund (docs/home-fund-round/contract.md). `fund_hindi` and
`fund_malayalam` define the same names. Warm words only: never "audit", "report" or "allowance".

Nothing here that a person at home can get mentions a price, a trial or a payment; the payer's
own lines about paying are together at the end.
"""

from datetime import date

from finboy.core.clock import today_ist
from finboy.services.assistant.language import money, spoken_money
from finboy.services.whatsapp.english import date_label, label

# --- Starting ----------------------------------------------------------------------------------

START = (
    "🏠 One balance for you and the family at home. The person who sends money adds it, the "
    "family sends what it spends, and you both see what's left. Which one are you?"
)
I_SEND, AT_HOME, NOT_NOW = "I send money", "I'm at home", "Not now"
LATER = "👍 Okay. Send *home fund* any time."
NAME_ASK_PAYER = "What name should your family see? Send just the name, like *Arjun*."
NAME_ASK_HOME = "What name should they see? Send just the name, like *Amma*."
LANGUAGE_ASK = "Which language does your family use?"
READY_PAYER = (
    "✅ Your Home Fund is ready. Send the invitation to your family on WhatsApp. It works once, "
    "within 7 days."
)
READY_HOME = (
    "✅ Your Home Fund is ready. Send the invitation to the person who sends the money. It works "
    "once, within 7 days.\n\n"
    "They'll see the money added, what's spent, what's left, and totals like groceries or bills. "
    "They won't see each thing you buy, your messages or your voice notes."
)
SEND_INVITATION = "📨 Send invitation"


def invitation(link: str) -> str:
    """The message the person who starts the fund forwards themselves."""
    return (
        "🏠 I've started a Home Fund on FinBoy, so we both know how much is left at home. "
        f"Tap to join: {link}"
    )


# --- Joining -----------------------------------------------------------------------------------


def join_home(name: str | None) -> str:
    who, they = (name, name) if name else ("Someone in your family", "They")
    return (
        f"🏠 {who} invited you to a Home Fund. {they} will see the money added, what's spent, "
        f"what's left, and totals like groceries or bills. {they} won't see each thing you buy, "
        "your messages or your voice notes. Joining means you accept FinBoy's terms: "
        "finboy.io/terms"
    )


def join_payer(name: str | None) -> str:
    who, they = (name, name) if name else ("Your family", "your family")
    return (
        f"🏠 {who} invited you to a Home Fund. You add the money you send home, {they} sends what "
        "the home spends, and you both see what's left. Joining means you accept FinBoy's terms: "
        "finboy.io/terms"
    )


JOIN, NO_THANKS = "✅ Join", "No thanks"
JOINED_HOME = (
    "✅ You're in! Just send what you spend, like *fish 500*, or say it. I'll show what's left "
    "each time."
)
JOINED_PAYER = (
    "✅ You're in! When you send money home, tell me here, like *sent 50000 home*. I'll show "
    "what's left each time."
)
JOIN_DECLINED = "👍 Okay. Nothing is shared with anyone."
INVITE_GONE = (
    "This invitation has already been used or has ended. Ask your family to send a new one.\n"
    "To use FinBoy on your own, just send what you spend, like *chai 20*."
)
INVITE_OWN = "This is your own invitation. Send it to your family, and they join from their phone."
INVITE_IN_FUND = (
    "You're already in a Home Fund. To join this one, send *leave home fund* first, then tap the "
    "invitation again."
)


def named(name: str) -> str:
    return f"👍 They'll see *{name}*."


def joined_notice() -> str:
    """To the payer, as the approved `finboy_fund_joined` template says it."""
    return (
        "Your family has joined your Home Fund on FinBoy. When you send money home, tell me "
        "here, like: sent 50000 home"
    )


def payer_joined(name: str | None) -> str:
    """To the home that started the fund."""
    return (
        f"🏠 {name or 'The person who sends money'} has joined your Home Fund. Just send what you "
        "spend, like *fish 500*."
    )


# --- What's there ------------------------------------------------------------------------------

NOT_JOINED_PAYER = "⏳ Your family hasn't joined yet. You can send the invitation again."
NOT_JOINED_HOME = "⏳ The person who sends the money hasn't joined yet."
MONEY_SENT, SETTINGS = "➕ Money sent", "⚙️ Settings"


def status(
    *,
    added: int,
    spent: int,
    left: int,
    known: bool,
    days: int | None,
    low: bool,
    top: list[tuple[str, int]] | None,
    link: str | None = None,
) -> tuple[str, str]:
    """The Home Fund this month, and its spoken twin."""
    lines = ["🏠 *Home Fund*", f"💰 Added this month: {money(added)}"]
    lines.append(f"💸 Spent this month: {money(spent)}")
    if not known:
        lines.append("Nothing has been added yet.")
        speech = f"{spoken_money(spent, 'en')} spent this month. No money has been added yet."
    elif left < 0:
        lines.append(f"⚠️ {money(-left)} more spent than was sent")
        speech = f"{spoken_money(-left, 'en')} more was spent than was sent."
    else:
        lasts = f" · {lasts_value(days)}" if days is not None else ""
        lines.append(f"{'⚠️ Running low: ' if low else '🏠 Left: '}{money(left)}{lasts}")
        speech = f"{spoken_money(left, 'en')} is left in the Home Fund."
    if top:
        lines.append("🏷️ Most on: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    if link:
        lines.append(f"More: {link}")
    return "\n".join(lines), speech


def _days(count: int) -> str:
    return "1 day" if count == 1 else f"{count} days"


# --- Money sent home ---------------------------------------------------------------------------

ADD_ASK = "How many rupees did you send? Send just the number, like *50000*, or *2000 AED, 46000*."
RUPEES_ASK = "How many rupees did they get? Send just the number, like *46000*."
RUPEES_ASK_SPEECH = "How many rupees did they get?"


def _when(day: date) -> str:
    return "" if day == today_ist() else f"\n📅 {date_label(day)}"


def added(amount: int, left: int | None, foreign: str | None, day: date) -> tuple[str, str]:
    """`left` is None while the payer's side is paused."""
    note = f" ({foreign})" if foreign else ""
    text = f"✅ Added to the Home Fund: {money(amount)}{note}."
    speech = f"Added {spoken_money(amount, 'en')} to the Home Fund."
    if left is not None:
        text += f" {_left(left)}"
        speech += f" {_left_speech(left)}"
    return text + _when(day), speech


def _left(left: int) -> str:
    return f"Left: {money(left)}" if left >= 0 else f"{money(-left)} more spent than was sent"


def _left_speech(left: int) -> str:
    if left >= 0:
        return f"{spoken_money(left, 'en')} left."
    return f"{spoken_money(-left, 'en')} more was spent than was sent."


def same_money(name: str | None, amount: int, day: date) -> str:
    return (
        f"⚠️ {name or 'Your family'} already added {money(amount)} on {date_label(day)}. Is this "
        "the same money?"
    )


def same_as_mine(amount: int, day: date) -> str:
    return (
        f"⚠️ You already added {money(amount)} to the Home Fund on {date_label(day)}. Is this the "
        "same money?"
    )


SAME, BOTH = "Same money", "No, add it too"


def counted_once(left: int | None) -> str:
    return "👍 Counted once." + (f" {_left(left)}" if left is not None else "")


def topup_removed(amount: int, left: int | None) -> str:
    text = f"↩️ Taken out of the Home Fund: {money(amount)}."
    return text + (f" {_left(left)}" if left is not None else "")


TOPUP_AMOUNT_ASK = "What's the right amount in rupees? Send just the number."


def topup_fixed(amount: int, left: int | None) -> str:
    return f"✏️ Now {money(amount)}." + (f" {_left(left)}" if left is not None else "")


ENTRY_ASK_PAYER = "🏠 Did this go to the Home Fund?"


def entry_ask_home(name: str | None) -> str:
    if name is None:
        return "🏠 Is this money for the Home Fund?"
    return f"🏠 Is this from {name}, for the Home Fund?"


YES, NO = "✅ Yes", "❌ No"
ENTRY_KEPT = "👍 Okay, it stays as it is."

# --- After each entry at home ------------------------------------------------------------------


def left_line(left: int, spent: int, known: bool) -> tuple[str, str]:
    """The line under a saved entry, and how it is said."""
    if not known:
        return (
            f"🏠 Home Fund: {money(spent)} spent so far",
            f"{spoken_money(spent, 'en')} spent so far from the Home Fund.",
        )
    if left < 0:
        return (
            f"🏠 Home Fund: {money(-left)} more spent than was sent",
            f"The Home Fund has {spoken_money(-left, 'en')} more spent than was sent.",
        )
    return (
        f"🏠 Home Fund: {money(left)} left",
        f"{spoken_money(left, 'en')} left in the Home Fund.",
    )


# --- What FinBoy sends the payer by itself -------------------------------------------------------
# The approved templates say the same with the same values; their buttons have no emoji.

LOW_BUTTONS = ("Money sent", "Later")
LOW_LATER = "👍 Okay. When you send money, tell me here, like *sent 50000 home*."


def left_value(left: int) -> str:
    return money(left) if left >= 0 else f"₹0 ({money(-left)} more spent)"


def lasts_value(days: int | None) -> str:
    if days is None:
        return "not known yet"
    return f"about {_days(days)}" if days else "less than a day"


def low_message(left: int, days: int | None) -> str:
    lines = ["🏠 Your Home Fund is running low.", f"Left: *{left_value(left)}*"]
    return "\n".join(lines + ([f"May last: {lasts_value(days)}"] if days is not None else []))


def week_message(added: int, spent: int, left: int, biggest: str | None) -> str:
    lines = ["🏠 Your Home Fund this week", f"Added: {money(added)}", f"Spent: {money(spent)}"]
    lines.append(f"Left: *{left_value(left)}*")
    return "\n".join(lines + ([f"Most on: {label(biggest)}"] if biggest else []))


PRIVATE, USE_FUND = "🔒 Private", "🏠 Use Home Fund"
PRIVATE_LINE = "🔒 Private: not from the Home Fund"
PRIVATE_SPEECH = "Kept private."


def kept_private(name: str | None) -> str:
    return (
        "🔒 Kept private. It doesn't come out of the Home Fund, and "
        f"{name or 'the person who sends money'} can't see it."
    )


BACK_IN_FUND = "🏠 It's in the Home Fund again."
NOTHING_TO_HIDE = (
    "To keep something out of the Home Fund, add *personal* to it, like *shoes 900 personal*."
)
CASH = "🏧 Taking out cash isn't spending, so I saved nothing. Tell me when you spend it."
CASH_SPEECH = "Taking out cash isn't spending. Tell me when you spend it."
# While the payer's plan doesn't cover the home. No reason and no price.
FREE_FOR_YOU = "🏠 FinBoy is free for you. Just send what you spend, like *fish 500*."
TYPE_VOICE = "🎙️ Please type it for now, like *milk 200*."
TYPE_PHOTO = "📷 Please type it for now, like *medicine 450*."
TYPE_FILE = "📄 I can't read files here for now. Please type what you spend, like *milk 200*."

# --- Settings ----------------------------------------------------------------------------------

SETTINGS_ASK = "⚙️ What would you like to change?"
SETTINGS_OPEN, SETTINGS_SECTION = "Choose", "Home Fund"
ROW_LOW_OFF, ROW_LOW_ON = "Stop low messages", "Turn on low messages"
ROW_WEEK_OFF, ROW_WEEK_ON = "Stop weekly summary", "Turn on weekly summary"
ROW_LIMIT, ROW_INVITE = "Change the low limit", "Send an invitation"
ROW_NAME = "Change my name"
ROW_CLOSE, ROW_LEAVE = "Close the Home Fund", "Leave the Home Fund"
ROW_HIDE_TOTALS, ROW_SHARE_TOTALS = "Hide category totals", "Share category totals"
ROW_HIDE_ENTRIES, ROW_SHARE_ENTRIES = "Hide each entry", "Share each entry"
LOW_ON = "🔔 Okay. I'll tell you when the Home Fund runs low."
LOW_OFF = "🔕 Okay. No more messages when it runs low."
WEEK_ON = "🔔 Okay. You'll get a summary once a week."
WEEK_OFF = "🔕 Okay. No more weekly summaries."


def limit_ask(limit: int | None, automatic: bool) -> str:
    now = "" if limit is None else f"I tell you when less than {money(limit)} is left. "
    auto = "" if automatic else " Send *auto* to let me choose."
    return f"{now}Send a new limit in rupees, like *5000*.{auto}"


def limit_set(limit: int) -> str:
    return f"✅ I'll tell you when less than {money(limit)} is left."


LIMIT_AUTO = "✅ I'll tell you when about a fifth of the last money you sent is left."


def share_entries_ask(name: str | None) -> str:
    who = name or "the person who sends money"
    return (
        f"Share each entry with {who}? They'll see what it was for, the day and the amount. "
        "Private entries, your messages and your voice notes stay hidden."
    )


def share_totals_ask(name: str | None) -> str:
    who = name or "the person who sends money"
    return f"Share totals like groceries or bills with {who}? They won't see each thing you buy."


def hide_totals_ask(name: str | None) -> str:
    who = name or "The person who sends money"
    return (
        f"Hide totals like groceries or bills? {who} will still see what's added, spent and left."
    )


def hide_entries_ask(name: str | None) -> str:
    who = name or "The person who sends money"
    return f"Hide each entry? {who} will only see totals from now on."


SHARE, HIDE, KEEP = "Share", "Hide", "Leave as it is"
SHARED = "✅ Shared from now on."
HIDDEN = "🔒 Hidden from now on."
UNCHANGED = "👍 Okay, nothing changed."

# --- Leaving -----------------------------------------------------------------------------------


def close_ask(name: str | None) -> str:
    return (
        "Close the Home Fund? You won't see what's left at home any more. "
        f"{name or 'Your family'} keeps their own diary, and nothing is deleted."
    )


def leave_ask(name: str | None) -> str:
    return (
        f"Leave the Home Fund? {name or 'The person who sends money'} won't see anything from "
        "now on. You keep your diary."
    )


CLOSE, LEAVE, STAY = "Close it", "Leave", "Stay"
CLOSED = "✅ The Home Fund is closed. To start again, send *home fund*."


def left_fund(name: str | None) -> str:
    return (
        f"✅ You've left the Home Fund. {name or 'The person who sends money'} can't see anything "
        "any more. Your diary goes on as before."
    )


def ended(day: date, by: str) -> str:
    """Said once when the other person, or FinBoy's support, ended it."""
    if by == "admin":
        return f"🏠 The Home Fund was closed on {date_label(day)}."
    who = "Your family left" if by == "home" else "The person who sends money closed"
    return f"🏠 {who} the Home Fund on {date_label(day)}."


AGAIN_BELOW = "To start again, tap below."
AGAIN = "To start again, send *home fund*."


# --- Mentioned once ----------------------------------------------------------------------------

MENTION_PAYER = (
    "🏠 Do you send money home often? With a Home Fund, you and your family both see what's left."
)
MENTION_HOME = (
    "🏠 Does someone send you money for the home? With a Home Fund, they can see what's left "
    "without asking."
)
TELL_ME, NO_MENTION = "Tell me more", "No, thanks"
HELP_LINE = "🏠 Sending money home, or getting it? Send *home fund*."

# --- Only ever sent to the payer ---------------------------------------------------------------

START_CARD = (
    "*Home Fund: 30 days free 💛*\n\n"
    "See what's left any time, one summary a week, and a message when it runs low. Premium is "
    "included for you and your family.\n\n"
    "30 days free, then ₹299 a month or ₹2,999 a year. Cancel anytime. Your family never pays."
)
START_BUTTON = "Start 30 free days"


def paused_lead(entries: int) -> str:
    return (
        f"Your family has added {entries} things to the Home Fund. Start your free month to keep "
        "seeing what's left.\n\n"
    )


PAUSED = (
    "🏠 Your side of the Home Fund is paused. Nothing is deleted. Open Home Fund on finboy.io to "
    "continue."
)
STOPPED_LEAD = (
    "Your Home Fund is paused because its payment stopped. Nothing is deleted, and your family's "
    "diary goes on.\n\n"
)
RESTART_CARD = (
    "*Home Fund*\n\n"
    "See what's left any time, one summary a week, and a message when it runs low. Premium is "
    "included for you and your family.\n\n"
    "₹299 a month or ₹2,999 a year. Cancel anytime. Your family never pays."
)
RESTART_BUTTON = "Continue Home Fund"


def plan_on(price: int, day: str | None) -> str:
    text = "🏠 Your Home Fund is on, with Premium for you and your family."
    return text + (f" Next payment: {money(price)} on {day}." if day else "")


PLAN_ATTENTION = (
    "⚠️ There's a problem with your Home Fund payment. Open Plan on finboy.io to fix it."
)


def payment_failed(link: str) -> str:
    return (
        f"⚠️ Your Home Fund payment didn't go through. Open this to keep seeing what's left:\n{link}"
    )


def stop_autopay_ask(day: str | None) -> str:
    text = "Stop the Home Fund's AutoPay? Nothing more will be charged"
    return text + (f", and you'll see the fund until {day}." if day else ".")


AUTOPAY_STOPS = "\nIts AutoPay stops too, so nothing more is charged."
AUTOPAY_OFF = "\nIts AutoPay is off. Nothing more will be charged."
AUTOPAY_STOPPING = "\nI'm turning its AutoPay off. If that fails, I'll keep trying."
