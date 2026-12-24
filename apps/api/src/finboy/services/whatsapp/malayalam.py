"""Plain Malayalam copy for the WhatsApp money diary, mirroring `hindi.py` name for name.

Same rules as the Hindi copy: one idea per line, picture cues, buttons that say what they do,
amounts written the way they are said ("₹1,200"), and a spoken twin for every card. Speech
uses only Malayalam script ("ഫിൻബോയ്", not "FinBoy") so the Malayalam voice pronounces it
(docs/malayalam-round/contract.md).
"""

from datetime import date

from finboy.core.clock import today_ist
from finboy.services.assistant.language import money, spoken_money
from finboy.services.assistant.periods import whole_month
from finboy.services.money.budgets import BudgetStatus

MONTHS = (
    "ജനുവരി",
    "ഫെബ്രുവരി",
    "മാർച്ച്",
    "ഏപ്രിൽ",
    "മേയ്",
    "ജൂൺ",
    "ജൂലൈ",
    "ഓഗസ്റ്റ്",
    "സെപ്റ്റംബർ",
    "ഒക്ടോബർ",
    "നവംബർ",
    "ഡിസംബർ",
)
# "In December"; its last letter becomes ലെ for "of December".
_MONTHS_IN = (
    "ജനുവരിയിൽ",
    "ഫെബ്രുവരിയിൽ",
    "മാർച്ചിൽ",
    "ഏപ്രിലിൽ",
    "മേയിൽ",
    "ജൂണിൽ",
    "ജൂലൈയിൽ",
    "ഓഗസ്റ്റിൽ",
    "സെപ്റ്റംബറിൽ",
    "ഒക്ടോബറിൽ",
    "നവംബറിൽ",
    "ഡിസംബറിൽ",
)
CATEGORY = {
    "salary": "ശമ്പളം",
    "other_income": "മറ്റു വരുമാനം",
    "rent": "വാടക",
    "food_dining": "ഭക്ഷണം",
    "groceries": "പലചരക്ക്",
    "transport": "വണ്ടിക്കൂലി",
    "shopping": "ഷോപ്പിംഗ്",
    "utilities": "കറന്റ്, വെള്ളം, ഗ്യാസ്",
    "subscriptions": "സബ്സ്ക്രിപ്ഷൻ",
    "travel": "യാത്ര",
    "health": "മരുന്ന്, ചികിത്സ",
    "education": "പഠനം",
    "investments": "സമ്പാദ്യം",
    "loan_emi": "ലോൺ തവണ",
    "fees": "ഫീസ്",
    "transfer": "സ്വന്തം അക്കൗണ്ടിലേക്ക്",
    "farming": "കൃഷി",
    "livestock": "കന്നുകാലി",
    "phone_recharge": "മൊബൈൽ റീചാർജ്",
    "family_events": "കല്യാണം, ആഘോഷം",
    "work": "ജോലി",
    "friends": "സുഹൃത്തുക്കൾ",
    "remittance": "വീട്ടുകാരുടെ പണം",
    "wages": "കൂലി",
    "farm_sales": "വിളവ് വിൽപ്പന",
    "govt_benefit": "സർക്കാർ സഹായം",
    "other": "മറ്റുള്ളവ",
}

# Reply-button titles (Meta allows 20 characters; these stay under).
YES, CHANGE, NO = "✅ ശരിയാണ്", "✏️ മാറ്റുക", "❌ വേണ്ട"
UNDO = "↩️ തിരിച്ചെടുക്കുക"
PAID, LATER = "✅ അടച്ചു", "⏰ ഇതുവരെ ഇല്ല"
REMIND, AGAIN = "🔔 ഓർമ്മിപ്പിക്കൂ", "✅ അടുത്ത മാസവും"

# One task first (docs/ad-journey-round/contract.md); the month and budget hints follow the first
# saved entry (FIRST_SAVED).
WELCOME = (
    "നന്ദി! 🙏 ഇനി ചെലവുകൾ ഇവിടെ അയച്ചാൽ മതി.\n"
    "👉 അവസാനം എന്തിനാണ് പണം ചെലവാക്കിയത്? ഇതുപോലെ അയക്കൂ: *ചായ 20*\n"
    "🎤 അല്ലെങ്കിൽ പറഞ്ഞ് ഒരു വോയ്സ് നോട്ട് അയക്കൂ\n"
    "📸 ബില്ലിന്റെ ഫോട്ടോയോ UPI സ്ക്രീൻഷോട്ടോ ആവാം\n"
    "ഞാൻ ഉടനെ ചേർത്ത് കാണിച്ചുതരും ✅"
)
WELCOME_SPEECH = (
    "നന്ദി! അവസാനം എന്തിനാണ് പണം ചെലവാക്കിയത്? ചായ ഇരുപത് എന്നപോലെ അയക്കൂ, അല്ലെങ്കിൽ പറഞ്ഞാൽ മതി. ഞാൻ ഉടനെ ചേർക്കും."
)
# ഇതുവരെ ഒന്നും ചേർക്കാത്ത ഒരാൾ "ok", "hi" അല്ലെങ്കിൽ "ഇത് എങ്ങനെ" എന്ന് എഴുതുമ്പോൾ.
HOW_TO = (
    "നിങ്ങളുടെ പണത്തിന്റെ കണക്ക് ഞാൻ സൂക്ഷിക്കാം 📒\n"
    "👉 ചെലവ് അയച്ചാൽ മതി, ഉദാ. *ചായ 20*\n"
    "🎤 അല്ലെങ്കിൽ വോയ്സ് നോട്ടിൽ പറയൂ\n"
    "ഇന്നത്തെ ആകെ കാണാൻ എപ്പോഴും *ഇന്ന്* എന്ന് അയക്കൂ."
)
HOW_TO_SPEECH = "എന്ത് ചെലവാക്കി എന്ന് പറഞ്ഞാൽ മതി, ഉദാഹരണത്തിന് ചായ ഇരുപത്. കണക്ക് ഞാൻ സൂക്ഷിക്കാം."
FIRST_SAVED = "🎉 ആദ്യത്തെ കണക്ക് ചേർത്തു! ഇന്ന് വേറെ എന്തിനൊക്കെ ചെലവാക്കി?\nഇതുപോലെ അയക്കൂ, ഉദാ. *ബസ് 30*."
# "Add one more" on that first card (docs/day-two-round/contract.md).
ADD_MORE = "➕ ഒന്നുകൂടി ചേർക്കൂ"
ADD_MORE_REPLY = "✍️ വേറെ എന്തിനാണ് ചെലവാക്കിയത്? *ബസ് 30* എന്നപോലെ അയക്കൂ, അല്ലെങ്കിൽ പറയൂ."
ADD_MORE_SPEECH = "വേറെ എന്തിനാണ് ചെലവാക്കിയത്? ബസ് മുപ്പത് എന്നപോലെ അയക്കൂ, അല്ലെങ്കിൽ പറയൂ."
NEXT_SPEND = "അടുത്ത ചെലവ് എപ്പോൾ വേണമെങ്കിലും അയക്കൂ, ഉദാ. *ബസ് 30*."
NEXT_SPEND_SPEECH = "അടുത്ത ചെലവ് എപ്പോൾ വേണമെങ്കിലും അയക്കൂ, ഉദാഹരണത്തിന് ബസ് മുപ്പത്."
EXPIRED = "ഈ ബട്ടൺ ഇനി പ്രവർത്തിക്കില്ല. പുതിയ മെസേജ് അയക്കൂ."
CHANGED = "ഈ കണക്ക് ഇതിനകം മാറിയിട്ടുണ്ട്. പുതിയ മെസേജ് അയക്കൂ."
UNDO_REFUSED = "ഇനി തിരിച്ചെടുക്കാൻ പറ്റില്ല — അതിനുശേഷം മറ്റൊന്ന് മാറിയിട്ടുണ്ട്."
CHANGE_ASK = (
    "✏️ ഇപ്പോൾ {amount} എന്നാണ് ചേർത്തിരിക്കുന്നത്. ശരിയായ തുക അയക്കൂ, ഉദാ. 400.\n"
    "{amount} ശരിയാണെങ്കിൽ അടുത്ത ചെലവ് അയച്ചാൽ മതി."
)
CHANGE_ASK_SPEECH = "ശരിയായ തുക പറയൂ, ഉദാഹരണത്തിന് നാനൂറ്."
AMOUNT_UNCLEAR_PREFIX = "തുക മനസ്സിലായില്ല."
AMOUNT_UNCLEAR = f"{AMOUNT_UNCLEAR_PREFIX} തുക മാത്രം പറയൂ അല്ലെങ്കിൽ എഴുതൂ, ഉദാഹരണം: 400"
UNAVAILABLE = "ഇപ്പോൾ ഇത് നടന്നില്ല. കുറച്ചു കഴിഞ്ഞ് വീണ്ടും അയക്കൂ."
VOICE_UNCLEAR = "ശബ്ദം വ്യക്തമായില്ല. വീണ്ടും പറയൂ അല്ലെങ്കിൽ എഴുതൂ."
VOICE_DOWN = "🎤 ഇപ്പോൾ വോയ്സ് നോട്ട് കേൾക്കാൻ കഴിയുന്നില്ല. എഴുതി അയക്കൂ, ഉദാ. *ചായ 20*."
ADDED_SPEECH, NOT_ADDED_SPEECH = "ചേർത്തു.", "ചേർത്തില്ല."
REMEMBERED_SPEECH = "ഓർത്തുവച്ചു."
PAID_REPEAT_SPEECH = "ചേർത്തു. അടുത്ത മാസവും ഇതുതന്നെ അടയ്ക്കണോ?"
DUE_LABEL = "പണമടവ്"
STOP_REPLY = 'FinBoy മറുപടികൾ നിർത്തി. വീണ്ടും തുടങ്ങാൻ "തുടങ്ങുക" എന്ന് അയക്കൂ.'
START_REPLY = 'FinBoy വീണ്ടും തുടങ്ങി. പറഞ്ഞാൽ മതി, ഇങ്ങനെ: "പാൽക്കാരന് 500 കൊടുത്തു".'
LANGUAGE_CHOSEN = "മലയാളം തിരഞ്ഞെടുത്തു ✅\nചെലവ് ഇങ്ങനെ അയച്ചാൽ മതി: *ചായ 20* ✍️ അല്ലെങ്കിൽ ഒരു വോയ്സ് നോട്ട് 🎤"


