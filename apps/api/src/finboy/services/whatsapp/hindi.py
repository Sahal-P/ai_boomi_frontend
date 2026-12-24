"""Plain Hindi copy for pilot households: one idea per line, picture cues, and a spoken twin.

Written for people who may not read comfortably: every card is also read aloud, buttons say
what they do, and amounts appear the way they are said ("₹1,200"). Speech uses only native
script ("फ़िनबॉय", not "FinBoy") so Hindi voices pronounce it.
"""

from datetime import date

from finboy.core.clock import today_ist
from finboy.services.assistant.language import money, spoken_money
from finboy.services.assistant.periods import whole_month
from finboy.services.money.budgets import BudgetStatus

MONTHS = (
    "जनवरी",
    "फ़रवरी",
    "मार्च",
    "अप्रैल",
    "मई",
    "जून",
    "जुलाई",
    "अगस्त",
    "सितंबर",
    "अक्टूबर",
    "नवंबर",
    "दिसंबर",
)
CATEGORY = {
    "salary": "तनख़्वाह",
    "other_income": "दूसरी आमदनी",
    "rent": "किराया",
    "food_dining": "खाना-पीना",
    "groceries": "राशन-किराना",
    "transport": "आना-जाना",
    "shopping": "ख़रीदारी",
    "utilities": "बिजली-पानी",
    "subscriptions": "सदस्यता",
    "travel": "यात्रा",
    "health": "दवा-इलाज",
    "education": "पढ़ाई",
    "investments": "बचत",
    "loan_emi": "कर्ज़ की किस्त",
    "fees": "फ़ीस",
    "transfer": "अपने खाते में",
    "farming": "खेती",
    "livestock": "पशु",
    "phone_recharge": "मोबाइल रिचार्ज",
    "family_events": "शादी-त्योहार",
    "work": "काम",
    "friends": "दोस्त और घूमना",
    "remittance": "परिवार का पैसा",
    "wages": "मज़दूरी",
    "farm_sales": "फ़सल-दूध की बिक्री",
    "govt_benefit": "सरकारी पैसा",
    "other": "दूसरा",
}

# Reply-button titles (Meta allows 20 characters; these stay well under).
YES, CHANGE, NO = "✅ हाँ, सही", "✏️ बदलें", "❌ नहीं"
UNDO = "↩️ वापस लें"
PAID, LATER = "✅ भर दिया", "⏰ अभी नहीं"
REMIND, AGAIN = "🔔 हाँ, याद दिलाएँ", "✅ हाँ, अगले महीने"

# One task first (docs/ad-journey-round/contract.md); the month and budget hints follow the first
# saved entry (FIRST_SAVED).
WELCOME = (
    "धन्यवाद! 🙏 अब जो भी खर्च हो, बस यहाँ भेज दीजिए।\n"
    "👉 आख़िरी बार किस पर खर्च किया? ऐसे भेजिए: *चाय 20*\n"
    "🎤 या बोलकर वॉइस नोट भेजिए\n"
    "📸 बिल की फ़ोटो या UPI स्क्रीनशॉट भी चलेगा\n"
    "मैं तुरंत जोड़कर दिखा दूँगा ✅"
)
WELCOME_SPEECH = (
    "धन्यवाद! आख़िरी बार किस पर खर्च किया? चाय बीस की तरह भेजिए, या बोलकर बताइए। मैं तुरंत जोड़ दूँगा।"
)
# कोई नया, जिसने अभी कुछ नहीं जोड़ा और "ok", "hi" या "यह कैसे काम करता है" लिखा।
HOW_TO = (
    "मैं आपके पैसों का हिसाब रखता हूँ 📒\n"
    "👉 बस खर्च भेजिए, जैसे *चाय 20*\n"
    "🎤 या वॉइस नोट में बोल दीजिए\n"
    "आज का कुल देखने के लिए कभी भी *आज* भेजिए।"
)
HOW_TO_SPEECH = "बस बताइए क्या खर्च किया, जैसे चाय बीस। हिसाब मैं रखूँगा।"
FIRST_SAVED = (
    "🎉 पहला हिसाब जुड़ गया! आज और किस पर खर्च किया?\n"
    # "बस 30" would read as "just 30", an amount on its own, so the example is an auto.
    "ऐसे ही भेजिए, जैसे *ऑटो 30*।"
)
# "Add one more" on that first card (docs/day-two-round/contract.md).
ADD_MORE = "➕ एक और जोड़ें"
ADD_MORE_REPLY = "✍️ और किस पर खर्च किया? *ऑटो 30* की तरह लिखिए, या बोलकर भेजिए।"
ADD_MORE_SPEECH = "और किस पर खर्च किया? लिखिए या बोलिए, जैसे ऑटो तीस।"
NEXT_SPEND = "अगला खर्च जब चाहें भेजिए, जैसे *ऑटो 30*।"
NEXT_SPEND_SPEECH = "अगला खर्च जब चाहें भेजिए, जैसे ऑटो तीस।"
EXPIRED = "यह बटन अब काम नहीं करता। नया संदेश भेजिए।"
CHANGED = "यह हिसाब पहले ही बदल चुका है। नया संदेश भेजिए।"
UNDO_REFUSED = "अब वापस नहीं हो सकता — उसके बाद कुछ और बदल चुका है।"
CHANGE_ASK = "✏️ अभी {amount} लिखा है। सही रकम भेजिए, जैसे 400।\n{amount} सही है तो अगला खर्च भेज दीजिए।"
CHANGE_ASK_SPEECH = "सही रकम बोलिए, जैसे चार सौ।"
AMOUNT_UNCLEAR_PREFIX = "रकम समझ नहीं आई।"
AMOUNT_UNCLEAR = f"{AMOUNT_UNCLEAR_PREFIX} सिर्फ़ रकम बोलिए या लिखिए, जैसे: 400"
UNAVAILABLE = "अभी यह नहीं हो पाया। थोड़ी देर बाद फिर भेजिए।"
VOICE_UNCLEAR = "आवाज़ साफ़ नहीं आई। फिर से बोलिए या लिखिए।"
VOICE_DOWN = "🎤 अभी वॉइस नोट नहीं सुन पा रहा हूँ। लिखकर भेजिए, जैसे *चाय 20*।"
ADDED_SPEECH, NOT_ADDED_SPEECH = "जोड़ दिया।", "नहीं जोड़ा।"
REMEMBERED_SPEECH = "याद रख लिया।"
PAID_REPEAT_SPEECH = "जोड़ दिया। अगले महीने भी यही देना है?"
DUE_LABEL = "भुगतान"
STOP_REPLY = 'FinBoy के जवाब बंद कर दिए। फिर से शुरू करने के लिए "शुरू" लिखिए।'
START_REPLY = 'FinBoy फिर से शुरू हो गया। बोलकर बताइए, जैसे: "दूधवाले को 500 दिए"।'
LANGUAGE_CHOSEN = "हिंदी चुन ली ✅\nखर्च ऐसे भेजिए: *चाय 20* ✍️ या वॉइस नोट 🎤"


