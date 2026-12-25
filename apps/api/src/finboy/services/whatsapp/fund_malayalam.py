"""ഹോം ഫണ്ടിന്റെ ലളിതമായ മലയാളം (docs/home-fund-round/contract.md); `fund_english`-ലെ അതേ പേരുകൾ."""

from datetime import date

from finboy.core.clock import today_ist
from finboy.services.assistant.language import money, spoken_money
from finboy.services.whatsapp.malayalam import MONTHS, date_label, label

# --- തുടങ്ങൽ ------------------------------------------------------------------------------------

START = (
    "🏠 നിങ്ങൾക്കും വീട്ടുകാർക്കും ഒരൊറ്റ കണക്ക്. പണം അയക്കുന്നയാൾ തുക ചേർക്കും, വീട്ടുകാർ ചെലവ് അയക്കും, "
    "ബാക്കി എത്രയെന്ന് രണ്ടുപേർക്കും കാണാം. നിങ്ങൾ ഇതിൽ ആരാണ്?"
)
I_SEND, AT_HOME, NOT_NOW = "പണം അയക്കുന്നയാൾ", "വീട്ടിലുള്ളയാൾ", "ഇപ്പോൾ വേണ്ട"
LATER = "👍 ശരി. എപ്പോൾ വേണമെങ്കിലും *ഹോം ഫണ്ട്* എന്ന് അയക്കൂ."
NAME_ASK_PAYER = "വീട്ടുകാർക്ക് ഏത് പേര് കാണിക്കണം? പേര് മാത്രം അയക്കൂ, ഉദാ. *അർജുൻ*."
NAME_ASK_HOME = "അവർക്ക് ഏത് പേര് കാണിക്കണം? പേര് മാത്രം അയക്കൂ, ഉദാ. *അമ്മ*."
LANGUAGE_ASK = "വീട്ടുകാർ ഏത് ഭാഷയാണ് ഉപയോഗിക്കുന്നത്?"
READY_PAYER = (
    "✅ നിങ്ങളുടെ ഹോം ഫണ്ട് തയ്യാറായി. വീട്ടുകാർക്ക് WhatsApp-ൽ ക്ഷണം അയക്കൂ. ഇത് ഒരു തവണ, 7 ദിവസത്തിനുള്ളിൽ ഉപയോഗിക്കാം."
)
READY_HOME = (
    "✅ നിങ്ങളുടെ ഹോം ഫണ്ട് തയ്യാറായി. പണം അയക്കുന്നയാൾക്ക് WhatsApp-ൽ ക്ഷണം അയക്കൂ. ഇത് ഒരു തവണ, 7 "
    "ദിവസത്തിനുള്ളിൽ ഉപയോഗിക്കാം.\n\n"
    "ചേർത്ത പണം, ആകെ ചെലവ്, ബാക്കി, പലചരക്കോ ബില്ലുകളോ പോലുള്ളവയുടെ ആകെ തുക എന്നിവ അവർ കാണും. നിങ്ങൾ "
    "വാങ്ങുന്ന ഓരോ സാധനവും മെസേജുകളും വോയ്സ് നോട്ടുകളും കാണില്ല."
)
SEND_INVITATION = "📨 ക്ഷണം അയക്കൂ"


def invitation(link: str) -> str:
    return (
        "🏠 ഞാൻ FinBoy-ൽ ഒരു ഹോം ഫണ്ട് തുടങ്ങി. വീട്ടിലെ പണം എത്ര ബാക്കിയുണ്ടെന്ന് ഇനി നമുക്ക് രണ്ടുപേർക്കും "
        f"അറിയാം. ചേരാൻ ഇവിടെ അമർത്തൂ: {link}"
    )


# --- ചേരൽ --------------------------------------------------------------------------------------