def day_label(day: date, today: date) -> str:
    if day == today:
        return "ഇന്ന്"
    if (today - day).days == 1:
        return "ഇന്നലെ"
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
    verb = "കൊടുത്തു" if out else "കിട്ടി"
    lines = [f"{'💸' if out else '💰'} {money(amount_minor)} {verb}"]
    if counterparty:
        lines.append(f"👤 {counterparty}")
    lines += [f"📅 {when}", f"🏷️ {CATEGORY.get(category, CATEGORY['other'])}", "", "ശരിയാണോ?"]
    lines.append("ശരിയാണ് അമർത്തിയാൽ മാത്രമേ കണക്കിൽ ചേർക്കൂ.")
    speech = f"{spoken_money(amount_minor, 'ml')} {verb}"
    speech += f", {counterparty}" if counterparty else ""
    speech += f", {when}. ശരിയാണെങ്കിൽ ശരിയാണ് എന്ന് അമർത്തൂ."
    return "\n".join(lines), speech


def confirmed(amount_minor: int, out: bool, counterparty: str | None) -> str:
    who = f" · {counterparty}" if counterparty else ""
    return f"✅ ചേർത്തു: {money(amount_minor)} {'കൊടുത്തു' if out else 'കിട്ടി'}{who}"


REJECTED = "❌ ചേർത്തില്ല."
UNDONE = "↩️ തിരിച്ചെടുത്തു."

UNCLEAR = 'മനസ്സിലായില്ല. ഇങ്ങനെ പറയൂ:\n🎤 "പാൽക്കാരന് 500 കൊടുത്തു"\n🎤 "ഈ ആഴ്ച എത്ര ചെലവായി?"'
UNCLEAR_SPEECH = "മനസ്സിലായില്ല. ഇങ്ങനെ പറയൂ, പാൽക്കാരന് അഞ്ഞൂറ് രൂപ കൊടുത്തു."
AMOUNT_MISSING = "എത്ര രൂപ? തുക മാത്രം പറയൂ അല്ലെങ്കിൽ എഴുതൂ, ഉദാഹരണം: 500"
AMOUNT_MISSING_SPEECH = "എത്ര രൂപ? തുക മാത്രം പറയൂ."
NAMED_AMOUNT = "‘{item}’ എത്ര രൂപയാണ്? തുക മാത്രം അയയ്ക്കൂ, ഉദാഹരണത്തിന് 20."
NAMED_AMOUNT_SPEECH = "‘{item}’ എത്ര രൂപയാണ്? തുക മാത്രം പറയൂ."
HOLDING_SPEECH = "അത് ഞാൻ ചേർത്തിട്ടില്ല. കിട്ടിയതും ചെലവായതുമാണ് ഞാൻ എഴുതുന്നത്, കയ്യിലുള്ളത് അല്ല."
AMOUNT_FOR = "{amount} എന്തിനായിരുന്നു? പറയൂ അല്ലെങ്കിൽ എഴുതൂ, ഉദാഹരണം: ചായ"
AMOUNT_FOR_SPEECH = "{amount} എന്തിനായിരുന്നു? പറഞ്ഞാൽ മതി."
DUE_DAY_MISSING = 'ഏത് തീയതിക്കാണ് അടയ്ക്കേണ്ടത്? ഇങ്ങനെ പറയൂ: "ലോൺ തവണ 1200, എല്ലാ മാസവും 10-ാം തീയതി"'
DUE_DAY_MISSING_SPEECH = "ഏത് തീയതിക്കാണ് അടയ്ക്കേണ്ടത്? തീയതിയും ചേർത്ത് വീണ്ടും പറയൂ."
ALREADY = "✅ ഇത് ഇതിനകം നിങ്ങളുടെ കണക്കിലുണ്ട്."
BUSY = "കഴിഞ്ഞ മെസേജ് എഴുതിക്കൊണ്ടിരിക്കുകയാണ്. ഒരു മിനിറ്റ് കഴിഞ്ഞ് വീണ്ടും അയക്കൂ."
REMIND_ASK = "തീയതിക്ക് മുമ്പ് WhatsApp-ൽ ഓർമ്മിപ്പിക്കണോ?"
REMINDERS_ON = "🔔 ശരി, തീയതിക്ക് 2 ദിവസം മുമ്പും അന്നും ഓർമ്മിപ്പിക്കാം."


def date_label(day: date) -> str:
    """A date, with its year when that is not this year ("1 January 2027")."""
    year = f" {day.year}" if day.year != today_ist().year else ""
    return f"{day.day} {MONTHS[day.month - 1]}{year}"


def due_on(due: date) -> str:
    """A due's date, or that it has passed."""
    return date_label(due) if due >= today_ist() else f"{date_label(due)}-ന് അടയ്ക്കേണ്ടതായിരുന്നു"


def due_card(*, amount_minor: int, label: str, due: date) -> tuple[str, str]:
    """A spoken due, waiting for "ശരിയാണ്" before it counts or is reminded."""
    text = "\n".join(
        [
            f"📌 {money(amount_minor)} അടയ്ക്കണം",
            f"🏷️ {label}",
            f"📅 {due_on(due)}",
            "",
            "ശരിയാണോ?",
            "ശരിയാണ് അമർത്തിയാൽ മാത്രമേ ഓർത്തുവയ്ക്കൂ.",
        ]
    )
    speech = (
        f"{spoken_money(amount_minor, 'ml')}, {label}, {date_label(due)}-ന് അടയ്ക്കണം. "
        "ശരിയാണെങ്കിൽ ശരിയാണ് എന്ന് അമർത്തൂ."
    )
    return text, speech


def due_saved(amount_minor: int, label: str, due: date) -> str:
    return f"📌 ഓർത്തുവച്ചു: {money(amount_minor)} · {label} · {date_label(due)}"


REPEAT_ASK = "അടുത്ത മാസവും ഇതുതന്നെ അടയ്ക്കണോ?"
LATER_OK = "ശരി. അടച്ചുകഴിഞ്ഞാൽ മുകളിലെ ✅ അടച്ചു അമർത്തൂ."
ALREADY_PAID = "✅ ഇത് ഇതിനകം അടച്ചതാണ്."
OK = "ശരി."


def paid_done(amount_minor: int, label: str) -> str:
    return f"✅ {money(amount_minor)} അടച്ചു — {label} — കണക്കിൽ ചേർത്തു."


def due_notice(amount_minor: int, label: str, due: date, today: date) -> str:
    """A reminder card: what, how much and when, then the one thing to tap."""
    if due < today:
        when = f"📅 {date_label(due)}-ന് അടയ്ക്കേണ്ടതായിരുന്നു"
    else:
        relative = {0: "ഇന്ന്", 1: "നാളെ", 2: "മറ്റന്നാൾ"}.get((due - today).days)
        when = f"📅 {relative + ', ' if relative else ''}{date_label(due)} — അടയ്ക്കണം"
    lines = ["📌 ഓർമ്മപ്പെടുത്തൽ", f"{money(amount_minor)} · {label}", when]
    lines.append("അടച്ചെങ്കിൽ ✅ അമർത്തൂ.")
    return "\n".join(lines)


WEEK_EMPTY = 'ഈ ആഴ്ച ഇതുവരെ ഒന്നും ചേർത്തിട്ടില്ല.\nപറഞ്ഞാൽ മതി, ഇങ്ങനെ:\n🎤 "പാൽക്കാരന് 500 കൊടുത്തു"'
WEEK_EMPTY_SPEECH = "ഈ ആഴ്ച ഇതുവരെ ഒന്നും ചേർത്തിട്ടില്ല. പറഞ്ഞാൽ മതി, ഇങ്ങനെ, പാൽക്കാരന് അഞ്ഞൂറ് രൂപ കൊടുത്തു."