def day_label(day: date, today: date) -> str:
    if day == today:
        return "आज"
    if (today - day).days == 1:
        return "कल"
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
    verb = "दिए" if out else "मिले"
    lines = [f"{'💸' if out else '💰'} {money(amount_minor)} {verb}"]
    if counterparty:
        lines.append(f"👤 {counterparty}")
    lines += [f"📅 {when}", f"🏷️ {CATEGORY.get(category, CATEGORY['other'])}", "", "सही है?"]
    lines.append("हाँ दबाने पर ही हिसाब में जुड़ेगा।")
    speech = f"{spoken_money(amount_minor, 'hi')} {verb}"
    speech += f", {counterparty}" if counterparty else ""
    speech += f", {when}। सही है तो हाँ दबाइए।"
    return "\n".join(lines), speech


def confirmed(amount_minor: int, out: bool, counterparty: str | None) -> str:
    who = f" · {counterparty}" if counterparty else ""
    return f"✅ जोड़ दिया: {money(amount_minor)} {'दिए' if out else 'मिले'}{who}"


REJECTED = "❌ नहीं जोड़ा।"
UNDONE = "↩️ वापस ले लिया।"

UNCLEAR = 'समझ नहीं आया। ऐसे बोलिए:\n🎤 "दूधवाले को 500 दिए"\n🎤 "इस हफ़्ते कितना खर्च हुआ?"'
UNCLEAR_SPEECH = "समझ नहीं आया। ऐसे बोलिए, दूधवाले को पाँच सौ दिए।"
AMOUNT_MISSING = "कितने रुपये? सिर्फ़ रकम बोलिए या लिखिए, जैसे: 500"
AMOUNT_MISSING_SPEECH = "कितने रुपये? सिर्फ़ रकम बोलिए।"
NAMED_AMOUNT = "‘{item}’ की रकम कितनी है? सिर्फ़ रकम भेजिए, जैसे 20।"
NAMED_AMOUNT_SPEECH = "‘{item}’ की रकम कितनी है? सिर्फ़ रकम बोलिए।"
HOLDING_SPEECH = "मैंने यह नहीं जोड़ा। मैं मिला और खर्च हुआ पैसा लिखता हूँ, हाथ में कितना है यह नहीं।"
AMOUNT_FOR = "{amount} किस चीज़ के थे? बोलिए या लिखिए, जैसे: चाय"
AMOUNT_FOR_SPEECH = "{amount} किस चीज़ के थे? बस बोलिए।"
DUE_DAY_MISSING = 'किस तारीख को देना है? ऐसे बोलिए: "समूह की किस्त 1200, हर महीने 10 तारीख"'
DUE_DAY_MISSING_SPEECH = "किस तारीख को देना है? तारीख के साथ फिर से बोलिए।"
ALREADY = "✅ यह पहले से आपके हिसाब में है।"
BUSY = "अभी पिछला संदेश लिखा जा रहा है। एक मिनट बाद फिर भेजिए।"
REMIND_ASK = "क्या तारीख से पहले WhatsApp पर याद दिलाऊँ?"
REMINDERS_ON = "🔔 ठीक है, तारीख से 2 दिन पहले और उसी दिन याद दिलाऊँगा।"


def date_label(day: date) -> str:
    """A date, with its year when that is not this year ("1 January 2027")."""
    year = f" {day.year}" if day.year != today_ist().year else ""
    return f"{day.day} {MONTHS[day.month - 1]}{year}"


def due_on(due: date) -> str:
    """A due's date, or that it has passed."""
    return date_label(due) if due >= today_ist() else f"{date_label(due)} को देना था"


def due_card(*, amount_minor: int, label: str, due: date) -> tuple[str, str]:
    """A spoken due, waiting for "हाँ" before it counts or is reminded."""
    text = "\n".join(
        [
            f"📌 {money(amount_minor)} देना है",
            f"🏷️ {label}",
            f"📅 {due_on(due)}",
            "",
            "सही है?",
            "हाँ दबाने पर ही याद रखूँगा।",
        ]
    )
    speech = (
        f"{spoken_money(amount_minor, 'hi')}, {label}, {date_label(due)} को देना है। "
        "सही है तो हाँ दबाइए।"
    )
    return text, speech


def due_saved(amount_minor: int, label: str, due: date) -> str:
    return f"📌 याद रख लिया: {money(amount_minor)} · {label} · {date_label(due)}"


REPEAT_ASK = "अगले महीने भी यही देना है?"
LATER_OK = "ठीक है। भर दें तो ऊपर ✅ भर दिया दबाइए।"
ALREADY_PAID = "✅ यह पहले ही भरा हुआ है।"
OK = "ठीक है।"


def paid_done(amount_minor: int, label: str) -> str:
    return f"✅ {money(amount_minor)} भर दिया — {label} — हिसाब में जोड़ दिया।"


def due_notice(amount_minor: int, label: str, due: date, today: date) -> str:
    """A reminder card: what, how much and when, then the one thing to tap."""
    if due < today:
        when = f"📅 {date_label(due)} को देना था"
    else:
        relative = {0: "आज", 1: "कल", 2: "परसों"}.get((due - today).days)
        when = f"📅 {relative + ', ' if relative else ''}{date_label(due)} — देना है"
    lines = ["📌 याद दिलाना", f"{money(amount_minor)} · {label}", when, "भर दिया हो तो ✅ दबाइए।"]
    return "\n".join(lines)


WEEK_EMPTY = 'इस हफ़्ते अभी कुछ नहीं जुड़ा।\nबोलकर बताइए, जैसे:\n🎤 "दूधवाले को 500 दिए"'
WEEK_EMPTY_SPEECH = "इस हफ़्ते अभी कुछ नहीं जुड़ा। बोलकर बताइए, जैसे, दूधवाले को पाँच सौ दिए।"