def join_home(name: str | None) -> str:
    who, they = (name, name) if name else ("നിങ്ങളുടെ വീട്ടിലെ ഒരാൾ", "അവർ")
    return (
        f"🏠 {who} നിങ്ങളെ ഹോം ഫണ്ടിലേക്ക് ക്ഷണിച്ചു. ചേർത്ത പണം, ആകെ ചെലവ്, ബാക്കി, പലചരക്കോ ബില്ലുകളോ "
        f"പോലുള്ളവയുടെ ആകെ തുക എന്നിവ {they} കാണും. നിങ്ങൾ വാങ്ങുന്ന ഓരോ സാധനവും മെസേജുകളും വോയ്സ് "
        "നോട്ടുകളും കാണില്ല. ചേരുമ്പോൾ FinBoy-യുടെ നിബന്ധനകൾ അംഗീകരിക്കുന്നു: finboy.io/terms"
    )


def join_payer(name: str | None) -> str:
    who = name or "വീട്ടുകാർ"
    return (
        f"🏠 {who} നിങ്ങളെ ഹോം ഫണ്ടിലേക്ക് ക്ഷണിച്ചു. വീട്ടിലേക്ക് അയക്കുന്ന പണം നിങ്ങൾ ചേർക്കും, വീട്ടിലെ ചെലവ് "
        f"{who} അയക്കും, ബാക്കി എത്രയെന്ന് രണ്ടുപേർക്കും കാണാം. ചേരുമ്പോൾ FinBoy-യുടെ നിബന്ധനകൾ "
        "അംഗീകരിക്കുന്നു: finboy.io/terms"
    )


JOIN, NO_THANKS = "✅ ചേരാം", "വേണ്ട, നന്ദി"
JOINED_HOME = (
    "✅ ചേർന്നു! ഇനി ചെലവ് അയച്ചാൽ മതി, ഉദാ. *മീൻ 500*, അല്ലെങ്കിൽ പറയൂ. ഓരോ തവണയും ബാക്കി എത്രയെന്ന് ഞാൻ കാണിക്കാം."
)
JOINED_PAYER = (
    "✅ ചേർന്നു! വീട്ടിലേക്ക് പണം അയക്കുമ്പോൾ ഇവിടെ പറയൂ, ഉദാ. *വീട്ടിലേക്ക് 50000 അയച്ചു*. ഓരോ തവണയും ബാക്കി "
    "എത്രയെന്ന് ഞാൻ കാണിക്കാം."
)
JOIN_DECLINED = "👍 ശരി. ഒന്നും ആരെയും കാണിക്കില്ല."
INVITE_GONE = (
    "ഈ ക്ഷണം ഉപയോഗിച്ചുകഴിഞ്ഞു, അല്ലെങ്കിൽ അതിന്റെ സമയം കഴിഞ്ഞു. പുതിയ ക്ഷണം അയക്കാൻ വീട്ടുകാരോട് പറയൂ.\n"
    "FinBoy തനിയെ ഉപയോഗിക്കാൻ ചെലവ് അയച്ചാൽ മതി, ഉദാ. *ചായ 20*."
)
INVITE_OWN = "ഇത് നിങ്ങളുടെ സ്വന്തം ക്ഷണമാണ്. ഇത് വീട്ടുകാർക്ക് അയക്കൂ, അവർ അവരുടെ ഫോണിൽ നിന്ന് ചേരും."
INVITE_IN_FUND = (
    "നിങ്ങൾ ഇപ്പോൾ ഒരു ഹോം ഫണ്ടിലുണ്ട്. ഇതിൽ ചേരാൻ ആദ്യം *ഹോം ഫണ്ട് വിടുക* എന്ന് അയക്കൂ, എന്നിട്ട് ക്ഷണത്തിൽ "
    "വീണ്ടും അമർത്തൂ."
)


def named(name: str) -> str:
    return f"👍 അവർക്ക് *{name}* എന്ന് കാണാം."


def joined_notice() -> str:
    return (
        "വീട്ടുകാർ FinBoy-യിലെ നിങ്ങളുടെ ഹോം ഫണ്ടിൽ ചേർന്നു. വീട്ടിലേക്ക് പണം അയക്കുമ്പോൾ ഇവിടെ പറയൂ, ഉദാ: "
        "വീട്ടിലേക്ക് 50000 അയച്ചു"
    )


def payer_joined(name: str | None) -> str:
    return (
        f"🏠 {name or 'പണം അയക്കുന്നയാൾ'} നിങ്ങളുടെ ഹോം ഫണ്ടിൽ ചേർന്നു. ഇനി ചെലവ് അയച്ചാൽ മതി, ഉദാ. *മീൻ 500*."
    )