def week(
    *,
    income: int,
    outflow: int,
    top: list[tuple[str, int]],
    dues: list[tuple[int, str, date]],
    overdue: int,
    waiting: int,
) -> tuple[str, str]:
    """The reply to "കണക്ക്": this week's money in and out, where it went, what is due next."""
    lines = ["📒 ഈ ആഴ്ചത്തെ കണക്ക് (തിങ്കൾ മുതൽ ഇന്നുവരെ)", f"💰 വന്നത്: {money(income)}"]
    lines.append(f"💸 പോയത്: {money(outflow)}")
    names = [(CATEGORY.get(category, CATEGORY["other"]), amount) for category, amount in top]
    if names:
        lines.append("🏷️ കൂടുതൽ ചെലവായത്: " + " · ".join(f"{name} {money(a)}" for name, a in names))
    lines += [f"📌 വരാനുള്ളത്: {money(a)} · {label} · {date_label(day)}" for a, label, day in dues]
    if overdue:
        lines.append(f"⚠️ തീയതി കഴിഞ്ഞു, ഇനിയും അടയ്ക്കാനുള്ളത്: {money(overdue)}")
    if waiting:
        lines.append(f"⏳ {waiting} എണ്ണം ഇതുവരെ ചേർത്തിട്ടില്ല — അവയുടെ മെസേജിൽ ✅ ശരിയാണ് അമർത്തൂ.")
    speech = f"ഈ ആഴ്ച {spoken_money(income, 'ml')} വന്നു, {spoken_money(outflow, 'ml')} പോയി."
    if names:
        speech += f" ഏറ്റവും കൂടുതൽ ചെലവായത് {names[0][0]}."
    if dues:
        speech += f" ഉടനെ {spoken_money(sum(a for a, _, _ in dues), 'ml')} അടയ്ക്കാനുണ്ട്."
    return "\n".join(lines), speech


# Sign-up and sign-in (docs/signup-round/contract.md).
SIGN_IN_YES, CREATE_YES, LINK_YES = "✅ അതെ, ഞാനാണ്", "✅ അതെ, തുടങ്ങാം", "✅ അതെ, ബന്ധിപ്പിക്കൂ"
FULL = "ഇപ്പോൾ FinBoy-യിൽ സ്ഥലം നിറഞ്ഞു 🙏\nJOIN എന്ന് അയക്കൂ, സ്ഥലം ഒഴിയുമ്പോൾ ഞങ്ങൾ അറിയിക്കാം."
JOINED = "✅ നിങ്ങളുടെ പേര് ലിസ്റ്റിലുണ്ട്. സ്ഥലം ഒഴിയുമ്പോൾ ഇവിടെത്തന്നെ അറിയിക്കാം."
SIGNED_IN = "✅ കഴിഞ്ഞു. ഇനി ബ്രൗസറിലെ FinBoy-യിലേക്ക് തിരിച്ചുപോകൂ."
LINKED = "✅ ബന്ധിപ്പിച്ചു. ഇനി ബ്രൗസറിലെ FinBoy-യിലേക്ക് തിരിച്ചുപോകൂ."
LOGIN_DECLINED = "ശരി. ആരെയും സൈൻ ഇൻ ചെയ്തിട്ടില്ല."
LOGIN_EXPIRED = "ഈ കോഡിന്റെ സമയം കഴിഞ്ഞു. FinBoy വെബ്സൈറ്റിൽ വീണ്ടും തുടങ്ങൂ."
WEB_NOT_PILOT = "FinBoy വെബ്സൈറ്റ് പൈലറ്റിന്റെ ഭാഗമല്ല. ഇവിടെ WhatsApp-ൽ തന്നെ FinBoy ഉപയോഗിക്കുന്നത് തുടരൂ."
ALREADY_LINKED = "ഈ WhatsApp മറ്റൊരു FinBoy അക്കൗണ്ടുമായി ബന്ധിപ്പിച്ചതാണ്, അതുകൊണ്ട് ഇത് ബന്ധിപ്പിക്കാനാകില്ല."
USAGE_LIMIT = "ഇന്ന് നിങ്ങൾ FinBoy ഒരുപാട് ഉപയോഗിച്ചു 🙏 നാളെ വീണ്ടും ശ്രമിക്കൂ."
SAFETY = (
    "നിങ്ങൾ ഇപ്പോൾത്തന്നെ FinBoy വെബ്സൈറ്റിൽ ഇത് തുടങ്ങിയതാണെങ്കിൽ മാത്രം അതെ അമർത്തൂ. "
    "മറ്റാരെങ്കിലും തന്ന കോഡ് ഒരിക്കലും അയക്കരുത്."
)


def sign_in_card(device: str) -> str:
    return f"🔐 FinBoy-യിൽ സൈൻ ഇൻ ചെയ്യണോ? ({device})\n\n{SAFETY}"


def signup_card(device: str) -> str:
    return f"🔐 അക്കൗണ്ട് ഉണ്ടാക്കി സൈൻ ഇൻ ചെയ്യണോ? ({device})\n{SAFETY}"


def link_card(device: str) -> str:
    return f"🔗 ഈ WhatsApp നിങ്ങളുടെ FinBoy അക്കൗണ്ടുമായി ബന്ധിപ്പിക്കണോ? ({device})\n\n{SAFETY}"


# Saved at once (docs/money-manager-round/contract.md). Buttons and list menus stay within
# WhatsApp's limits: 20 characters for a button, 24 for a list row or section title.
AMOUNT, CATEGORY_BUTTON = "✏️ തുക", "🏷️ വിഭാഗം"
PUT_BACK, UNDO_ALL, FIX_ONE = "↩️ തിരികെ ചേർക്കൂ", "↩️ എല്ലാം മാറ്റൂ", "✏️ ഒന്ന് തിരുത്തൂ"
CHECKIN_YES, CHECKIN_NO = "🔔 മാസക്കണക്ക്", "🔕 മാസക്കണക്ക് വേണ്ട"
CATEGORY_OPEN, CATEGORY_SECTION = "വിഭാഗം മാറ്റൂ", "വിഭാഗങ്ങൾ"
FIX_OPEN, FIX_SECTION = "തിരഞ്ഞെടുക്കൂ", "ചേർത്തവ"
ASK_BIG = "💡 വലിയ തുകയാണ്, അതുകൊണ്ട് ഒന്ന് നോക്കി ഉറപ്പാക്കൂ.\n\n"
ASK_SAME = "⚠️ ഇത് നിങ്ങൾ മുമ്പേ ചേർത്തതുപോലെ തോന്നുന്നു.\n\n"
CATEGORY_ASK = "🏷️ ഏത് വിഭാഗം? ലിസ്റ്റിൽ നിന്ന് തിരഞ്ഞെടുക്കൂ, അല്ലെങ്കിൽ എഴുതൂ, ഉദാഹരണം: പലചരക്ക്"
FIX_ASK = "✏️ ഏതാണ് തിരുത്തേണ്ടത്?"
NOTHING_TO_FIX = "ഇവ ഇതിനകം മാറിയിട്ടുണ്ട്. പുതിയ മെസേജ് അയക്കൂ."
PUT_BACK_DONE = "↩️ തിരികെ ചേർത്തു."
AMOUNT_CHANGED = "✏️ തുക മാറ്റി."
REMOVED_SPEECH = "മാറ്റി."
TOTAL = "ആകെ ചെലവ്"


def label(category: str) -> str:
    return TOTAL if category == "total" else CATEGORY.get(category, CATEGORY["other"])


def budget_line(status: BudgetStatus) -> str:
    """🟢 പരിധിയുടെ 80%-ൽ താഴെ, 🟡 80% മുതൽ, 🔴 പരിധി കടന്നാൽ."""
    spent, limit = money(status.spent_minor), money(status.limit_minor)
    name = label(status.category)
    if status.level == "over":
        over = money(status.spent_minor - status.limit_minor)
        return f"🔴 {name}: {spent} / {limit} — ഈ മാസം {over} കൂടുതൽ"
    if status.level == "near":
        left = money(status.limit_minor - status.spent_minor)
        return f"🟡 {name}: {spent} / {limit} — ഈ മാസം {left} ബാക്കി"
    return f"🟢 {name}: {spent} / {limit} ഈ മാസം"


def _budget_speech(status: BudgetStatus | None) -> str:
    if status is None or status.level == "ok":
        return ""
    return " ബജറ്റ് കടന്നു." if status.level == "over" else " ബജറ്റ് തീരാറായി."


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
    """ചേർത്തത് (എഴുതി) അതിന്റെ ശബ്ദരൂപവും."""
    verb = "കൊടുത്തു" if out else "കിട്ടി"
    lines = [f"✅ ചേർത്തു: {money(amount_minor)} {verb}", f"🏷️ {own or label(category)}"]
    if counterparty:
        lines.append(f"👤 {counterparty}")
    lines.append(f"📅 {day_label(day, today)}")
    if budget is not None:
        lines.append(budget_line(budget))
    speech = f"ചേർത്തു. {spoken_money(amount_minor, 'ml')} {verb}"
    speech += f", {counterparty}." if counterparty else "."
    return "\n".join(lines), speech + _budget_speech(budget)


Item = tuple[int, bool, str | None, str]  # തുക, കൊടുത്തതോ, ആർക്ക്, വിഭാഗം