def week(
    *,
    income: int,
    outflow: int,
    top: list[tuple[str, int]],
    dues: list[tuple[int, str, date]],
    overdue: int,
    waiting: int,
) -> tuple[str, str]:
    """The reply to हिसाब: this week's money in and out, where it went, and what is due next."""
    lines = ["📒 इस हफ़्ते का हिसाब (सोमवार से आज तक)", f"💰 आए: {money(income)}"]
    lines.append(f"💸 गए: {money(outflow)}")
    names = [(CATEGORY.get(category, CATEGORY["other"]), amount) for category, amount in top]
    if names:
        lines.append("🏷️ सबसे ज़्यादा: " + " · ".join(f"{name} {money(a)}" for name, a in names))
    lines += [f"📌 आगे देना है: {money(a)} · {label} · {date_label(day)}" for a, label, day in dues]
    if overdue:
        lines.append(f"⚠️ तारीख निकल गई, अभी बाकी: {money(overdue)}")
    if waiting:
        lines.append(f"⏳ {waiting} बातें अभी नहीं जुड़ीं — उनके संदेश में ✅ हाँ दबाइए।")
    speech = f"इस हफ़्ते {spoken_money(income, 'hi')} आए, {spoken_money(outflow, 'hi')} गए।"
    if names:
        speech += f" सबसे ज़्यादा {names[0][0]} पर।"
    if dues:
        speech += f" आगे {spoken_money(sum(a for a, _, _ in dues), 'hi')} देने हैं।"
    return "\n".join(lines), speech


# Sign-up and sign-in (docs/signup-round/contract.md).
SIGN_IN_YES, CREATE_YES, LINK_YES = "✅ हाँ, मैं ही हूँ", "✅ हाँ, बनाइए", "✅ हाँ, जोड़िए"
FULL = "अभी FinBoy में जगह भर गई है 🙏\nJOIN लिखकर भेजिए, जगह खुलते ही हम बताएँगे।"
JOINED = "✅ आपका नाम सूची में है। जगह खुलते ही यहीं बताएँगे।"
SIGNED_IN = "✅ हो गया। अब ब्राउज़र में FinBoy पर वापस जाइए।"
LINKED = "✅ जुड़ गया। अब ब्राउज़र में FinBoy पर वापस जाइए।"
LOGIN_DECLINED = "ठीक है। किसी को साइन इन नहीं किया गया।"
LOGIN_EXPIRED = "यह कोड पुराना हो गया। FinBoy वेबसाइट पर फिर से शुरू कीजिए।"
WEB_NOT_PILOT = "FinBoy वेबसाइट पायलट का हिस्सा नहीं है। FinBoy यहीं WhatsApp पर इस्तेमाल करते रहिए।"
ALREADY_LINKED = "यह WhatsApp पहले से किसी दूसरे FinBoy खाते से जुड़ा है, इसलिए नहीं जुड़ सकता।"
USAGE_LIMIT = "आज आपने FinBoy बहुत इस्तेमाल किया 🙏 कल फिर कोशिश कीजिए।"
SAFETY = (
    "हाँ तभी दबाइए जब आपने अभी-अभी खुद FinBoy वेबसाइट पर यह शुरू किया हो। किसी और का दिया कोड कभी न भेजिए।"
)


def sign_in_card(device: str) -> str:
    return f"🔐 {device} पर FinBoy में साइन इन करें?\n\n{SAFETY}"


def signup_card(device: str) -> str:
    return f"🔐 खाता बनाकर {device} पर साइन इन करें?\n{SAFETY}"


def link_card(device: str) -> str:
    return f"🔗 यह WhatsApp {device} वाले FinBoy खाते से जोड़ें?\n\n{SAFETY}"


# Saved at once (docs/money-manager-round/contract.md). Buttons and list menus stay within
# WhatsApp's limits: 20 characters for a button, 24 for a list row or section title.
AMOUNT, CATEGORY_BUTTON = "✏️ रकम", "🏷️ श्रेणी"
PUT_BACK, UNDO_ALL, FIX_ONE = "↩️ वापस जोड़ें", "↩️ सब हटाएँ", "✏️ एक बदलें"
CHECKIN_YES, CHECKIN_NO = "🔔 महीने का हिसाब", "🔕 हिसाब बंद करें"
CATEGORY_OPEN, CATEGORY_SECTION = "श्रेणी चुनें", "श्रेणियाँ"
FIX_OPEN, FIX_SECTION = "चुनें", "जोड़ी गई बातें"
ASK_BIG = "💡 रकम बड़ी है, इसलिए पहले एक बार देख लीजिए।\n\n"
ASK_SAME = "⚠️ लगता है यह आप पहले ही जोड़ चुके हैं।\n\n"
CATEGORY_ASK = "🏷️ कौन-सी श्रेणी? सूची से चुनिए या लिखिए, जैसे: राशन"
FIX_ASK = "✏️ कौन-सी बात बदलनी है?"
NOTHING_TO_FIX = "ये बातें पहले ही बदल चुकी हैं। नया संदेश भेजिए।"
PUT_BACK_DONE = "↩️ वापस जोड़ दिया।"
AMOUNT_CHANGED = "✏️ रकम बदल दी।"
REMOVED_SPEECH = "हटा दिया।"
TOTAL = "कुल खर्च"


def label(category: str) -> str:
    return TOTAL if category == "total" else CATEGORY.get(category, CATEGORY["other"])


def budget_line(status: BudgetStatus) -> str:
    """🟢 सीमा के 80% से कम, 🟡 80% से, 🔴 सीमा पार होने पर।"""
    spent, limit = money(status.spent_minor), money(status.limit_minor)
    name = label(status.category)
    if status.level == "over":
        over = money(status.spent_minor - status.limit_minor)
        return f"🔴 {name}: {spent} / {limit} — इस महीने {over} ज़्यादा"
    if status.level == "near":
        left = money(status.limit_minor - status.spent_minor)
        return f"🟡 {name}: {spent} / {limit} — इस महीने {left} बाकी"
    return f"🟢 {name}: {spent} / {limit} इस महीने"


def _budget_speech(status: BudgetStatus | None) -> str:
    if status is None or status.level == "ok":
        return ""
    return " बजट से ज़्यादा हो गया।" if status.level == "over" else " बजट पूरा होने वाला है।"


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
    """जोड़ी गई बात (लिखकर) और उसका बोला हुआ रूप।"""
    verb = "दिए" if out else "मिले"
    lines = [f"✅ जोड़ दिया: {money(amount_minor)} {verb}", f"🏷️ {own or label(category)}"]
    if counterparty:
        lines.append(f"👤 {counterparty}")
    lines.append(f"📅 {day_label(day, today)}")
    if budget is not None:
        lines.append(budget_line(budget))
    speech = f"जोड़ दिया। {spoken_money(amount_minor, 'hi')} {verb}"
    speech += f", {counterparty}।" if counterparty else "।"
    return "\n".join(lines), speech + _budget_speech(budget)


Item = tuple[int, bool, str | None, str]  # रकम, दिए या मिले, किसे, श्रेणी


def entry_line(item: Item, own: str | None = None) -> str:
    """One entry of a list; `own` is the household's own category name for it."""
    amount, out, payee, category = item
    return f"• {money(amount)}{'' if out else ' मिले'} · {own or label(category)}" + (
        f" · {payee}" if payee else ""
    )