# --- ഇപ്പോഴത്തെ കണക്ക് ----------------------------------------------------------------------------

NOT_JOINED_PAYER = "⏳ വീട്ടുകാർ ഇതുവരെ ചേർന്നിട്ടില്ല. ക്ഷണം വീണ്ടും അയക്കാം."
NOT_JOINED_HOME = "⏳ പണം അയക്കുന്നയാൾ ഇതുവരെ ചേർന്നിട്ടില്ല."
MONEY_SENT, SETTINGS = "➕ പണം അയച്ചു", "⚙️ ക്രമീകരണങ്ങൾ"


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
    lines = ["🏠 *ഹോം ഫണ്ട്*", f"💰 ഈ മാസം ചേർത്തത്: {money(added)}"]
    lines.append(f"💸 ഈ മാസം ചെലവ്: {money(spent)}")
    if not known:
        lines.append("ഇതുവരെ പണം ചേർത്തിട്ടില്ല.")
        speech = f"ഈ മാസം {spoken_money(spent, 'ml')} ചെലവായി. ഇതുവരെ പണം ചേർത്തിട്ടില്ല."
    elif left < 0:
        lines.append(f"⚠️ അയച്ചതിനേക്കാൾ {money(-left)} കൂടുതൽ ചെലവായി")
        speech = f"അയച്ചതിനേക്കാൾ {spoken_money(-left, 'ml')} കൂടുതൽ ചെലവായി."
    else:
        if days is None:
            lasts = ""
        else:
            lasts = f" · ഏകദേശം {days} ദിവസത്തേക്ക്" if days else f" · {lasts_value(0)}"
        lines.append(f"{'⚠️ പണം കുറവാണ്: ' if low else '🏠 ബാക്കി: '}{money(left)}{lasts}")
        speech = f"ഹോം ഫണ്ടിൽ {spoken_money(left, 'ml')} ബാക്കിയുണ്ട്."
    if top:
        lines.append("🏷️ കൂടുതൽ ചെലവായത്: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    if link:
        lines.append(f"കൂടുതൽ കാണാൻ: {link}")
    return "\n".join(lines), speech


# --- വീട്ടിലേക്ക് അയച്ച പണം -------------------------------------------------------------------------

ADD_ASK = "എത്ര രൂപ അയച്ചു? തുക മാത്രം അയക്കൂ, ഉദാ. *50000*, അല്ലെങ്കിൽ *2000 AED, 46000*."
RUPEES_ASK = "വീട്ടിൽ എത്ര രൂപ കിട്ടി? തുക മാത്രം അയക്കൂ, ഉദാ. *46000*."
RUPEES_ASK_SPEECH = "വീട്ടിൽ എത്ര രൂപ കിട്ടി?"


def _on(day: date) -> str:
    """ "ജനുവരി 3-ന്", with the year when it isn't this one."""
    year = f" {day.year}" if day.year != today_ist().year else ""
    return f"{MONTHS[day.month - 1]} {day.day}{year}-ന്"


def _when(day: date) -> str:
    return "" if day == today_ist() else f"\n📅 {date_label(day)}"


def added(amount: int, left: int | None, foreign: str | None, day: date) -> tuple[str, str]:
    note = f" ({foreign})" if foreign else ""
    text = f"✅ ഹോം ഫണ്ടിൽ ചേർത്തു: {money(amount)}{note}."
    speech = f"ഹോം ഫണ്ടിൽ {spoken_money(amount, 'ml')} ചേർത്തു."
    if left is not None:
        text += f" {_left(left)}"
        speech += f" {_left_speech(left)}"
    return text + _when(day), speech


def _left(left: int) -> str:
    if left >= 0:
        return f"ബാക്കി: {money(left)}"
    return f"അയച്ചതിനേക്കാൾ {money(-left)} കൂടുതൽ ചെലവായി"


def _left_speech(left: int) -> str:
    if left >= 0:
        return f"{spoken_money(left, 'ml')} ബാക്കിയുണ്ട്."
    return f"അയച്ചതിനേക്കാൾ {spoken_money(-left, 'ml')} കൂടുതൽ ചെലവായി."


def same_money(name: str | None, amount: int, day: date) -> str:
    return f"⚠️ {name or 'വീട്ടുകാർ'} {_on(day)} {money(amount)} ചേർത്തിട്ടുണ്ട്. ഇത് അതേ പണമാണോ?"


def same_as_mine(amount: int, day: date) -> str:
    return f"⚠️ {_on(day)} {money(amount)} നിങ്ങൾ ഹോം ഫണ്ടിൽ ചേർത്തിട്ടുണ്ട്. ഇത് അതേ പണമാണോ?"


SAME, BOTH = "അതെ, അതുതന്നെ", "അല്ല, ഇതും ചേർക്കൂ"


def counted_once(left: int | None) -> str:
    return "👍 ഒരു തവണ മാത്രം കൂട്ടി." + (f" {_left(left)}" if left is not None else "")


def topup_removed(amount: int, left: int | None) -> str:
    text = f"↩️ ഹോം ഫണ്ടിൽ നിന്ന് മാറ്റി: {money(amount)}."
    return text + (f" {_left(left)}" if left is not None else "")


TOPUP_AMOUNT_ASK = "ശരിയായ തുക എത്ര രൂപയാണ്? തുക മാത്രം അയക്കൂ."


def topup_fixed(amount: int, left: int | None) -> str:
    return f"✏️ ഇപ്പോൾ {money(amount)}." + (f" {_left(left)}" if left is not None else "")


ENTRY_ASK_PAYER = "🏠 ഇത് ഹോം ഫണ്ടിലേക്കാണോ?"


def entry_ask_home(name: str | None) -> str:
    if name is None:
        return "🏠 ഈ പണം ഹോം ഫണ്ടിലേക്കാണോ?"
    return f"🏠 ഇത് {name} ഹോം ഫണ്ടിലേക്ക് അയച്ചതാണോ?"


YES, NO = "✅ അതെ", "❌ അല്ല"
ENTRY_KEPT = "👍 ശരി, അത് അങ്ങനെതന്നെ ഇരിക്കട്ടെ."

# --- വീട്ടിലെ ഓരോ ചെലവിനും ശേഷം --------------------------------------------------------------------


def left_line(left: int, spent: int, known: bool) -> tuple[str, str]:
    if not known:
        return (
            f"🏠 ഹോം ഫണ്ട്: ഇതുവരെ {money(spent)} ചെലവ്",
            f"ഹോം ഫണ്ടിൽ നിന്ന് ഇതുവരെ {spoken_money(spent, 'ml')} ചെലവായി.",
        )
    if left < 0:
        return (
            f"🏠 ഹോം ഫണ്ട്: അയച്ചതിനേക്കാൾ {money(-left)} കൂടുതൽ ചെലവായി",
            f"ഹോം ഫണ്ടിൽ അയച്ചതിനേക്കാൾ {spoken_money(-left, 'ml')} കൂടുതൽ ചെലവായി.",
        )
    return (
        f"🏠 ഹോം ഫണ്ട്: {money(left)} ബാക്കി",
        f"ഹോം ഫണ്ടിൽ {spoken_money(left, 'ml')} ബാക്കിയുണ്ട്.",
    )


# --- FinBoy സ്വയം പണം അയക്കുന്നയാൾക്ക് അയക്കുന്നത് --------------------------------------------------

LOW_BUTTONS = ("പണം അയച്ചു", "പിന്നീട്")
LOW_LATER = "👍 ശരി. പണം അയക്കുമ്പോൾ ഇവിടെ പറയൂ, ഉദാ. *വീട്ടിലേക്ക് 50000 അയച്ചു*."


def left_value(left: int) -> str:
    return money(left) if left >= 0 else f"₹0 ({money(-left)} കൂടുതൽ ചെലവായി)"


def lasts_value(days: int | None) -> str:
    if days is None:
        return "ഇപ്പോൾ പറയാനാവില്ല"
    return f"ഏകദേശം {days} ദിവസം" if days else "ഒരു ദിവസത്തിൽ താഴെ"


def low_message(left: int, days: int | None) -> str:
    lines = ["🏠 നിങ്ങളുടെ ഹോം ഫണ്ടിൽ പണം കുറവാണ്.", f"ബാക്കി: *{left_value(left)}*"]
    lasts = [f"എത്ര ദിവസത്തേക്ക്: {lasts_value(days)}"] if days is not None else []
    return "\n".join(lines + lasts)


def week_message(added: int, spent: int, left: int, biggest: str | None) -> str:
    lines = ["🏠 ഈ ആഴ്ച നിങ്ങളുടെ ഹോം ഫണ്ട്", f"ചേർത്തത്: {money(added)}", f"ചെലവ്: {money(spent)}"]
    lines.append(f"ബാക്കി: *{left_value(left)}*")
    return "\n".join(lines + ([f"കൂടുതൽ ചെലവായത്: {label(biggest)}"] if biggest else []))


PRIVATE, USE_FUND = "🔒 സ്വകാര്യം", "🏠 ഹോം ഫണ്ടിൽ നിന്ന്"
PRIVATE_LINE = "🔒 സ്വകാര്യം: ഹോം ഫണ്ടിൽ നിന്നല്ല"
PRIVATE_SPEECH = "സ്വകാര്യമായി വച്ചു."


def kept_private(name: str | None) -> str:
    return f"🔒 സ്വകാര്യമായി വച്ചു. ഇത് ഹോം ഫണ്ടിൽ നിന്ന് കുറയില്ല, {name or 'പണം അയക്കുന്നയാൾ'} കാണുകയുമില്ല."


BACK_IN_FUND = "🏠 ഇത് വീണ്ടും ഹോം ഫണ്ടിലുണ്ട്."
NOTHING_TO_HIDE = "ഒരു ചെലവ് ഹോം ഫണ്ടിൽ കൂട്ടേണ്ടെങ്കിൽ കൂടെ *സ്വകാര്യം* എന്ന് എഴുതൂ, ഉദാ. *ചെരുപ്പ് 900 സ്വകാര്യം*."
CASH = "🏧 ATM-ൽ നിന്ന് പണം എടുക്കുന്നത് ചെലവല്ല, അതുകൊണ്ട് ഒന്നും ചേർത്തില്ല. ചെലവാക്കുമ്പോൾ പറയൂ."
CASH_SPEECH = "എ ടി എമ്മിൽ നിന്ന് പണം എടുക്കുന്നത് ചെലവല്ല. ചെലവാക്കുമ്പോൾ പറയൂ."
FREE_FOR_YOU = "🏠 FinBoy നിങ്ങൾക്ക് സൗജന്യമാണ്. ചെലവ് അയച്ചാൽ മതി, ഉദാ. *മീൻ 500*."
TYPE_VOICE = "🎙️ ഇപ്പോൾ എഴുതി അയക്കൂ, ഉദാ. *പാൽ 200*."
TYPE_PHOTO = "📷 ഇപ്പോൾ തുക എഴുതി അയക്കൂ, ഉദാ. *മരുന്ന് 450*."
TYPE_FILE = "📄 ഇപ്പോൾ ഇവിടെ ഫയൽ വായിക്കാൻ കഴിയില്ല. ചെലവ് എഴുതി അയക്കൂ, ഉദാ. *പാൽ 200*."

# --- ക്രമീകരണങ്ങൾ --------------------------------------------------------------------------------

SETTINGS_ASK = "⚙️ എന്താണ് മാറ്റേണ്ടത്?"
SETTINGS_OPEN, SETTINGS_SECTION = "തിരഞ്ഞെടുക്കൂ", "ഹോം ഫണ്ട്"
ROW_LOW_OFF, ROW_LOW_ON = "കുറയുമ്പോൾ മെസേജ് വേണ്ട", "കുറയുമ്പോൾ മെസേജ് വേണം"
ROW_WEEK_OFF, ROW_WEEK_ON = "ആഴ്ചക്കണക്ക് വേണ്ട", "ആഴ്ചക്കണക്ക് വേണം"
ROW_LIMIT, ROW_INVITE = "കുറവിന്റെ പരിധി മാറ്റാം", "ക്ഷണം അയക്കാം"
ROW_NAME = "എന്റെ പേര് മാറ്റാം"
ROW_CLOSE, ROW_LEAVE = "ഹോം ഫണ്ട് നിർത്താം", "ഹോം ഫണ്ട് വിടാം"
ROW_HIDE_TOTALS, ROW_SHARE_TOTALS = "ഇനം തിരിച്ച് കാണിക്കേണ്ട", "ഇനം തിരിച്ച് കാണിക്കാം"
ROW_HIDE_ENTRIES, ROW_SHARE_ENTRIES = "ഓരോ ചെലവും മറയ്ക്കാം", "ഓരോ ചെലവും കാണിക്കാം"
LOW_ON = "🔔 ശരി. ഹോം ഫണ്ടിൽ പണം കുറയുമ്പോൾ ഞാൻ പറയാം."
LOW_OFF = "🔕 ശരി. പണം കുറയുമ്പോൾ ഇനി മെസേജ് അയക്കില്ല."
WEEK_ON = "🔔 ശരി. ആഴ്ചയിൽ ഒരിക്കൽ കണക്ക് അയക്കാം."
WEEK_OFF = "🔕 ശരി. ഇനി ആഴ്ചക്കണക്ക് അയക്കില്ല."


def limit_ask(limit: int | None, automatic: bool) -> str:
    now = "" if limit is None else f"ബാക്കി {money(limit)}-ൽ താഴെയാകുമ്പോൾ ഞാൻ പറയുന്നുണ്ട്. "
    auto = "" if automatic else " അല്ലെങ്കിൽ *auto* എന്ന് അയക്കൂ, ഞാൻ തന്നെ തീരുമാനിക്കാം."
    return f"{now}പുതിയ പരിധി രൂപയിൽ അയക്കൂ, ഉദാ. *5000*.{auto}"


def limit_set(limit: int) -> str:
    return f"✅ ബാക്കി {money(limit)}-ൽ താഴെയാകുമ്പോൾ ഞാൻ പറയാം."


LIMIT_AUTO = "✅ അവസാനം അയച്ച പണത്തിന്റെ ഏകദേശം അഞ്ചിലൊന്ന് ബാക്കിയാകുമ്പോൾ ഞാൻ പറയാം."


def share_entries_ask(name: str | None) -> str:
    return (
        f"ഓരോ ചെലവും {name or 'പണം അയക്കുന്നയാൾ'} കാണട്ടെ? എന്തിന്, ഏത് ദിവസം, എത്ര എന്ന് അവർ കാണും. "
        "സ്വകാര്യമായവയും മെസേജുകളും വോയ്സ് നോട്ടുകളും കാണില്ല."
    )


def share_totals_ask(name: str | None) -> str:
    return f"പലചരക്ക്, ബില്ലുകൾ എന്നിവയുടെ ആകെ തുക {name or 'പണം അയക്കുന്നയാൾ'} കാണട്ടെ? വാങ്ങുന്ന ഓരോ സാധനവും കാണില്ല."


def hide_totals_ask(name: str | None) -> str:
    return (
        "പലചരക്ക്, ബില്ലുകൾ എന്നിവയുടെ ആകെ തുക മറയ്ക്കട്ടെ? ചേർത്തതും ചെലവും ബാക്കിയും "
        f"{name or 'പണം അയക്കുന്നയാൾ'} തുടർന്നും കാണും."
    )


def hide_entries_ask(name: str | None) -> str:
    return f"ഓരോ ചെലവും മറയ്ക്കട്ടെ? ഇനി മുതൽ ആകെ തുക മാത്രമേ {name or 'പണം അയക്കുന്നയാൾ'} കാണൂ."


SHARE, HIDE, KEEP = "കാണിക്കൂ", "മറയ്ക്കൂ", "മാറ്റേണ്ട"
SHARED = "✅ ഇനി മുതൽ കാണാം."
HIDDEN = "🔒 ഇനി മുതൽ കാണില്ല."
UNCHANGED = "👍 ശരി, ഒന്നും മാറ്റിയിട്ടില്ല."

# --- വിടൽ ---------------------------------------------------------------------------------------


def close_ask(name: str | None) -> str:
    return (
        "ഹോം ഫണ്ട് നിർത്തട്ടെ? വീട്ടിൽ എത്ര ബാക്കിയുണ്ടെന്ന് പിന്നെ നിങ്ങൾക്ക് കാണാനാവില്ല. "
        f"{name or 'വീട്ടുകാർ'} സ്വന്തം കണക്ക് തുടരും, ഒന്നും മായ്ക്കില്ല."
    )


def leave_ask(name: str | None) -> str:
    return (
        f"ഹോം ഫണ്ട് വിടട്ടെ? ഇനി മുതൽ {name or 'പണം അയക്കുന്നയാൾ'} ഒന്നും കാണില്ല. നിങ്ങളുടെ കണക്കുകൾ "
        "ഇവിടെത്തന്നെ ഉണ്ടാകും."
    )


CLOSE, LEAVE, STAY = "നിർത്തൂ", "വിടാം", "വേണ്ട, തുടരാം"
CLOSED = "✅ ഹോം ഫണ്ട് നിർത്തി. വീണ്ടും തുടങ്ങാൻ *ഹോം ഫണ്ട്* എന്ന് അയക്കൂ."


def left_fund(name: str | None) -> str:
    return (
        f"✅ നിങ്ങൾ ഹോം ഫണ്ട് വിട്ടു. ഇനി {name or 'പണം അയക്കുന്നയാൾ'} ഒന്നും കാണില്ല. നിങ്ങളുടെ കണക്കെഴുത്ത് "
        "പഴയതുപോലെ തുടരാം."
    )


def ended(day: date, by: str) -> str:
    if by == "admin":
        return f"🏠 ഹോം ഫണ്ട് {_on(day)} നിർത്തി."
    who = (
        f"വീട്ടുകാർ {_on(day)} ഹോം ഫണ്ട് വിട്ടു"
        if by == "home"
        else f"പണം അയക്കുന്നയാൾ {_on(day)} ഹോം ഫണ്ട് നിർത്തി"
    )
    return f"🏠 {who}."


AGAIN_BELOW = "വീണ്ടും തുടങ്ങാൻ താഴെ അമർത്തൂ."
AGAIN = "വീണ്ടും തുടങ്ങാൻ *ഹോം ഫണ്ട്* എന്ന് അയക്കൂ."


# --- ഒരിക്കൽ പറയുന്നത് -----------------------------------------------------------------------------

MENTION_PAYER = "🏠 വീട്ടിലേക്ക് പതിവായി പണം അയക്കാറുണ്ടോ? ഹോം ഫണ്ടിൽ ബാക്കി എത്രയെന്ന് നിങ്ങൾക്കും വീട്ടുകാർക്കും കാണാം."
MENTION_HOME = (
    "🏠 വീട്ടുചെലവിന് ആരെങ്കിലും നിങ്ങൾക്ക് പണം അയക്കാറുണ്ടോ? ഹോം ഫണ്ട് ഉണ്ടെങ്കിൽ ബാക്കി എത്രയെന്ന് അവർക്ക് "
    "ചോദിക്കാതെ അറിയാം."
)
TELL_ME, NO_MENTION = "കൂടുതൽ പറയൂ", "വേണ്ട, നന്ദി"
HELP_LINE = "🏠 വീട്ടിലേക്ക് പണം അയക്കാറുണ്ടോ, അതോ കിട്ടാറുണ്ടോ? *ഹോം ഫണ്ട്* എന്ന് അയക്കൂ."

# --- പണം അയക്കുന്നയാൾക്ക് മാത്രം ----------------------------------------------------------------------

START_CARD = (
    "*ഹോം ഫണ്ട്: 30 ദിവസം സൗജന്യം 💛*\n\n"
    "ബാക്കി എത്രയെന്ന് എപ്പോഴും കാണാം, ആഴ്ചയിൽ ഒരു കണക്കും പണം കുറയുമ്പോൾ മെസേജും കിട്ടും. നിങ്ങൾക്കും "
    "വീട്ടുകാർക്കും Premium ഇതിലുണ്ട്.\n\n"
    "30 ദിവസം സൗജന്യം, പിന്നെ മാസം ₹299 അല്ലെങ്കിൽ വർഷം ₹2,999. എപ്പോൾ വേണമെങ്കിലും റദ്ദാക്കാം. വീട്ടുകാർ "
    "പണം നൽകേണ്ട."
)
START_BUTTON = "30 ദിവസം സൗജന്യം"


def paused_lead(entries: int) -> str:
    return f"വീട്ടുകാർ ഹോം ഫണ്ടിൽ {entries} ചെലവുകൾ ചേർത്തു. ബാക്കി എത്രയെന്ന് തുടർന്നും കാണാൻ സൗജന്യ മാസം തുടങ്ങൂ.\n\n"


PAUSED = (
    "🏠 ഹോം ഫണ്ടിൽ നിങ്ങളുടെ ഭാഗം ഇപ്പോൾ നിർത്തിവച്ചിരിക്കുന്നു. ഒന്നും മായ്ച്ചിട്ടില്ല. തുടരാൻ finboy.io-യിൽ ഹോം "
    "ഫണ്ട് തുറക്കൂ."
)
STOPPED_LEAD = (
    "പേയ്മെന്റ് നിന്നതുകൊണ്ട് നിങ്ങളുടെ ഹോം ഫണ്ട് നിർത്തിവച്ചിരിക്കുന്നു. ഒന്നും മായ്ച്ചിട്ടില്ല, വീട്ടുകാരുടെ "
    "കണക്ക് തുടരുന്നുണ്ട്.\n\n"
)
RESTART_CARD = (
    "*ഹോം ഫണ്ട്*\n\n"
    "ബാക്കി എത്രയെന്ന് എപ്പോഴും കാണാം, ആഴ്ചയിൽ ഒരു കണക്കും പണം കുറയുമ്പോൾ മെസേജും കിട്ടും. നിങ്ങൾക്കും "
    "വീട്ടുകാർക്കും Premium ഇതിലുണ്ട്.\n\n"
    "മാസം ₹299 അല്ലെങ്കിൽ വർഷം ₹2,999. എപ്പോൾ വേണമെങ്കിലും റദ്ദാക്കാം. വീട്ടുകാർ പണം നൽകേണ്ട."
)
RESTART_BUTTON = "ഹോം ഫണ്ട് തുടരാം"


def plan_on(price: int, day: str | None) -> str:
    text = "🏠 നിങ്ങളുടെ ഹോം ഫണ്ട് ഓണാണ്, നിങ്ങൾക്കും വീട്ടുകാർക്കുമുള്ള Premium സഹിതം."
    return text + (f" അടുത്ത പേയ്മെന്റ്: {day}-ന് {money(price)}." if day else "")


PLAN_ATTENTION = "⚠️ ഹോം ഫണ്ടിന്റെ പേയ്മെന്റിൽ പ്രശ്നമുണ്ട്. ശരിയാക്കാൻ finboy.io-യിൽ Plan തുറക്കൂ."


def payment_failed(link: str) -> str:
    return f"⚠️ ഹോം ഫണ്ടിന്റെ പേയ്മെന്റ് നടന്നില്ല. ബാക്കി എത്രയെന്ന് തുടർന്നും കാണാൻ ഇത് തുറക്കൂ:\n{link}"


def stop_autopay_ask(day: str | None) -> str:
    text = "ഹോം ഫണ്ടിന്റെ AutoPay നിർത്തട്ടെ? ഇനി പണം ഈടാക്കില്ല"
    return text + (f", {day} വരെ ഫണ്ട് കാണാം." if day else ".")


AUTOPAY_STOPS = "\nഅതിന്റെ AutoPay-യും നിർത്തും, ഇനി പണം ഈടാക്കില്ല."
AUTOPAY_OFF = "\nഅതിന്റെ AutoPay നിർത്തി. ഇനി പണം ഈടാക്കില്ല."
AUTOPAY_STOPPING = "\nഅതിന്റെ AutoPay നിർത്തുകയാണ്. ഇപ്പോൾ നടന്നില്ലെങ്കിൽ ഞാൻ വീണ്ടും ശ്രമിക്കും."