def entry_line(item: Item, own: str | None = None) -> str:
    """One entry of a list; `own` is the household's own category name for it."""
    amount, out, payee, category = item
    return f"• {money(amount)}{'' if out else ' കിട്ടി'} · {own or label(category)}" + (
        f" · {payee}" if payee else ""
    )


def saved_many(
    *, saved: list[Item], unsure: list[Item], budgets: list[BudgetStatus]
) -> tuple[str, str]:
    """ഒരു മെസേജിലെ പലതും: ചേർത്തവ, ഒന്ന് നോക്കേണ്ടവ."""
    lines = []
    if saved:
        total = sum(amount for amount, _, _, _ in saved)
        lines.append(f"✅ {len(saved)} എണ്ണം ചേർത്തു · {money(total)}")
        lines += [entry_line(item) for item in saved]
    if unsure:
        lines.append("⚠️ ഇതുവരെ ചേർത്തിട്ടില്ല — ✏️ ഒന്ന് തിരുത്തൂ വഴി നോക്കൂ:")
        lines += [entry_line(item) for item in unsure]
    lines += [budget_line(status) for status in budgets]
    speech = f"{len(saved)} എണ്ണം ചേർത്തു." if saved else ""
    if unsure:
        speech += f" {len(unsure)} എണ്ണം നോക്കാനുണ്ട്."
    return "\n".join(lines), speech.strip()


def removed(amount_minor: int, out: bool, counterparty: str | None) -> str:
    who = f" · {counterparty}" if counterparty else ""
    return f"↩️ മാറ്റി: {money(amount_minor)} {'കൊടുത്തു' if out else 'കിട്ടി'}{who}"


def flow(out: int, received: int) -> str:
    parts = [f"{money(out)} ചെലവ്"] if out else []
    return ", ".join(parts + ([f"{money(received)} കിട്ടി"] if received else []))


def removed_many(count: int, total_minor: int, received_minor: int = 0) -> str:
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    return f"↩️ {count} എണ്ണം മാറ്റി ({amount})."


def put_back_many(count: int, total_minor: int, received_minor: int = 0) -> str:
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    return f"↩️ {count} എണ്ണം തിരികെ ചേർത്തു ({amount})."


def clear_ask(count: int, total_minor: int, received_minor: int = 0) -> str:
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    entries = "എൻട്രി" if count == 1 else f"{count} എൻട്രികൾ"
    return f"🧹 ഇന്നത്തെ {entries} ({amount}) മാറ്റട്ടെ? ഒരു ദിവസത്തിനുള്ളിൽ തിരികെ ചേർക്കാം."


CLEAR_ASK_SPEECH = "ഇന്നത്തെ എൻട്രികളെല്ലാം മാറ്റട്ടെ?"
CLEAR_YES, CLEAR_NO = "എല്ലാം മാറ്റൂ", "വേണ്ട"
CLEAR_CHANGED = (
    "ഇതിനിടെ ഇന്നത്തെ എൻട്രികളിൽ മാറ്റം വന്നു, അതുകൊണ്ട് ഞാൻ ഒന്നും നീക്കിയില്ല. "
    "*ഇന്നത്തെ എൻട്രികൾ മാറ്റൂ* എന്ന് വീണ്ടും അയക്കൂ."
)
PUT_ALL_BACK = "↩️ തിരികെ ചേർക്കൂ"
LIST_EMPTY = "ആ സമയത്ത് എൻട്രികളൊന്നുമില്ല. എപ്പോൾ വേണമെങ്കിലും അയക്കൂ, ഉദാ. *ചായ 20*."
LIST_MORE = "…ഇനിയും {count} എണ്ണമുണ്ട്. എല്ലാം കാണാൻ *{excel}* എന്ന് അയക്കൂ."
LIST_WAITING = "⚠️ ഇതുവരെ കൂട്ടിയിട്ടില്ല"
LIST_SPEECH = "ഇതാ നിങ്ങളുടെ എൻട്രികൾ."


def category_changed(category: str, counterparty: str | None) -> str:
    text = f"🏷️ വിഭാഗം {label(category)} ആക്കി."
    return text + (f" ഇനി {counterparty} ഇതിൽത്തന്നെ ചേർക്കും." if counterparty else "")


TODAY_EMPTY = 'ഇന്ന് ഇതുവരെ ഒന്നും ചേർത്തിട്ടില്ല.\nഅയച്ചാൽ മതി, ഇങ്ങനെ:\n✍️ "ചായ 20, ഓട്ടോ 50"'
TODAY_EMPTY_SPEECH = "ഇന്ന് ഇതുവരെ ഒന്നും ചേർത്തിട്ടില്ല."