def saved_many(
    *, saved: list[Item], unsure: list[Item], budgets: list[BudgetStatus]
) -> tuple[str, str]:
    """एक संदेश की कई बातें: क्या जुड़ा, और क्या एक बार देखना है।"""
    lines = []
    if saved:
        total = sum(amount for amount, _, _, _ in saved)
        lines.append(f"✅ {len(saved)} बातें जोड़ दीं · {money(total)}")
        lines += [entry_line(item) for item in saved]
    if unsure:
        lines.append("⚠️ अभी नहीं जोड़ा — ✏️ एक बदलें से देखिए:")
        lines += [entry_line(item) for item in unsure]
    lines += [budget_line(status) for status in budgets]
    speech = f"{len(saved)} बातें जोड़ दीं।" if saved else ""
    if unsure:
        speech += f" {len(unsure)} देखनी हैं।"
    return "\n".join(lines), speech.strip()


def removed(amount_minor: int, out: bool, counterparty: str | None) -> str:
    who = f" · {counterparty}" if counterparty else ""
    return f"↩️ हटा दिया: {money(amount_minor)} {'दिए' if out else 'मिले'}{who}"


def flow(out: int, received: int) -> str:
    parts = [f"{money(out)} खर्च"] if out else []
    return ", ".join(parts + ([f"{money(received)} मिले"] if received else []))


def removed_many(count: int, total_minor: int, received_minor: int = 0) -> str:
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    return f"↩️ {count} बातें हटा दीं ({amount})।"


def put_back_many(count: int, total_minor: int, received_minor: int = 0) -> str:
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    return f"↩️ {count} बातें वापस जोड़ दीं ({amount})।"


def clear_ask(count: int, total_minor: int, received_minor: int = 0) -> str:
    amount = flow(total_minor, received_minor) if received_minor else money(total_minor)
    return f"🧹 आज की {count} एंट्री ({amount}) हटा दूँ? एक दिन के अंदर वापस जोड़ सकते हैं।"


CLEAR_ASK_SPEECH = "आज की सारी एंट्री हटा दूँ?"
CLEAR_YES, CLEAR_NO = "सब हटाएँ", "रहने दें"
CLEAR_CHANGED = "इस बीच आज की एंट्री बदल गईं, इसलिए मैंने कुछ नहीं हटाया। फिर से *आज की एंट्री हटाओ* भेजिए।"
PUT_ALL_BACK = "↩️ वापस जोड़ें"
LIST_EMPTY = "उस समय की कोई एंट्री नहीं है। कभी भी भेजिए, जैसे *चाय 20*।"
LIST_MORE = "…और {count} बाकी हैं। सब देखने के लिए *{excel}* भेजिए।"
LIST_WAITING = "⚠️ अभी गिने नहीं गए"
LIST_SPEECH = "यह रही आपकी एंट्रियों की लिस्ट।"


def category_changed(category: str, counterparty: str | None) -> str:
    text = f"🏷️ श्रेणी बदलकर {label(category)} कर दी।"
    return text + (f" अगली बार {counterparty} भी इसी में जाएगा।" if counterparty else "")


TODAY_EMPTY = 'आज अभी कुछ नहीं जुड़ा।\nबस भेज दीजिए, जैसे:\n✍️ "चाय 20, ऑटो 50"'
TODAY_EMPTY_SPEECH = "आज अभी कुछ नहीं जुड़ा।"


def today(*, income: int, outflow: int, count: int, top: list[tuple[str, int]]) -> tuple[str, str]:
    lines = ["📒 आज का हिसाब", f"💸 गए: {money(outflow)} · {count} बातें"]
    if income:
        lines.append(f"💰 आए: {money(income)}")
    if top:
        lines.append("🏷️ " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"आज {spoken_money(outflow, 'hi')} गए।"


def totals(
    *, today: int, week: int, month: int, income: int, top: list[tuple[str, int]]
) -> tuple[str, str]:
    """ "कुल", "कितना खर्च हुआ": आज, इस हफ्ते और इस महीने का खर्च एक साथ (docs/totals-round)."""
    lines = [
        "📒 अब तक का कुल खर्च",
        f"💸 आज {money(today)} · इस हफ्ते {money(week)} · इस महीने {money(month)}",
    ]
    if income:
        lines.append(f"💰 इस महीने आए: {money(income)}")
    if top:
        lines.append("🏷️ इस महीने सबसे ज़्यादा: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"इस महीने {spoken_money(month, 'hi')} गए।"


def span_totals(
    *, title: str, spent: int, count: int, income: int, top: list[tuple[str, int]]
) -> tuple[str, str]:
    lines = [f"📒 {title} का हिसाब", f"💸 गए: {money(spent)} · {count} बातें"]
    if income:
        lines.append(f"💰 आए: {money(income)}")
    if top:
        lines.append("🏷️ सबसे ज़्यादा: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    return "\n".join(lines), f"{title} में {spoken_money(spent, 'hi')} गए।"


def category_totals(*, category: str, today: int, week: int, month: int) -> tuple[str, str]:
    """ "खाने का कुल खर्च": एक श्रेणी का आज, इस हफ्ते और इस महीने का खर्च."""
    lines = [
        f"🏷️ {label(category)}",
        f"💸 आज {money(today)} · इस हफ्ते {money(week)} · इस महीने {money(month)}",
    ]
    return "\n".join(lines), f"इस महीने {label(category)} में {spoken_money(month, 'hi')} गए।"


def category_span(*, category: str, title: str, spent: int, count: int) -> tuple[str, str]:
    lines = [f"🏷️ {label(category)} · {title}", f"💸 {money(spent)} · {count} बातें"]
    return "\n".join(lines), f"{title}: {label(category)} में {spoken_money(spent, 'hi')} गए।"


def balance(
    *, income: int, spent: int, budget: BudgetStatus | None, title: str | None
) -> tuple[str, str]:
    when = f"{title} में" if title else "इस महीने"
    if budget is not None:
        left = budget.limit_minor - budget.spent_minor
        if left >= 0:
            return (
                f"🎯 इस महीने बजट में बचे: {money(left)} ({money(budget.limit_minor)} में से)\n"
                f"💸 खर्च: {money(budget.spent_minor)}",
                f"इस महीने बजट में {spoken_money(left, 'hi')} बचे हैं।",
            )
        return (
            f"⚠️ इस महीने का बजट {money(-left)} से पार\n"
            f"💸 खर्च: {money(budget.spent_minor)} ({money(budget.limit_minor)} में से)",
            f"इस महीने का बजट {spoken_money(-left, 'hi')} से पार हो गया।",
        )
    if income <= 0:
        return (
            f"🧮 {when} अभी कोई आमदनी नहीं लिखी, इसलिए बचे पैसे नहीं निकल सकते।\n"
            f"💸 अब तक खर्च: {money(spent)}\n"
            'आमदनी ऐसे जोड़ें: "तनख्वाह 30000"',
            f"अब तक {spoken_money(spent, 'hi')} खर्च हुए।",
        )
    left = income - spent
    if left >= 0:
        head, spoken = f"🧮 {when} बचे: {money(left)}", f"{when} {spoken_money(left, 'hi')} बचे।"
    else:
        head = f"⚠️ {when} आए से {money(-left)} ज़्यादा गए"
        spoken = f"आए से {spoken_money(-left, 'hi')} ज़्यादा गए।"
    return (
        f"{head}\n💰 आए {money(income)} · 💸 गए {money(spent)}\n"
        "यह FinBoy में लिखे हिसाब से है, बैंक बैलेंस नहीं।",
        spoken,
    )


def holding(amount: str | None) -> str:
    return (
        f"मैंने {f'ये {amount}' if amount else 'यह'} नहीं {'जोड़े' if amount else 'जोड़ा'}। FinBoy मिला और "
        "खर्च हुआ पैसा लिखता है, हाथ में कितना है यह नहीं। जैसे: *500 मिले* या *चाय 20*"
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
    return f"📄 {period} की आपकी एंट्री: {count} रिकॉर्ड।"


def export_empty(period: str) -> str:
    return f"{period} में अभी कोई एंट्री नहीं है। भेजिए, जैसे: *चाय 20*"


def day_line(total: int, count: int, top: tuple[str, int] | None) -> str:
    line = f"📊 आज अब तक: {count} चीज़ों पर {money(total)}।"
    return line + (f" सबसे ज़्यादा {label(top[0])} पर: {money(top[1])}।" if top else "")


MONTH_EMPTY = (
    "इस महीने अभी कुछ नहीं जुड़ा।\nबस भेज दीजिए, जैसे:\n"
    '✍️ "चाय 20, ऑटो 50"\n🎤 "दूधवाले को 500 दिए"\n📸 बिल की फ़ोटो'
)
MONTH_EMPTY_SPEECH = "इस महीने अभी कुछ नहीं जुड़ा।"
PLAN_HINT = '🎯 बजट रखिए: "खाने का बजट 5000" · बचत: "हर महीने 5000 बचाना है"'


def goal_line(goal_minor: int, saved_minor: int, income_minor: int) -> str:
    if not income_minor:
        return (
            f"🎯 बचत का लक्ष्य {money(goal_minor)} महीना — देखने के लिए आमदनी जोड़िए, "
            'जैसे: "तनख़्वाह 30000 आई"'
        )
    if saved_minor >= goal_minor:
        return f"💚 बचत {money(saved_minor)} — {money(goal_minor)} का लक्ष्य पूरा ✅"
    if saved_minor < 0:
        return f"💸 आमदनी से {money(-saved_minor)} ज़्यादा खर्च हुआ — लक्ष्य {money(goal_minor)}"
    gap = money(goal_minor - saved_minor)
    return f"🎯 बचत {money(saved_minor)} / लक्ष्य {money(goal_minor)} — {gap} और"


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
    """इस महीने अब तक: आए, गए, कहाँ गए, बजट, बचत का लक्ष्य, आगे के बिल।"""
    lines = [f"📒 {MONTHS[month - 1]} का हिसाब (अब तक)", f"💰 आए: {money(income)}"]
    lines.append(f"💸 गए: {money(outflow)}")
    if top:
        lines.append("🏷️ सबसे ज़्यादा: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    lines += [budget_line(status) for status in budgets[:4]]
    if goal:
        lines.append(goal_line(goal, saved, income))
    elif not budgets:
        lines.append(PLAN_HINT)
    lines += [f"📌 आगे देना है: {money(a)} · {name} · {date_label(day)}" for a, name, day in dues]
    if waiting:
        lines.append(f"⏳ {waiting} बातें देखनी हैं — उनके संदेश में ✅ हाँ दबाइए।")
    speech = f"इस महीने {spoken_money(income, 'hi')} आए, {spoken_money(outflow, 'hi')} गए।"
    if any(status.level == "over" for status in budgets):
        speech += " एक बजट पार हो गया।"
    return "\n".join(lines), speech


def budget_set(status: BudgetStatus) -> str:
    return (
        f"🎯 बजट रख दिया: {label(status.category)} {money(status.limit_minor)} महीना।\n"
        + budget_line(status)
    )


def budget_removed(category: str) -> str:
    return f"🎯 बजट हटा दिया: {label(category)}।"


def goal_set(goal_minor: int) -> str:
    return f"🎯 बचत का लक्ष्य रख दिया: हर महीने {money(goal_minor)}।"


BUDGET_SET_SPEECH = "बजट रख दिया।"
GOAL_SET_SPEECH = "बचत का लक्ष्य रख दिया।"
GOAL_REMOVED = "🎯 बचत का लक्ष्य हटा दिया।"
CHECKIN_ASK = "🔔 हर महीने की 1 तारीख को ऐसा छोटा हिसाब भेजूँ?"
CHECKIN_ON = "🔔 ठीक है। हर महीने की 1 तारीख को पिछले महीने का हिसाब यहीं भेजूँगा।"
CHECKIN_OFF = "🔕 ठीक है, महीने का हिसाब अब नहीं भेजूँगा।"

# FinBoy Premium (docs/subscription-round/contract.md). {link} परिवार का अपना भुगतान लिंक है।
PREMIUM_VOICE = (
    "🎙️ वॉइस नोट FinBoy Premium (₹99 महीना) का हिस्सा है।\n"
    'लिखकर भेजिए — जैसे "दूध 200" — या Premium यहाँ लीजिए:\n{link}'
)
PREMIUM_PHOTO = (
    "📷 फ़ोटो और स्क्रीनशॉट पढ़ना FinBoy Premium (₹99 महीना) का हिस्सा है।\n"
    'रकम लिखकर भेजिए — जैसे "दवाई 450" — या Premium यहाँ लीजिए:\n{link}'
)
PREMIUM_STATEMENT = (
    "📄 स्टेटमेंट जोड़ना FinBoy Premium (₹99 महीना) का हिस्सा है। Premium यहाँ लीजिए:\n{link}"
)
PREMIUM_ASK = (
    "💬 सवालों के जवाब FinBoy Premium (₹99 महीना) का हिस्सा हैं।\n"
    '"आज", "हिसाब" या "इस महीने" भेजिए — ये मुफ़्त रहते हैं। Premium यहाँ लीजिए:\n{link}'
)
TRIAL_ENDING = (
    "⭐ आपका मुफ़्त Premium {days} दिन में ख़त्म होगा। वॉइस नोट, फ़ोटो और जवाब "
    "₹99 महीने में जारी रखिए:\n{link}"
)
TRIAL_LAST_DAY = "⭐ आपका मुफ़्त Premium आज ख़त्म हो रहा है। ₹99 महीने में जारी रखिए:\n{link}"
TRIAL_OVER = (
    "आपका मुफ़्त Premium ख़त्म हो गया। लिखकर हिसाब रखना और कुल जोड़ मुफ़्त रहेंगे। "
    "Premium फिर से ₹99 महीने में:\n{link}"
)
RENEWAL_FAILED = (
    "⚠️ FinBoy Premium का भुगतान नहीं हो पाया। Premium जारी रखने के लिए यहाँ भुगतान कीजिए:\n{link}"
)

# Advisor round (docs/advisor-round/contract.md): memory and chat commands.
MEMORY_UPDATED = "📝 याद रख लिया"
GUIDES = "📚 FinBoy की पैसों की गाइड से: {guides}"
WEB = "🔎 वेब से: {guides}"
MEMORY_OFF = '🧠 मेमोरी बंद है। अब मैं आपके बारे में कुछ याद नहीं रखूँगा।\nफिर चालू करने के लिए "मेमोरी चालू" भेजें।'
MEMORY_ON = (
    '🧠 मेमोरी चालू है। आपके लक्ष्य और योजनाएँ जैसी काम की बातें मैं याद रखूँगा।\nबंद करने के लिए "मेमोरी बंद" भेजें।'
)
MEMORY_FORGOTTEN = "🗑️ हो गया। आपके बारे में जो कुछ याद था, सब भूल गया।"
CHATS_CLEARED = "🗑️ हो गया। FinBoy के साथ आपकी बातचीत मिटा दी गई।"

# प्रोएक्टिव कोच (docs/advisor-round/contract.md, phase 3)। हर लाइन एक-दो वाक्य, बिना इमोजी या
# नई लाइन के: WhatsApp संदेश इमोजी जोड़ता है, मंज़ूर टेम्पलेट लाइन को घेरता है, वेब वैसे ही दिखाता है।
COACH = {
    "budget_near": "{name}: {limit} के बजट में से {spent} खर्च, {left} बचे हैं और महीने के {days} बाकी हैं।",
    "budget_over": "{name}: {spent} खर्च, {limit} के बजट से {over} ज़्यादा, और महीने के {days} बाकी हैं।",
    "goal_behind": "बचत का लक्ष्य: इस महीने {goal} में से {kept} बचे, {days} में {still} और बचाने हैं।",
    "goal_reached": "बचत का लक्ष्य: इस महीने {kept} बचे, आपका {goal} का लक्ष्य पूरा हुआ।",
    "due_soon": "{name}: {amount} {when} देना है।",
    "income_goal": "{name} से {amount} आए। आज ही {goal} की बचत अलग रख दें, तो वह सुरक्षित रहेगी।",
    "income_no_goal": (
        '{name} से {amount} आए। बचत का लक्ष्य रखने का अच्छा दिन है, जैसे: "हर महीने 5000 बचाना है"।'
    ),
    "unusual_payment": (
        "{name}: {date} को {amount}, आम तौर के {usual} से तीन गुना से भी ज़्यादा। अगर यह सही नहीं है, "
        "तो FinBoy में ठीक कर दें।"
    ),
    "new_regular": (
        "{name} अब हर महीने का भुगतान लगता है: लगभग {usual} महीना, अगला {next} के आसपास। "
        "आपके हर महीने के भुगतान कुल {total} हैं।"
    ),
    "weekly_recap": "इस हफ़्ते: {income} आए, {outflow} गए।{most}{ahead}",
}
COACH_MOST = " सबसे ज़्यादा {top} पर।"
COACH_AHEAD = " आगे: {date} को {name} के {amount}।"
COACH_WHEN = {0: "आज", 1: "कल"}
COACH_ON_DATE = "{date} को"
COACH_YES, COACH_NO = "🔔 हाँ, बताते रहो", "🔕 कोच बंद करें"
COACH_ASK = (
    "🔔 जब कुछ ध्यान देने लायक हो, जैसे बजट खत्म होने वाला हो, कोई भुगतान आने वाला हो या पैसे आए हों, "
    "तो मैं आपको यहाँ बताऊँ? दिन में ज़्यादा से ज़्यादा एक बार, रात में कभी नहीं।"
)
COACH_ON = (
    "🔔 ठीक है। जब कुछ ध्यान देने लायक होगा, मैं यहाँ बताऊँगा: दिन में ज़्यादा से ज़्यादा एक बार, सुबह 8 "
    'से रात 8 बजे के बीच। बंद करने के लिए "कोच बंद" भेजें।'
)
COACH_OFF = '🔕 ठीक है, अब कोच के संदेश नहीं आएँगे। फिर से शुरू करने के लिए कभी भी "कोच चालू" भेजें।'
COACH_TEMPLATE = 'FinBoy कोच: {line} बात करने के लिए यहीं जवाब दें, या ये संदेश बंद करने के लिए "कोच बंद" भेजें।'


def days(count: int) -> str:
    return f"{count} दिन"


# Dates and card replies (docs/whatsapp.md, "Dates and card replies").
FIX_DUE_ASK = "✏️ क्या बदलना है? सही रकम, तारीख या नाम भेजिए।\nजैसे: 300 · 5 जनवरी · किराया"
FIX_DUE_ASK_SPEECH = "सही रकम, तारीख या नाम बोलिए। जैसे, पाँच जनवरी।"
FIX_RECORD_ASK = "✏️ क्या बदलना है? सही रकम या तारीख भेजिए।\nजैसे: 300 · कल"
FIX_RECORD_ASK_SPEECH = "सही रकम या तारीख बोलिए।"
FIX_UNCLEAR = "समझ नहीं आया। सही रकम, तारीख या नाम भेजिए, जैसे 300 या 5 जनवरी। या कार्ड पर ❌ नहीं दबाइए।"
FIX_CANCELLED = "ठीक है, कुछ नहीं बदला। ऊपर वाला कार्ड अभी भी काम करता है।"
CARD_WAITING = "ऊपर वाला कार्ड अभी भी ✅ या ❌ का इंतज़ार कर रहा है।"
WHAT_WRONG = "क्या गलत है? सही रकम, तारीख या नाम भेजिए, जैसे 300 या 5 जनवरी। या ❌ नहीं दबाकर हटा दीजिए।"
TAP_SAVED = "✅ यह पहले ही सेव हो चुका है।"
TAP_DROPPED = "❌ यह पहले ही हटा दिया गया है।"
TAP_ANSWERED = "इस कार्ड का जवाब पहले ही दे दिया गया है।"
TAP_REPLACED = "इसकी जगह नया कार्ड आ गया है। सबसे नया कार्ड इस्तेमाल कीजिए।"
TAP_OLD = "यह कार्ड अब पुराना हो गया है। फिर से भेजिए।"
DATE_CHANGED = "📅 तारीख बदल दी।"
DUE_DATE_ASK = "किस तारीख को देना है? जैसे: 5 जनवरी"
DUE_DATE_ASK_SPEECH = "किस तारीख को देना है? जैसे, पाँच जनवरी।"
DUE_DAY_ASK = "{month} में कौन सी तारीख? जैसे: 5 {month}"
DUE_DATE_INVALID = "यह तारीख होती ही नहीं। किस तारीख को देना है? जैसे: 28 फ़रवरी"
DUE_DATE_FAR = "यह तारीख बहुत दूर है। किस तारीख को देना है? जैसे: 5 जनवरी"
DUE_DATE_UNSURE = "दो तारीखें मिलीं। किस तारीख को देना है? जैसे: 5 जनवरी"
DUE_REPLACED = "↩️ यह आपके पिछले कार्ड की जगह है।"
DUE_PENDING = "📌 आपने इसे अभी पक्का नहीं किया:"
DUES_ONE_AT_A_TIME = "पहला बकाया ले लिया। बाकी एक-एक करके भेजिए।"
DUE_ON_ITS_OWN = "बकाया अलग से भेजिए, जैसे: किराया 5000, 5 जनवरी को।"


def due_already(amount_minor: int, due: date) -> str:
    return f"⚠️ आपने {money(amount_minor)} {date_label(due)} के लिए पहले ही सेव किया है।"


# Ask के सुझाए बदलाव (docs/advisor-edits-round/contract.md): बटन दबाने पर ही होते हैं।
CHANGE_PAYMENTS = ("भुगतान", "भुगतान")
CHANGE_OWN = "अपना खाता, खर्च नहीं"
CHANGE_RENAME = "नया नाम"
CHANGE_BUDGET = "{label} का बजट"
CHANGE_GOAL = "बचत का लक्ष्य"
CHANGE_MONTHLY = "हर महीने {amount}"
CHANGE_REMOVED = "हटेगा"
CHANGES_TITLE = "✏️ FinBoy ये बदलाव कर सकता है:"
CHANGES_KEPT = "🔒 जो {count} आपने खुद रखे, वे वैसे ही रहेंगे।"
CHANGES_MORE = "+{count} और, FinBoy वेबसाइट पर।"
CHANGES_ASK = "“लागू करें” दबाने तक कुछ नहीं बदलेगा।"
APPLY = "✅ लागू करें {count}"
NOT_NOW = "❌ अभी नहीं"
CHANGES_DECLINED = "👍 ठीक है, कुछ नहीं बदला।"
CHANGES_EXPIRED = "⌛ इन बदलावों का समय निकल गया, इसलिए कुछ नहीं बदला। FinBoy से फिर पूछिए।"
CHANGES_OFF = "Ask से बदलाव अभी बंद हैं। कुछ नहीं बदला।"
CHANGES_UNDONE = "↩️ पहले जैसा कर दिया।"
CHANGES_UNDO_KEPT = "जो {count} बाद में बदले गए, वे वैसे ही रहेंगे।"


def changes_applied(count: int, remembered: bool) -> str:
    text = f"✅ हो गया: {count} बदलाव किए।"
    return text + (" FinBoy इन नामों को याद रखेगा।" if remembered else "")


def changes_applied_speech(count: int) -> str:
    return f"हो गया। {count} बदलाव किए।"


AUTOPAY_HINT = "मुफ़्त ट्रायल के बाद FinBoy Premium ₹99 प्रति माह है।"
AUTOPAY_INCLUDED = "आपके परिवार के लिए Premium शामिल है।"
AUTOPAY_BUTTON = "भुगतान कर आगे बढ़ें"
PAYMENT_PRICE = "FinBoy Premium ₹99 प्रति माह है।"
AUTOPAY_SET = "आपकी सदस्यता सेट है। अगला ₹99 भुगतान {date} को होगा।"
AUTOPAY_ON = "सदस्यता सेट है। Razorpay से भुगतान की पुष्टि मिलने पर प्लान अपडेट होगा।"
AUTOPAY_ATTENTION = "भुगतान में समस्या है। सदस्यता देखने के लिए FinBoy में Plan खोलें।"
AUTOPAY_UNAVAILABLE = "अभी भुगतान उपलब्ध नहीं है।"

# Stopping AutoPay (docs/safety-net-round/contract.md). Button titles hold at most 20 characters.
AUTOPAY_STOP_TRIAL = "AutoPay बंद कर दूँ? कोई पैसा नहीं कटेगा, और {date} तक Premium मुफ़्त रहेगा।"
AUTOPAY_STOP_PAID = "AutoPay बंद कर दूँ? आगे कोई पैसा नहीं कटेगा, और {date} तक Premium चलता रहेगा।"
AUTOPAY_STOP_NOW = "AutoPay बंद कर दूँ? आगे कोई पैसा नहीं कटेगा।"
AUTOPAY_STOP_YES, AUTOPAY_STOP_NO = "हाँ, बंद करें", "चालू रखें"
AUTOPAY_STOPPED = "✅ AutoPay बंद हो गया। अब कोई पैसा नहीं कटेगा। आपका हिसाब यहीं रहेगा।"
AUTOPAY_KEPT = "👍 AutoPay चालू रहेगा।"
AUTOPAY_NOT_ON = "AutoPay चालू नहीं है, इसलिए कोई पैसा नहीं कटेगा।"
AUTOPAY_NOT_STOPPED = (
    "⚠️ अभी AutoPay बंद नहीं हो पाया, वह अब भी चालू है। कुछ मिनट बाद फिर *autopay बंद करो* भेजिए।"
)
AUTOPAY_AFTER_STOP = "AutoPay अब भी चालू है। उसे भी बंद करना हो, तो *autopay बंद करो* भेजिए।"


# The evening check-in (docs/evening-round/contract.md), as in english.py.
EVENING_ASK = "🔔 क्या मैं रात 8 बजे दिन का खर्च लिखने की याद दिलाऊँ?"
EVENING_YES, EVENING_NO = "🔔 हाँ, 8 बजे", "नहीं, धन्यवाद"
EVENING_ON = (
    "🔔 ठीक है। जिस दिन आप मुझे कुछ नहीं लिखेंगे, उस दिन करीब 8 बजे मैं पूछ लूँगा।\n"
    'बंद करने के लिए "शाम रिमाइंडर बंद" भेजें।'
)
EVENING_DECLINED = '👍 ठीक है। याद दिलाना हो तो कभी भी "शाम रिमाइंडर चालू" भेजें।'
EVENING_OFF = "🔕 ठीक है, अब शाम को याद नहीं दिलाऊँगा।"
EVENING_ADD, EVENING_NOTHING, EVENING_STOP = "अभी जोड़ें", "आज कुछ नहीं", "रिमाइंडर बंद करें"
EVENING_ADD_REPLY = "✍️ भेज दीजिए, जैसे *चाय 20*, या बोलकर।"
EVENING_NOTHING_REPLY = "👍 ठीक है। कल मिलते हैं!"
WEEK_LESS, WEEK_MORE, WEEK_SAME = "{amount} कम", "{amount} ज़्यादा", "उतना ही"


EVENING_DAILY = "🔔 रोज़ पूछिए"
FIRST_EVENING_ASK = "🌙 आज किस पर खर्च किया? *चाय 20* की तरह लिखिए, या बोलकर भेजिए।"


def first_evening(total: int, count: int) -> str:
    things = "चीज़" if count == 1 else "चीज़ों"
    return f"🌙 आज अब तक: {count} {things} पर {money(total)}। आज और कुछ खर्च हुआ?"


def evening(spent: str) -> str:
    return (
        "नमस्ते 👋 आपके कहने पर FinBoy का शाम का हिसाब।\n"
        f"इस महीने अब तक आपने {spent} खर्च किए।\n"
        "आज का कुछ जोड़ना है? बस लिखें, जैसे *चाय 20*।"
    )


def weekly(spent: str, category: str, amount: str, change: str) -> str:
    return (
        "आपका FinBoy हफ्ता 📒\n"
        f"इस हफ्ते खर्च: {spent}\n"
        f"सबसे ज़्यादा {category} पर: {amount}\n"
        f"पिछले हफ्ते के मुकाबले: {change}\n"
        "आज का कुछ जोड़ना है? बस लिखें, जैसे *चाय 20*।"
    )


AUTOPAY_TRIAL_ENDED = "आपका मुफ़्त ट्रायल खत्म हो गया है। 💛"
TRIAL_CHECKOUT_BODY = (
    AUTOPAY_TRIAL_ENDED + "\n\n"
    "अपने खर्च दर्ज करें और अपने पैसे संभालें, यहीं WhatsApp पर।\n\n"
    "*FinBoy Premium — ₹99 प्रति माह*"
)
TRIAL_CHECKOUT_BUTTON = "प्रीमियम पाएं"
AUTOPAY_DIARY_PAUSED = "Premium फिर से चालू होने तक आपकी WhatsApp डायरी रुकी है।"
AUTOPAY_WELCOME = "WhatsApp डायरी 30 दिन मुफ़्त है। फिर यहाँ जारी रखने के लिए Premium ₹99 प्रति माह है।"

START_TRIAL_BUTTON = "मुफ़्त ट्रायल शुरू"
START_TRIAL_MESSAGE = (
    "*FinBoy Premium 30 दिन मुफ़्त आज़माएँ 💛*\n\n"
    "अपने खर्च दर्ज करें, समझें कि पैसे कहाँ जा रहे हैं और अपने पैसों पर नियंत्रण रखें "
    "— यहीं WhatsApp पर।\n\n"
    "30 दिन मुफ़्त, फिर ₹99 प्रति माह। कभी भी रद्द करें।\n\n"
    "भुगतान की पुष्टि के लिए ₹5 काटे जा सकते हैं। यह रकम वापस कर दी जाएगी।"
)

# A WhatsApp signup's free entries before its trial (docs/whatsapp.md): typed or spoken, so this
# welcome leaves out photos, which wait for the trial.
WELCOME_BEFORE_TRIAL = (
    "धन्यवाद! 🙏 अब जो भी खर्च हो, बस यहाँ भेज दीजिए।\n"
    "👉 आख़िरी बार किस पर खर्च किया? ऐसे भेजिए: *चाय 20*\n"
    "🎤 या बोलकर वॉइस नोट भेजिए\n"
    "मैं तुरंत जोड़कर दिखा दूँगा ✅"
)
FREE_ENTRIES_USED = "आपकी मुफ़्त एंट्रियाँ पूरी हो गईं। मुफ़्त ट्रायल शुरू करके इसे दोबारा भेजिए।"
FREE_ENTRIES_PHOTO = (
    "📷 मुफ़्त ट्रायल शुरू होने के बाद फ़ोटो पढ़ी जाएँगी। अभी लिखकर या बोलकर भेजिए, जैसे *चाय 20*।"
)

# Personal categories (docs/personal-categories/contract.md).
CATEGORY_OWN_HINT = "यहाँ नहीं है? नाम लिखिए, जैसे: किटी"
PERSONAL_TIP = (
    "💡 टिप: अपनी श्रेणी उन चीज़ों के लिए बनाइए जिन पर बार-बार खर्च होता है, जैसे किटी या "
    "कामवाली, एक बार की दुकान के लिए नहीं।"
)
GROUP_OPEN, GROUP_SECTION = "ग्रुप चुनें", "ग्रुप"
NOT_A_CATEGORY = "✖️ श्रेणी नहीं है"
DROP_OPEN, DROP_SECTION = "एक हटाएँ", "आपकी श्रेणियाँ"


def personal_saved(name: str, group: str) -> str:
    return f"🏷️ {name} में जोड़ा, अभी {group} में गिना है।"


def group_ask(name: str) -> str:
    return f"{name} को किस ग्रुप में गिनें?"


def group_set(name: str, group: str) -> str:
    return f"🏷️ {name} अब {group} में गिना जाएगा।"


def not_a_category(name: str, group: str) -> str:
    return f"ठीक है, {name} श्रेणी नहीं है। एंट्री {group} में ही रहेगी।"


def group_expired(name: str, group: str) -> str:
    return f"यह सवाल पुराना हो गया। {name} {group} में ही है; वेबसाइट पर बदल सकते हैं।"


def cap_reached(name: str) -> str:
    return f"आपकी 10 अपनी श्रेणियाँ हैं। एक हटाने के लिए टैप करें, उसकी जगह {name} जुड़ेगा।"


def dropped(name: str) -> str:
    return f"🗑️ {name} हटा दिया।"


def dropped_retype(name: str) -> str:
    return f"🗑️ {name} हटा दिया। फिर से श्रेणी बटन दबाकर नया नाम लिखिए।"


def personal_changed(name: str, counterparty: str | None) -> str:
    text = f"🏷️ श्रेणी बदलकर {name} कर दी।"
    return text + (f" अगली बार {counterparty} भी इसी में जाएगा।" if counterparty else "")