def today(*, income: int, outflow: int, count: int, top: list[tuple[str, int]]) -> tuple[str, str]:
    lines = ["📒 ഇന്നത്തെ കണക്ക്", f"💸 പോയത്: {money(outflow)} · {count} എണ്ണം"]
    if income:
        lines.append(f"💰 വന്നത്: {money(income)}")
    if top:
        lines.append("🏷️ " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"ഇന്ന് {spoken_money(outflow, 'ml')} പോയി."


def totals(
    *, today: int, week: int, month: int, income: int, top: list[tuple[str, int]]
) -> tuple[str, str]:
    """ "ആകെ", "എത്ര ചെലവായി": ഇന്ന്, ഈ ആഴ്ച, ഈ മാസം ഒരുമിച്ച് (docs/totals-round)."""
    lines = [
        "📒 ഇതുവരെയുള്ള ആകെ ചെലവ്",
        f"💸 ഇന്ന് {money(today)} · ഈ ആഴ്ച {money(week)} · ഈ മാസം {money(month)}",
    ]
    if income:
        lines.append(f"💰 ഈ മാസം വന്നത്: {money(income)}")
    if top:
        lines.append("🏷️ ഈ മാസം കൂടുതൽ: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"ഈ മാസം {spoken_money(month, 'ml')} പോയി."


def span_totals(
    *, title: str, spent: int, count: int, income: int, top: list[tuple[str, int]]
) -> tuple[str, str]:
    lines = [f"📒 {title} — കണക്ക്", f"💸 പോയത്: {money(spent)} · {count} എണ്ണം"]
    if income:
        lines.append(f"💰 വന്നത്: {money(income)}")
    if top:
        lines.append("🏷️ കൂടുതൽ: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"{title}: {spoken_money(spent, 'ml')} പോയി."


def category_totals(*, category: str, today: int, week: int, month: int) -> tuple[str, str]:
    """ "ഭക്ഷണം ആകെ എത്ര": ഒരു വിഭാഗം ഇന്ന്, ഈ ആഴ്ച, ഈ മാസം."""
    lines = [
        f"🏷️ {label(category)}",
        f"💸 ഇന്ന് {money(today)} · ഈ ആഴ്ച {money(week)} · ഈ മാസം {money(month)}",
    ]
    return "\n".join(lines), f"ഈ മാസം {label(category)}: {spoken_money(month, 'ml')} പോയി."


def category_span(*, category: str, title: str, spent: int, count: int) -> tuple[str, str]:
    lines = [f"🏷️ {label(category)} · {title}", f"💸 {money(spent)} · {count} എണ്ണം"]
    return "\n".join(lines), f"{title}, {label(category)}: {spoken_money(spent, 'ml')} പോയി."


def balance(
    *, income: int, spent: int, budget: BudgetStatus | None, title: str | None
) -> tuple[str, str]:
    when = f"{title} കാലയളവിൽ" if title else "ഈ മാസം"
    if budget is not None:
        left = budget.limit_minor - budget.spent_minor
        if left >= 0:
            return (
                f"🎯 ഈ മാസത്തെ ബജറ്റ് {money(budget.limit_minor)}: ബാക്കി {money(left)}\n"
                f"💸 ചെലവ്: {money(budget.spent_minor)}",
                f"ഈ മാസത്തെ ബജറ്റിൽ {spoken_money(left, 'ml')} ബാക്കിയുണ്ട്.",
            )
        return (
            f"⚠️ ഈ മാസത്തെ ബജറ്റ് {money(budget.limit_minor)}: {money(-left)} കവിഞ്ഞു\n"
            f"💸 ചെലവ്: {money(budget.spent_minor)}",
            f"ഈ മാസത്തെ ബജറ്റ് {spoken_money(-left, 'ml')} കവിഞ്ഞു.",
        )
    if income <= 0:
        return (
            f"🧮 {when} വരവ് ഒന്നും ചേർത്തിട്ടില്ല, അതുകൊണ്ട് ബാക്കി കണക്കാക്കാൻ പറ്റില്ല.\n"
            f"💸 ഇതുവരെ ചെലവ്: {money(spent)}\n"
            'വരവ് ഇങ്ങനെ ചേർക്കാം: "ശമ്പളം 30000"',
            f"ഇതുവരെ {spoken_money(spent, 'ml')} ചെലവായി.",
        )
    left = income - spent
    if left >= 0:
        head, spoken = f"🧮 {when} ബാക്കി: {money(left)}", f"{when} {spoken_money(left, 'ml')} ബാക്കി."
    else:
        head = f"⚠️ {when} വന്നതിനേക്കാൾ {money(-left)} കൂടുതൽ പോയി"
        spoken = f"വന്നതിനേക്കാൾ {spoken_money(-left, 'ml')} കൂടുതൽ പോയി."
    return (
        f"{head}\n💰 വന്നത് {money(income)} · 💸 പോയത് {money(spent)}\n"
        "ഇത് FinBoy-യിലെ കണക്കിൽ നിന്നാണ്, ബാങ്ക് ബാലൻസ് അല്ല.",
        spoken,
    )


def holding(amount: str | None) -> str:
    return (
        f"{f'ആ {amount}' if amount else 'അത്'} ഞാൻ ചേർത്തിട്ടില്ല. കിട്ടിയതും ചെലവായതുമാണ് FinBoy "
        "എഴുതുന്നത്, കയ്യിലുള്ളത് അല്ല. ഉദാ: *500 കിട്ടി* അല്ലെങ്കിൽ *ചായ 20*"
    )


def export_period(start: date, end: date) -> str:
    if whole_month(start, end):
        return f"{start.year} {_MONTHS_IN[start.month - 1]}"
    year = f" {start.year}" if start.year != end.year else ""
    return (
        f"{start.day} {MONTHS[start.month - 1]}{year} – "
        f"{end.day} {MONTHS[end.month - 1]} {end.year} വരെ"
    )


def export_ready(period: str, count: int) -> str:
    of = f"{period[:-1]}ലെ" if period.endswith("ൽ") else f"{period}യുള്ള"
    return f"📄 {of} നിങ്ങളുടെ എൻട്രികൾ: {count} എണ്ണം."


def export_empty(period: str) -> str:
    return f"{period} എൻട്രികളൊന്നുമില്ല. ഒന്ന് അയയ്ക്കൂ, ഉദാ: *ചായ 20*"


def day_line(total: int, count: int, top: tuple[str, int] | None) -> str:
    line = f"📊 ഇന്ന് ഇതുവരെ: {count} കാര്യങ്ങൾക്ക് {money(total)}."
    return line + (f" കൂടുതൽ {label(top[0])}: {money(top[1])}." if top else "")


MONTH_EMPTY = (
    "ഈ മാസം ഇതുവരെ ഒന്നും ചേർത്തിട്ടില്ല.\nഅയച്ചാൽ മതി, ഇങ്ങനെ:\n"
    '✍️ "ചായ 20, ഓട്ടോ 50"\n🎤 "പാൽക്കാരന് 500 കൊടുത്തു"\n📸 ബില്ലിന്റെ ഫോട്ടോ'
)
MONTH_EMPTY_SPEECH = "ഈ മാസം ഇതുവരെ ഒന്നും ചേർത്തിട്ടില്ല."
PLAN_HINT = '🎯 ബജറ്റ് വയ്ക്കാം: "ഭക്ഷണം ബജറ്റ് 5000" · സമ്പാദ്യം: "മാസം 5000 സമ്പാദിക്കണം"'


def goal_line(goal_minor: int, saved_minor: int, income_minor: int) -> str:
    if not income_minor:
        return (
            f'🎯 സമ്പാദ്യ ലക്ഷ്യം മാസം {money(goal_minor)} — കാണാൻ വരുമാനം ചേർക്കൂ, ഇങ്ങനെ: "ശമ്പളം 30000 കിട്ടി"'
        )
    if saved_minor >= goal_minor:
        return f"💚 സമ്പാദിച്ചത് {money(saved_minor)} — {money(goal_minor)} ലക്ഷ്യം എത്തി ✅"
    if saved_minor < 0:
        return f"💸 വരുമാനത്തേക്കാൾ {money(-saved_minor)} കൂടുതൽ ചെലവായി — ലക്ഷ്യം {money(goal_minor)}"
    gap = money(goal_minor - saved_minor)
    return f"🎯 സമ്പാദിച്ചത് {money(saved_minor)} / ലക്ഷ്യം {money(goal_minor)} — ഇനി {gap}"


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
    """ഈ മാസം ഇതുവരെ: വന്നത്, പോയത്, എവിടെ, ബജറ്റ്, സമ്പാദ്യ ലക്ഷ്യം, വരാനുള്ള ബില്ലുകൾ."""
    lines = [f"📒 {MONTHS[month - 1]} — ഇതുവരെയുള്ള കണക്ക്", f"💰 വന്നത്: {money(income)}"]
    lines.append(f"💸 പോയത്: {money(outflow)}")
    if top:
        lines.append("🏷️ കൂടുതൽ ചെലവായത്: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    lines += [budget_line(status) for status in budgets[:4]]
    if goal:
        lines.append(goal_line(goal, saved, income))
    elif not budgets:
        lines.append(PLAN_HINT)
    lines += [f"📌 വരാനുള്ളത്: {money(a)} · {name} · {date_label(day)}" for a, name, day in dues]
    if waiting:
        lines.append(f"⏳ {waiting} എണ്ണം നോക്കാനുണ്ട് — അവയുടെ മെസേജിൽ ✅ ശരിയാണ് അമർത്തൂ.")
    speech = f"ഈ മാസം {spoken_money(income, 'ml')} വന്നു, {spoken_money(outflow, 'ml')} പോയി."
    if any(status.level == "over" for status in budgets):
        speech += " ഒരു ബജറ്റ് കടന്നു."
    return "\n".join(lines), speech


def budget_set(status: BudgetStatus) -> str:
    return (
        f"🎯 ബജറ്റ് വച്ചു: {label(status.category)} മാസം {money(status.limit_minor)}.\n"
        + budget_line(status)
    )


def budget_removed(category: str) -> str:
    return f"🎯 ബജറ്റ് മാറ്റി: {label(category)}."


def goal_set(goal_minor: int) -> str:
    return f"🎯 സമ്പാദ്യ ലക്ഷ്യം വച്ചു: മാസം {money(goal_minor)}."


BUDGET_SET_SPEECH = "ബജറ്റ് വച്ചു."
GOAL_SET_SPEECH = "സമ്പാദ്യ ലക്ഷ്യം വച്ചു."
GOAL_REMOVED = "🎯 സമ്പാദ്യ ലക്ഷ്യം മാറ്റി."
CHECKIN_ASK = "🔔 എല്ലാ മാസവും 1-ാം തീയതി ഇതുപോലൊരു ചെറിയ കണക്ക് അയക്കട്ടെ?"
CHECKIN_ON = "🔔 ശരി. എല്ലാ മാസവും 1-ാം തീയതി കഴിഞ്ഞ മാസത്തെ കണക്ക് ഇവിടെ അയക്കാം."
CHECKIN_OFF = "🔕 ശരി, ഇനി മാസക്കണക്ക് അയക്കില്ല."

# FinBoy Premium (docs/subscription-round/contract.md). {link} കുടുംബത്തിന്റെ സ്വന്തം പേയ്മെന്റ് ലിങ്ക്.
PREMIUM_VOICE = (
    "🎙️ വോയ്സ് നോട്ട് FinBoy Premium-ന്റെ ഭാഗമാണ് (മാസം ₹99).\n"
    'എഴുതി അയക്കൂ — ഉദാ. "പാൽ 200" — അല്ലെങ്കിൽ Premium ഇവിടെ എടുക്കൂ:\n{link}'
)
PREMIUM_PHOTO = (
    "📷 ഫോട്ടോയും സ്ക്രീൻഷോട്ടും വായിക്കുന്നത് FinBoy Premium-ന്റെ ഭാഗമാണ് (മാസം ₹99).\n"
    'തുക എഴുതി അയക്കൂ — ഉദാ. "മരുന്ന് 450" — അല്ലെങ്കിൽ Premium ഇവിടെ എടുക്കൂ:\n{link}'
)
PREMIUM_STATEMENT = (
    "📄 സ്റ്റേറ്റ്മെന്റ് ചേർക്കുന്നത് FinBoy Premium-ന്റെ ഭാഗമാണ് (മാസം ₹99). Premium ഇവിടെ എടുക്കൂ:\n{link}"
)
PREMIUM_ASK = (
    "💬 ചോദ്യങ്ങൾക്കുള്ള മറുപടി FinBoy Premium-ന്റെ ഭാഗമാണ് (മാസം ₹99).\n"
    '"ഇന്ന്", "ഈ ആഴ്ച" അല്ലെങ്കിൽ "ഈ മാസം" അയക്കൂ — അവ സൗജന്യമാണ്. Premium ഇവിടെ എടുക്കൂ:\n{link}'
)
TRIAL_ENDING = (
    "⭐ നിങ്ങളുടെ സൗജന്യ Premium {days} ദിവസത്തിൽ തീരും. വോയ്സ് നോട്ടും ഫോട്ടോയും മറുപടികളും "
    "മാസം ₹99-ന് തുടരൂ:\n{link}"
)
TRIAL_LAST_DAY = "⭐ നിങ്ങളുടെ സൗജന്യ Premium ഇന്ന് തീരും. മാസം ₹99-ന് തുടരൂ:\n{link}"
TRIAL_OVER = (
    "നിങ്ങളുടെ സൗജന്യ Premium തീർന്നു. എഴുതി ചേർക്കുന്നതും ആകെ കണക്കും സൗജന്യമായി തുടരും. "
    "Premium വീണ്ടും മാസം ₹99-ന്:\n{link}"
)
RENEWAL_FAILED = "⚠️ FinBoy Premium പേയ്മെന്റ് നടന്നില്ല. Premium തുടരാൻ ഇവിടെ പണമടയ്ക്കൂ:\n{link}"

# Advisor round (docs/advisor-round/contract.md): memory and chat commands.
MEMORY_UPDATED = "📝 ഓർമ്മയിൽ സൂക്ഷിച്ചു"
GUIDES = "📚 FinBoy-യുടെ പണ ഗൈഡുകളിൽ നിന്ന്: {guides}"
WEB = "🔎 വെബിൽ നിന്ന്: {guides}"
MEMORY_OFF = '🧠 മെമ്മറി ഓഫാണ്. ഇനി നിങ്ങളെക്കുറിച്ച് ഒന്നും ഓർത്തുവെക്കില്ല.\nവീണ്ടും ഓണാക്കാൻ "മെമ്മറി ഓൺ" എന്ന് അയയ്ക്കൂ.'
MEMORY_ON = (
    "🧠 മെമ്മറി ഓണാണ്. നിങ്ങളുടെ ലക്ഷ്യങ്ങളും പദ്ധതികളും പോലെ ഉപകാരമുള്ളത് ഓർത്തുവെക്കും.\n"
    'നിർത്താൻ "മെമ്മറി ഓഫ്" എന്ന് അയയ്ക്കൂ.'
)
MEMORY_FORGOTTEN = "🗑️ ശരി. നിങ്ങളെക്കുറിച്ച് ഓർത്തുവെച്ചതെല്ലാം മറന്നു."
CHATS_CLEARED = "🗑️ ശരി. FinBoy-യുമായുള്ള നിങ്ങളുടെ ചാറ്റുകൾ മായ്ച്ചു."

# പ്രോആക്ടീവ് കോച്ച് (docs/advisor-round/contract.md, phase 3). ഓരോ വരിയും ഇമോജിയോ പുതിയ വരിയോ
# ഇല്ലാതെ: WhatsApp സന്ദേശം ഇമോജി ചേർക്കും, അംഗീകൃത ടെംപ്ലേറ്റ് വരിയെ ചുറ്റും, വെബ് അതുപോലെ കാണിക്കും.
COACH = {
    "budget_near": "{name}: {limit} ബജറ്റിൽ {spent} ചെലവായി, {left} ബാക്കി, മാസം തീരാൻ {days}.",
    "budget_over": "{name}: {spent} ചെലവായി, {limit} ബജറ്റിനേക്കാൾ {over} കൂടുതൽ, മാസം തീരാൻ ഇനിയും {days}.",
    "goal_behind": (
        "സമ്പാദ്യ ലക്ഷ്യം {goal}: ഈ മാസം ഇതുവരെ {kept} മാറ്റിവച്ചു, ഇനി {still} കൂടി വേണം, {days} ബാക്കി."
    ),
    "goal_reached": "സമ്പാദ്യ ലക്ഷ്യം {goal}: ഈ മാസം {kept} മാറ്റിവച്ചു, ലക്ഷ്യം എത്തി.",
    "due_soon": "{name}: {amount} {when} അടയ്ക്കണം.",
    "income_goal": "{amount} വന്നു ({name}). {goal} സമ്പാദ്യ ലക്ഷ്യം ഇന്നുതന്നെ മാറ്റിവച്ചാൽ സുരക്ഷിതമാകും.",
    "income_no_goal": (
        '{amount} വന്നു ({name}). ഒരു സമ്പാദ്യ ലക്ഷ്യം വയ്ക്കാൻ നല്ല ദിവസം, ഇങ്ങനെ: "മാസം 5000 സമ്പാദിക്കണം".'
    ),
    "unusual_payment": (
        "{name}: {date} {amount}. പതിവായി ഏകദേശം {usual} മാത്രം, ഇത് മൂന്നിരട്ടിയിലധികം. ഇത് ശരിയല്ലെങ്കിൽ "
        "FinBoy-ൽ തിരുത്താം."
    ),
    "new_regular": (
        "{name} ഇപ്പോൾ മാസംതോറുമുള്ള പണമടയ്ക്കലായി തോന്നുന്നു: മാസം ഏകദേശം {usual}, അടുത്തത് {next} ഓടെ. "
        "എല്ലാ മാസപ്പണമടയ്ക്കലും കൂടി മാസം {total}."
    ),
    "weekly_recap": "ഈ ആഴ്ച: വന്നത് {income}, പോയത് {outflow}.{most}{ahead}",
}
COACH_MOST = " കൂടുതൽ ചെലവായത് {top}."
COACH_AHEAD = " വരാനുള്ളത്: {date}, {name} {amount}."
COACH_WHEN = {0: "ഇന്ന്", 1: "നാളെ"}
COACH_ON_DATE = "{date}-ന്"
COACH_YES, COACH_NO = "🔔 അറിയിക്കൂ", "🔕 കോച്ച് നിർത്തൂ"
COACH_ASK = (
    "🔔 ബജറ്റ് തീരാറായാൽ, പണമടയ്ക്കേണ്ട ദിവസം അടുത്താൽ, പണം വന്നാൽ, ഞാൻ ഇവിടെ അറിയിക്കട്ടെ? ദിവസം "
    "ഒരു തവണയിൽ കൂടില്ല, രാത്രി ഒരിക്കലും ഇല്ല."
)
COACH_ON = (
    "🔔 ശരി. ശ്രദ്ധിക്കേണ്ട എന്തെങ്കിലും ഉണ്ടായാൽ ഞാൻ ഇവിടെ അറിയിക്കാം: ദിവസം ഒരു തവണയിൽ കൂടില്ല, "
    'രാവിലെ 8 മുതൽ രാത്രി 8 വരെ മാത്രം. നിർത്താൻ "കോച്ച് ഓഫ്" എന്ന് അയക്കൂ.'
)
COACH_OFF = '🔕 ശരി, ഇനി കോച്ച് സന്ദേശങ്ങൾ അയക്കില്ല. വീണ്ടും തുടങ്ങാൻ എപ്പോൾ വേണമെങ്കിലും "കോച്ച് ഓൺ" അയക്കൂ.'
COACH_TEMPLATE = (
    'FinBoy കോച്ച്: {line} സംസാരിക്കാൻ ഇവിടെ മറുപടി അയക്കൂ, ഈ സന്ദേശങ്ങൾ നിർത്താൻ "കോച്ച് ഓഫ്" എന്ന് അയക്കൂ.'
)


def days(count: int) -> str:
    return f"{count} ദിവസം"


# Dates and card replies (docs/whatsapp.md, "Dates and card replies").
FIX_DUE_ASK = "✏️ എന്താണ് മാറ്റേണ്ടത്? ശരിയായ തുകയോ തീയതിയോ പേരോ അയക്കൂ.\nഉദാഹരണം: 300 · ജനുവരി 5 · വാടക"
FIX_DUE_ASK_SPEECH = "ശരിയായ തുകയോ തീയതിയോ പേരോ പറയൂ."
FIX_RECORD_ASK = "✏️ എന്താണ് മാറ്റേണ്ടത്? ശരിയായ തുകയോ തീയതിയോ അയക്കൂ.\nഉദാഹരണം: 300 · ഇന്നലെ"
FIX_RECORD_ASK_SPEECH = "ശരിയായ തുകയോ തീയതിയോ പറയൂ."
FIX_UNCLEAR = (
    "മനസ്സിലായില്ല. ശരിയായ തുകയോ തീയതിയോ പേരോ അയക്കൂ, ഉദാഹരണം 300 അല്ലെങ്കിൽ ജനുവരി 5. "
    "അല്ലെങ്കിൽ കാർഡിൽ ❌ വേണ്ട അമർത്തൂ."
)
FIX_CANCELLED = "ശരി, ഒന്നും മാറ്റിയില്ല. മുകളിലെ കാർഡ് ഇപ്പോഴും പ്രവർത്തിക്കും."
CARD_WAITING = "മുകളിലെ കാർഡ് ഇപ്പോഴും ✅ അല്ലെങ്കിൽ ❌ കാത്തിരിക്കുന്നു."
WHAT_WRONG = (
    "എന്താണ് തെറ്റ്? ശരിയായ തുകയോ തീയതിയോ പേരോ അയക്കൂ, ഉദാഹരണം 300 അല്ലെങ്കിൽ ജനുവരി 5. ഒഴിവാക്കാൻ ❌ വേണ്ട അമർത്തൂ."
)
TAP_SAVED = "✅ ഇത് ഇതിനകം സേവ് ചെയ്തു."
TAP_DROPPED = "❌ ഇത് ഇതിനകം ഒഴിവാക്കി."
TAP_ANSWERED = "ഈ കാർഡിന് ഇതിനകം മറുപടി നൽകി."
TAP_REPLACED = "ഇതിന് പകരം പുതിയ കാർഡ് വന്നു. ഏറ്റവും പുതിയ കാർഡ് ഉപയോഗിക്കൂ."
TAP_OLD = "ഈ കാർഡ് ഇപ്പോൾ പഴയതാണ്. വീണ്ടും അയക്കൂ."
DATE_CHANGED = "📅 തീയതി മാറ്റി."
DUE_DATE_ASK = "ഏത് തീയതിക്കാണ് അടയ്ക്കേണ്ടത്? ഉദാഹരണം: ജനുവരി 5"
DUE_DATE_ASK_SPEECH = "ഏത് തീയതിക്കാണ് അടയ്ക്കേണ്ടത്?"
DUE_DAY_ASK = "{month}-ൽ ഏത് തീയതി? ഉദാഹരണം: {month} 5"
DUE_DATE_INVALID = "ആ തീയതി നിലവിലില്ല. ഏത് തീയതിക്കാണ് അടയ്ക്കേണ്ടത്? ഉദാഹരണം: ഫെബ്രുവരി 28"
DUE_DATE_FAR = "ആ തീയതി വളരെ ദൂരെയാണ്. ഏത് തീയതിക്കാണ് അടയ്ക്കേണ്ടത്? ഉദാഹരണം: ജനുവരി 5"
DUE_DATE_UNSURE = "രണ്ട് തീയതികൾ കണ്ടു. ഏത് തീയതിക്കാണ് അടയ്ക്കേണ്ടത്? ഉദാഹരണം: ജനുവരി 5"
DUE_REPLACED = "↩️ ഇത് നിങ്ങളുടെ മുമ്പത്തെ കാർഡിന് പകരമാണ്."
DUE_PENDING = "📌 ഇത് ഇതുവരെ ഉറപ്പിച്ചിട്ടില്ല:"
DUES_ONE_AT_A_TIME = "ആദ്യത്തേത് എടുത്തു. ബാക്കിയുള്ളവ ഓരോന്നായി അയക്കൂ."
DUE_ON_ITS_OWN = "അടയ്ക്കാനുള്ളത് വേറെ അയക്കൂ, ഉദാഹരണം: വാടക 5000, ജനുവരി 5-ന്."


def due_already(amount_minor: int, due: date) -> str:
    return f"⚠️ {money(amount_minor)} {date_label(due)}-ന് ഇതിനകം സേവ് ചെയ്തിട്ടുണ്ട്."


# Ask നിർദ്ദേശിച്ച മാറ്റങ്ങൾ (docs/advisor-edits-round/contract.md): ബട്ടൺ അമർത്തിയാൽ മാത്രം.
CHANGE_PAYMENTS = ("പേയ്മെന്റ്", "പേയ്മെന്റുകൾ")
CHANGE_OWN = "സ്വന്തം അക്കൗണ്ട്, ചെലവല്ല"
CHANGE_RENAME = "പുതിയ പേര്"
CHANGE_BUDGET = "{label} ബജറ്റ്"
CHANGE_GOAL = "സമ്പാദ്യ ലക്ഷ്യം"
CHANGE_MONTHLY = "മാസം {amount}"
CHANGE_REMOVED = "നീക്കും"
CHANGES_TITLE = "✏️ FinBoy-ക്ക് ഈ മാറ്റങ്ങൾ വരുത്താം:"
CHANGES_KEPT = "🔒 നിങ്ങൾ തന്നെ വച്ച {count} എണ്ണം അതുപോലെ തുടരും."
CHANGES_MORE = "+{count} കൂടി FinBoy വെബ്സൈറ്റിൽ."
CHANGES_ASK = "“മാറ്റുക” അമർത്തുന്നതുവരെ ഒന്നും മാറില്ല."
APPLY = "✅ മാറ്റുക {count}"
NOT_NOW = "❌ ഇപ്പോൾ വേണ്ട"
CHANGES_DECLINED = "👍 ശരി, ഒന്നും മാറ്റിയില്ല."
CHANGES_EXPIRED = "⌛ ഈ മാറ്റങ്ങളുടെ സമയം കഴിഞ്ഞു, ഒന്നും മാറ്റിയില്ല. FinBoy-യോട് വീണ്ടും ചോദിക്കൂ."
CHANGES_OFF = "Ask-ൽ നിന്നുള്ള മാറ്റങ്ങൾ ഇപ്പോൾ ഓഫാണ്. ഒന്നും മാറ്റിയില്ല."
CHANGES_UNDONE = "↩️ പഴയതുപോലെ ആക്കി."
CHANGES_UNDO_KEPT = "പിന്നീട് മാറ്റിയ {count} എണ്ണം അതുപോലെ തുടരും."


def changes_applied(count: int, remembered: bool) -> str:
    text = f"✅ കഴിഞ്ഞു: {count} മാറ്റങ്ങൾ വരുത്തി."
    return text + (" FinBoy ഈ പേരുകൾ ഓർത്തുവയ്ക്കും." if remembered else "")


def changes_applied_speech(count: int) -> str:
    return f"കഴിഞ്ഞു. {count} മാറ്റങ്ങൾ വരുത്തി."


AUTOPAY_HINT = "സൗജന്യ ട്രയലിന് ശേഷം FinBoy Premium മാസം ₹99."
AUTOPAY_INCLUDED = "നിങ്ങളുടെ കുടുംബത്തിന് Premium ഉൾപ്പെടുത്തിയിട്ടുണ്ട്."
AUTOPAY_BUTTON = "പണമടച്ച് തുടരൂ"
PAYMENT_PRICE = "FinBoy Premium മാസം ₹99."
AUTOPAY_SET = "സബ്സ്ക്രിപ്ഷൻ സജ്ജമായി. അടുത്ത ₹99 പേയ്മെന്റ് {date}-ന്."
AUTOPAY_ON = "സബ്സ്ക്രിപ്ഷൻ സജ്ജമായി. Razorpay പേയ്മെന്റ് സ്ഥിരീകരിക്കുമ്പോൾ പ്ലാൻ പുതുക്കും."
AUTOPAY_ATTENTION = "പേയ്മെന്റിൽ പ്രശ്നമുണ്ട്. സബ്സ്ക്രിപ്ഷൻ പരിശോധിക്കാൻ FinBoy-ൽ Plan തുറക്കൂ."
AUTOPAY_UNAVAILABLE = "പേയ്മെന്റുകൾ ഇപ്പോൾ ലഭ്യമല്ല."

# Stopping AutoPay (docs/safety-net-round/contract.md). Button titles hold at most 20 characters.
AUTOPAY_STOP_TRIAL = "AutoPay നിർത്തട്ടെ? പണം ഈടാക്കില്ല, {date} വരെ Premium സൗജന്യമായി തുടരും."
AUTOPAY_STOP_PAID = "AutoPay നിർത്തട്ടെ? ഇനി പണം ഈടാക്കില്ല, {date} വരെ Premium തുടരും."
AUTOPAY_STOP_NOW = "AutoPay നിർത്തട്ടെ? ഇനി പണം ഈടാക്കില്ല."
AUTOPAY_STOP_YES, AUTOPAY_STOP_NO = "അതെ, നിർത്തൂ", "തുടരട്ടെ"
AUTOPAY_STOPPED = "✅ AutoPay നിർത്തി. ഇനി പണം ഈടാക്കില്ല. നിങ്ങളുടെ കണക്കുകൾ ഇവിടെത്തന്നെ ഉണ്ടാകും."
AUTOPAY_KEPT = "👍 AutoPay തുടരും."
AUTOPAY_NOT_ON = "AutoPay ഓൺ അല്ല, അതുകൊണ്ട് പണം ഈടാക്കില്ല."
AUTOPAY_NOT_STOPPED = (
    "⚠️ ഇപ്പോൾ AutoPay നിർത്താൻ കഴിഞ്ഞില്ല, അത് ഇപ്പോഴും ഓണാണ്. "
    "കുറച്ചു മിനിറ്റ് കഴിഞ്ഞ് *autopay നിർത്തൂ* എന്ന് വീണ്ടും അയക്കൂ."
)
AUTOPAY_AFTER_STOP = "AutoPay ഇപ്പോഴും ഓണാണ്. അതും നിർത്താൻ *autopay നിർത്തൂ* എന്ന് അയക്കൂ."


# The evening check-in (docs/evening-round/contract.md), as in english.py.
EVENING_ASK = "🔔 ദിവസത്തെ ചെലവ് ചേർക്കാൻ രാത്രി 8 മണിക്ക് ഓർമ്മിപ്പിക്കട്ടെ?"
EVENING_YES, EVENING_NO = "🔔 ശരി, 8 മണിക്ക്", "വേണ്ട, നന്ദി"
EVENING_ON = (
    "🔔 ശരി. നിങ്ങൾ എനിക്ക് ഒന്നും അയയ്ക്കാത്ത ദിവസങ്ങളിൽ ഏകദേശം 8 മണിക്ക് ഞാൻ ചോദിക്കും.\n"
    'നിർത്താൻ "ഓർമ്മപ്പെടുത്തൽ ഓഫ്" എന്ന് അയയ്ക്കൂ.'
)
EVENING_DECLINED = '👍 ശരി. ഓർമ്മിപ്പിക്കണമെങ്കിൽ എപ്പോൾ വേണമെങ്കിലും "ഓർമ്മപ്പെടുത്തൽ ഓൺ" എന്ന് അയയ്ക്കൂ.'
EVENING_OFF = "🔕 ശരി, ഇനി വൈകുന്നേരം ഓർമ്മിപ്പിക്കില്ല."
EVENING_ADD, EVENING_NOTHING, EVENING_STOP = "ഇപ്പോൾ ചേർക്കാം", "ഇന്ന് ഒന്നുമില്ല", "ഇനി വേണ്ട"
EVENING_ADD_REPLY = "✍️ അയച്ചോളൂ, *ചായ 20* എന്നപോലെ, അല്ലെങ്കിൽ വോയ്സ് നോട്ടായി."
EVENING_NOTHING_REPLY = "👍 ശരി. നാളെ കാണാം!"
WEEK_LESS, WEEK_MORE, WEEK_SAME = "{amount} കുറവ്", "{amount} കൂടുതൽ", "അത്ര തന്നെ"


EVENING_DAILY = "🔔 ദിവസവും ചോദിക്കൂ"
FIRST_EVENING_ASK = "🌙 ഇന്ന് എന്തിനൊക്കെ ചെലവാക്കി? *ചായ 20* എന്നപോലെ അയക്കൂ, അല്ലെങ്കിൽ പറയൂ."


def first_evening(total: int, count: int) -> str:
    things = "കാര്യത്തിന്" if count == 1 else "കാര്യങ്ങൾക്ക്"
    return f"🌙 ഇന്ന് ഇതുവരെ: {count} {things} {money(total)}. ഇന്ന് വേറെ എന്തെങ്കിലും ചെലവുണ്ടോ?"


def evening(spent: str) -> str:
    return (
        "നമസ്കാരം 👋 നിങ്ങൾ ആവശ്യപ്പെട്ടതുപോലെ FinBoy-യുടെ വൈകുന്നേരത്തെ ഓർമ്മപ്പെടുത്തൽ.\n"
        f"ഈ മാസം ഇതുവരെ {spent} ചെലവായി.\n"
        "ഇന്നത്തെ എന്തെങ്കിലും ചേർക്കാനുണ്ടോ? *ചായ 20* എന്നപോലെ അയച്ചാൽ മതി."
    )


def weekly(spent: str, category: str, amount: str, change: str) -> str:
    return (
        "നിങ്ങളുടെ FinBoy ആഴ്ച 📒\n"
        f"ഈ ആഴ്ച ചെലവ്: {spent}\n"
        f"ഏറ്റവും കൂടുതൽ {category}: {amount}\n"
        f"കഴിഞ്ഞ ആഴ്ചയുമായി നോക്കുമ്പോൾ: {change}\n"
        "ഇന്നത്തെ എന്തെങ്കിലും ചേർക്കാനുണ്ടോ? *ചായ 20* എന്നപോലെ അയച്ചാൽ മതി."
    )


AUTOPAY_TRIAL_ENDED = "സൗജന്യ ട്രയൽ കഴിഞ്ഞു. 💛"
TRIAL_CHECKOUT_BODY = (
    AUTOPAY_TRIAL_ENDED + "\n\n"
    "ചെലവുകൾ രേഖപ്പെടുത്താനും പണം കൈകാര്യം ചെയ്യാനും WhatsApp-ൽ തന്നെ തുടരൂ.\n\n"
    "*FinBoy Premium — മാസം ₹99*"
)
TRIAL_CHECKOUT_BUTTON = "പ്രീമിയം നേടൂ"
AUTOPAY_DIARY_PAUSED = (
    "Premium വീണ്ടും സജീവമാകുന്നത് വരെ നിങ്ങളുടെ WhatsApp ഡയറി താൽക്കാലികമായി നിർത്തിയിരിക്കുന്നു."
)
AUTOPAY_WELCOME = "WhatsApp ഡയറി 30 ദിവസം സൗജന്യം. തുടർന്ന് ഇവിടെ തുടരാൻ Premium മാസം ₹99."

START_TRIAL_BUTTON = "സൗജന്യ ട്രയൽ തുടങ്ങൂ"
START_TRIAL_MESSAGE = (
    "*FinBoy Premium 30 ദിവസം സൗജന്യമായി പരീക്ഷിക്കൂ 💛*\n\n"
    "ചെലവുകൾ രേഖപ്പെടുത്തൂ, പണം എവിടെയാണ് ചെലവാകുന്നതെന്ന് മനസ്സിലാക്കൂ, പണം കൈകാര്യം ചെയ്യൂ "
    "— എല്ലാം ഇവിടെ WhatsApp-ൽ.\n\n"
    "30 ദിവസം സൗജന്യം, തുടർന്ന് മാസം ₹99. എപ്പോൾ വേണമെങ്കിലും റദ്ദാക്കാം.\n\n"
    "പേയ്മെന്റ് പരിശോധിക്കാൻ ₹5 ഈടാക്കിയേക്കാം. ആ തുക തിരികെ നൽകും."
)

# A WhatsApp signup's free entries before its trial (docs/whatsapp.md): typed or spoken, so this
# welcome leaves out photos, which wait for the trial.
WELCOME_BEFORE_TRIAL = (
    "നന്ദി! 🙏 ഇനി ചെലവുകൾ ഇവിടെ അയച്ചാൽ മതി.\n"
    "👉 അവസാനം എന്തിനാണ് പണം ചെലവാക്കിയത്? ഇതുപോലെ അയക്കൂ: *ചായ 20*\n"
    "🎤 അല്ലെങ്കിൽ പറഞ്ഞ് ഒരു വോയ്സ് നോട്ട് അയക്കൂ\n"
    "ഞാൻ ഉടനെ ചേർത്ത് കാണിച്ചുതരും ✅"
)
FREE_ENTRIES_USED = "സൗജന്യമായി ചേർക്കാവുന്ന കണക്കുകൾ കഴിഞ്ഞു. സൗജന്യ ട്രയൽ തുടങ്ങിയ ശേഷം ഇത് വീണ്ടും അയക്കൂ."
FREE_ENTRIES_PHOTO = "📷 സൗജന്യ ട്രയൽ തുടങ്ങിയാൽ ഫോട്ടോ വായിക്കും. ഇപ്പോൾ എഴുതിയോ പറഞ്ഞോ അയക്കൂ, ഉദാ. *ചായ 20*."

# Personal categories (docs/personal-categories/contract.md).
CATEGORY_OWN_HINT = "ലിസ്റ്റിൽ ഇല്ലേ? ഒരു പേര് എഴുതൂ, ഉദാഹരണം: കുറി"
PERSONAL_TIP = (
    "💡 ടിപ്പ്: സ്ഥിരമായി പണം കൊടുക്കുന്ന കാര്യങ്ങൾക്കാണ് സ്വന്തം വിഭാഗം നല്ലത്, ഉദാഹരണം "
    "കുറി, ജോലിക്കാരി; ഒറ്റത്തവണ കടകൾക്ക് വേണ്ട."
)
GROUP_OPEN, GROUP_SECTION = "ഗ്രൂപ്പ്", "ഗ്രൂപ്പുകൾ"
NOT_A_CATEGORY = "✖️ വിഭാഗം അല്ല"
DROP_OPEN, DROP_SECTION = "ഒന്ന് മാറ്റൂ", "നിങ്ങളുടെ വിഭാഗങ്ങൾ"


def personal_saved(name: str, group: str) -> str:
    return f"🏷️ {name} ആയി ചേർത്തു, ഇപ്പോൾ {group} എന്നതിൽ കണക്കാക്കുന്നു."


def group_ask(name: str) -> str:
    return f"{name} ഏത് ഗ്രൂപ്പിൽ കണക്കാക്കണം?"


def group_set(name: str, group: str) -> str:
    return f"🏷️ {name} ഇനി {group} എന്നതിൽ കണക്കാക്കും."


def not_a_category(name: str, group: str) -> str:
    return f"ശരി, {name} ഒരു വിഭാഗം അല്ല. എൻട്രി {group} എന്നതിൽത്തന്നെ."


def group_expired(name: str, group: str) -> str:
    return f"ഈ ചോദ്യത്തിന്റെ സമയം കഴിഞ്ഞു. {name} ഇപ്പോഴും {group} എന്നതിലാണ്; വെബ്സൈറ്റിൽ മാറ്റാം."


def cap_reached(name: str) -> str:
    return f"നിങ്ങൾക്ക് 10 സ്വന്തം വിഭാഗങ്ങളുണ്ട്. ഒന്ന് മാറ്റാൻ ടാപ്പ് ചെയ്യൂ, പകരം {name} ചേർക്കാം."


def dropped(name: str) -> str:
    return f"🗑️ {name} മാറ്റി."


def dropped_retype(name: str) -> str:
    return f"🗑️ {name} മാറ്റി. വീണ്ടും വിഭാഗം ബട്ടൺ അമർത്തി പുതിയ പേര് എഴുതൂ."


def personal_changed(name: str, counterparty: str | None) -> str:
    text = f"🏷️ വിഭാഗം {name} ആക്കി."
    return text + (f" ഇനി {counterparty} എന്നതും ഇതിൽത്തന്നെ ചേർക്കും." if counterparty else "")
