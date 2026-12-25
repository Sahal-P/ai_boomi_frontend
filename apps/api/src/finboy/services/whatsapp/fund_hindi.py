"""होम फंड की सीधी-सादी हिंदी (docs/home-fund-round/contract.md); `fund_english` के ही नाम।"""

from datetime import date

from finboy.core.clock import today_ist
from finboy.services.assistant.language import money, spoken_money
from finboy.services.whatsapp.hindi import date_label, label

# --- शुरू करना ----------------------------------------------------------------------------------

START = (
    "🏠 आपका और घर वालों का एक ही हिसाब। पैसे भेजने वाला रकम जोड़ता है, घर वाले खर्च भेजते हैं, और "
    "कितना बचा है यह दोनों को दिखता है। आप किस तरफ़ हैं?"
)
I_SEND, AT_HOME, NOT_NOW = "पैसे भेजने वाले", "घर वाले", "अभी नहीं"
LATER = "👍 ठीक है। जब चाहें *होम फंड* भेजिए।"
NAME_ASK_PAYER = "घर वालों को कौन सा नाम दिखे? बस नाम भेजिए, जैसे *अर्जुन*।"
NAME_ASK_HOME = "उन्हें कौन सा नाम दिखे? बस नाम भेजिए, जैसे *माँ*।"
LANGUAGE_ASK = "घर वाले कौन सी भाषा बोलते हैं?"
READY_PAYER = (
    "✅ आपका होम फंड तैयार है। घर वालों को WhatsApp पर न्योता भेजिए। यह एक बार, 7 दिन के अंदर काम करेगा।"
)
READY_HOME = (
    "✅ आपका होम फंड तैयार है। जो पैसे भेजते हैं, उन्हें WhatsApp पर न्योता भेजिए। यह एक बार, 7 दिन के "
    "अंदर काम करेगा।\n\n"
    "उन्हें दिखेगा: कितना पैसा जुड़ा, कितना खर्च हुआ, कितना बचा, और राशन या बिल जैसे कुल खर्च। आपकी हर "
    "ख़रीदारी, मैसेज और वॉइस नोट नहीं दिखेंगे।"
)
SEND_INVITATION = "📨 न्योता भेजें"


def invitation(link: str) -> str:
    return (
        "🏠 मैंने FinBoy पर होम फंड शुरू किया है, ताकि घर का कितना पैसा बचा है यह हम दोनों को पता रहे। "
        f"जुड़ने के लिए दबाइए: {link}"
    )


# --- जुड़ना --------------------------------------------------------------------------------------


def join_home(name: str | None) -> str:
    who, them = (f"{name} ने", f"{name} को") if name else ("आपके परिवार ने", "उन्हें")
    return (
        f"🏠 {who} आपको होम फंड में बुलाया है। {them} दिखेगा: कितना पैसा जुड़ा, कितना खर्च हुआ, कितना "
        "बचा, और राशन या बिल जैसे कुल खर्च। आपकी हर ख़रीदारी, मैसेज और वॉइस नोट नहीं दिखेंगे। जुड़ने पर "
        "आप FinBoy की शर्तें मानते हैं: finboy.io/terms"
    )


def join_payer(name: str | None) -> str:
    who = f"{name} ने" if name else "घर वालों ने"
    return (
        f"🏠 {who} आपको होम फंड में बुलाया है। आप घर भेजे पैसे जोड़िए, {name or 'घर वाले'} घर का खर्च "
        "भेजेंगे, और कितना बचा है यह दोनों को दिखेगा। जुड़ने पर आप FinBoy की शर्तें मानते हैं: "
        "finboy.io/terms"
    )


JOIN, NO_THANKS = "✅ जुड़ें", "नहीं, धन्यवाद"
JOINED_HOME = (
    "✅ आप जुड़ गए! अब जो खर्च हो, बस भेजिए, जैसे *दूध 60*, या बोलकर। हर बार बताऊँगा कि कितना बचा है।"
)
JOINED_PAYER = (
    "✅ आप जुड़ गए! जब घर पैसे भेजें, यहाँ बताइए, जैसे *घर 50000 भेजे*। हर बार बताऊँगा कि कितना बचा है।"
)
JOIN_DECLINED = "👍 ठीक है। किसी को कुछ नहीं दिखेगा।"
INVITE_GONE = (
    "यह न्योता इस्तेमाल हो चुका है या इसका समय निकल गया है। घर वालों से नया न्योता भेजने को कहिए।\n"
    "FinBoy अकेले इस्तेमाल करना हो तो बस खर्च भेजिए, जैसे *चाय 20*।"
)
INVITE_OWN = "यह आपका अपना न्योता है। इसे घर वालों को भेजिए, वे अपने फ़ोन से जुड़ेंगे।"
INVITE_IN_FUND = (
    "आप पहले से एक होम फंड में हैं। इसमें जुड़ने के लिए पहले *होम फंड छोड़ो* भेजिए, फिर न्योते को दोबारा दबाइए।"
)


def named(name: str) -> str:
    return f"👍 उन्हें *{name}* दिखेगा।"


def joined_notice() -> str:
    return "घर वाले FinBoy पर आपके होम फंड में जुड़ गए हैं। जब घर पैसे भेजें, यहाँ बताइए, जैसे: घर 50000 भेजे"


def payer_joined(name: str | None) -> str:
    return f"🏠 {name or 'पैसे भेजने वाले'} आपके होम फंड में जुड़ गए हैं। अब जो खर्च हो, बस भेजिए, जैसे *दूध 60*।"


# --- अभी का हिसाब --------------------------------------------------------------------------------

NOT_JOINED_PAYER = "⏳ घर वाले अभी नहीं जुड़े हैं। आप न्योता फिर से भेज सकते हैं।"
NOT_JOINED_HOME = "⏳ पैसे भेजने वाले अभी नहीं जुड़े हैं।"
MONEY_SENT, SETTINGS = "➕ पैसे भेजे", "⚙️ सेटिंग"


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
    lines = ["🏠 *होम फंड*", f"💰 इस महीने जोड़े: {money(added)}"]
    lines.append(f"💸 इस महीने खर्च: {money(spent)}")
    if not known:
        lines.append("अभी तक पैसे नहीं जोड़े गए।")
        speech = f"इस महीने {spoken_money(spent, 'hi')} खर्च हुए। अभी तक पैसे नहीं जोड़े गए।"
    elif left < 0:
        lines.append(f"⚠️ भेजे गए पैसे से {money(-left)} ज़्यादा खर्च")
        speech = f"भेजे गए पैसे से {spoken_money(-left, 'hi')} ज़्यादा खर्च हुए।"
    else:
        lasts = f" · {lasts_value(days)}" if days is not None else ""
        lines.append(f"{'⚠️ कम बचा है: ' if low else '🏠 बचे हैं: '}{money(left)}{lasts}")
        speech = f"होम फंड में {spoken_money(left, 'hi')} बचे हैं।"
    if top:
        lines.append("🏷️ सबसे ज़्यादा: " + " · ".join(f"{label(c)} {money(a)}" for c, a in top))
    if link:
        lines.append(f"और देखें: {link}")
    return "\n".join(lines), speech


# --- घर भेजे पैसे --------------------------------------------------------------------------------

ADD_ASK = "कितने रुपये भेजे? बस रकम भेजिए, जैसे *50000*, या *2000 AED, 46000*।"
RUPEES_ASK = "घर पर कितने रुपये पहुँचे? बस रकम भेजिए, जैसे *46000*।"
RUPEES_ASK_SPEECH = "घर पर कितने रुपये पहुँचे?"


def _when(day: date) -> str:
    return "" if day == today_ist() else f"\n📅 {date_label(day)}"


def added(amount: int, left: int | None, foreign: str | None, day: date) -> tuple[str, str]:
    note = f" ({foreign})" if foreign else ""
    text = f"✅ होम फंड में जोड़ दिया: {money(amount)}{note}।"
    speech = f"होम फंड में {spoken_money(amount, 'hi')} जोड़ दिए।"
    if left is not None:
        text += f" {_left(left)}"
        speech += f" {_left_speech(left)}"
    return text + _when(day), speech


def _left(left: int) -> str:
    if left >= 0:
        return f"बचे हैं: {money(left)}"
    return f"भेजे गए पैसे से {money(-left)} ज़्यादा खर्च"


def _left_speech(left: int) -> str:
    if left >= 0:
        return f"{spoken_money(left, 'hi')} बचे हैं।"
    return f"भेजे गए पैसे से {spoken_money(-left, 'hi')} ज़्यादा खर्च हुए।"


def same_money(name: str | None, amount: int, day: date) -> str:
    return (
        f"⚠️ {name or 'घर वालों'} ने {date_label(day)} को {money(amount)} पहले ही जोड़े हैं। क्या यह "
        "वही पैसा है?"
    )


def same_as_mine(amount: int, day: date) -> str:
    return f"⚠️ आपने {date_label(day)} को होम फंड में {money(amount)} पहले ही जोड़े हैं। क्या यह वही पैसा है?"


SAME, BOTH = "हाँ, वही है", "नहीं, यह भी जोड़ें"


def counted_once(left: int | None) -> str:
    return "👍 एक ही बार गिना।" + (f" {_left(left)}" if left is not None else "")


def topup_removed(amount: int, left: int | None) -> str:
    text = f"↩️ होम फंड से हटा दिया: {money(amount)}।"
    return text + (f" {_left(left)}" if left is not None else "")


TOPUP_AMOUNT_ASK = "सही रकम कितने रुपये है? बस रकम भेजिए।"


def topup_fixed(amount: int, left: int | None) -> str:
    return f"✏️ अब {money(amount)}।" + (f" {_left(left)}" if left is not None else "")


ENTRY_ASK_PAYER = "🏠 क्या यह होम फंड के लिए था?"


def entry_ask_home(name: str | None) -> str:
    if name is None:
        return "🏠 क्या यह पैसा होम फंड के लिए है?"
    return f"🏠 क्या यह {name} ने होम फंड के लिए भेजा है?"


YES, NO = "✅ हाँ", "❌ नहीं"
ENTRY_KEPT = "👍 ठीक है, यह वैसे ही रहेगा।"

# --- घर के हर खर्च के बाद ------------------------------------------------------------------------


def left_line(left: int, spent: int, known: bool) -> tuple[str, str]:
    if not known:
        return (
            f"🏠 होम फंड: अब तक {money(spent)} खर्च",
            f"होम फंड से अब तक {spoken_money(spent, 'hi')} खर्च हुए।",
        )
    if left < 0:
        return (
            f"🏠 होम फंड: भेजे गए पैसे से {money(-left)} ज़्यादा खर्च",
            f"होम फंड में भेजे गए पैसे से {spoken_money(-left, 'hi')} ज़्यादा खर्च हुए।",
        )
    return (
        f"🏠 होम फंड: {money(left)} बचे हैं",
        f"होम फंड में {spoken_money(left, 'hi')} बचे हैं।",
    )


# --- FinBoy खुद पैसे भेजने वाले को क्या भेजता है ----------------------------------------------------

LOW_BUTTONS = ("पैसे भेज दिए", "बाद में")
LOW_LATER = "👍 ठीक है। जब पैसे भेजें, यहाँ बताइए, जैसे *घर 50000 भेजे*।"


def left_value(left: int) -> str:
    return money(left) if left >= 0 else f"₹0 ({money(-left)} ज़्यादा खर्च)"


def lasts_value(days: int | None) -> str:
    if days is None:
        return "अभी पता नहीं"
    return f"करीब {days} दिन" if days else "एक दिन से भी कम"


def low_message(left: int, days: int | None) -> str:
    lines = ["🏠 आपके होम फंड में कम पैसा बचा है।", f"बचे हैं: *{left_value(left)}*"]
    return "\n".join(lines + ([f"कितना चलेगा: {lasts_value(days)}"] if days is not None else []))


def week_message(added: int, spent: int, left: int, biggest: str | None) -> str:
    lines = ["🏠 इस हफ्ते आपका होम फंड", f"जोड़े: {money(added)}", f"खर्च: {money(spent)}"]
    lines.append(f"बचे: *{left_value(left)}*")
    return "\n".join(lines + ([f"सबसे ज़्यादा: {label(biggest)}"] if biggest else []))


PRIVATE, USE_FUND = "🔒 निजी", "🏠 होम फंड से"
PRIVATE_LINE = "🔒 निजी: होम फंड से नहीं"
PRIVATE_SPEECH = "निजी रखा।"


def kept_private(name: str | None) -> str:
    return f"🔒 निजी रखा। यह होम फंड से नहीं कटेगा और {name or 'पैसे भेजने वाले'} को नहीं दिखेगा।"


BACK_IN_FUND = "🏠 यह फिर से होम फंड में है।"
NOTHING_TO_HIDE = "कोई खर्च होम फंड से बाहर रखना हो तो साथ में *निजी* लिखिए, जैसे *जूते 900 निजी*।"
CASH = "🏧 ATM से पैसे निकालना खर्च नहीं है, इसलिए कुछ नहीं जोड़ा। जब खर्च करें तब बताइए।"
CASH_SPEECH = "ATM से पैसे निकालना खर्च नहीं है। जब खर्च करें तब बताइए।"
FREE_FOR_YOU = "🏠 FinBoy आपके लिए मुफ़्त है। जो खर्च हो, बस भेजिए, जैसे *दूध 60*।"
TYPE_VOICE = "🎙️ अभी लिखकर भेजिए, जैसे *दूध 200*।"
TYPE_PHOTO = "📷 अभी रकम लिखकर भेजिए, जैसे *दवाई 450*।"
TYPE_FILE = "📄 अभी मैं यहाँ फ़ाइल नहीं पढ़ सकता। खर्च लिखकर भेजिए, जैसे *दूध 200*।"

# --- सेटिंग --------------------------------------------------------------------------------------

SETTINGS_ASK = "⚙️ क्या बदलना है?"
SETTINGS_OPEN, SETTINGS_SECTION = "चुनिए", "होम फंड"
ROW_LOW_OFF, ROW_LOW_ON = "कम पैसे का मैसेज बंद", "कम पैसे का मैसेज चालू"
ROW_WEEK_OFF, ROW_WEEK_ON = "हफ़्ते का हिसाब बंद", "हफ़्ते का हिसाब चालू"
ROW_LIMIT, ROW_INVITE = "कम पैसे की सीमा बदलें", "न्योता भेजें"
ROW_NAME = "मेरा नाम बदलें"
ROW_CLOSE, ROW_LEAVE = "होम फंड बंद करें", "होम फंड छोड़ें"
ROW_HIDE_TOTALS, ROW_SHARE_TOTALS = "राशन-बिल कुल छिपाएँ", "राशन-बिल कुल दिखाएँ"
ROW_HIDE_ENTRIES, ROW_SHARE_ENTRIES = "हर खर्च छिपाएँ", "हर खर्च दिखाएँ"
LOW_ON = "🔔 ठीक है। होम फंड में पैसा कम होने पर बताऊँगा।"
LOW_OFF = "🔕 ठीक है। पैसा कम होने पर अब मैसेज नहीं आएगा।"
WEEK_ON = "🔔 ठीक है। हफ़्ते में एक बार हिसाब मिलेगा।"
WEEK_OFF = "🔕 ठीक है। अब हफ़्ते का हिसाब नहीं आएगा।"


def limit_ask(limit: int | None, automatic: bool) -> str:
    now = "" if limit is None else f"अभी {money(limit)} से कम बचने पर बताता हूँ। "
    auto = "" if automatic else " या *auto* भेजिए, मैं खुद तय कर लूँगा।"
    return f"{now}नई सीमा रुपये में भेजिए, जैसे *5000*।{auto}"


def limit_set(limit: int) -> str:
    return f"✅ {money(limit)} से कम बचने पर बताऊँगा।"


LIMIT_AUTO = "✅ पिछली बार भेजे पैसे का करीब पाँचवाँ हिस्सा बचने पर बताऊँगा।"


def share_entries_ask(name: str | None) -> str:
    return (
        f"{name or 'पैसे भेजने वाले'} को हर खर्च दिखाएँ? उन्हें दिखेगा कि किस पर, किस दिन और कितना खर्च "
        "हुआ। निजी खर्च, आपके मैसेज और वॉइस नोट छिपे रहेंगे।"
    )


def share_totals_ask(name: str | None) -> str:
    return f"{name or 'पैसे भेजने वाले'} को राशन या बिल जैसे कुल खर्च दिखाएँ? हर ख़रीदारी नहीं दिखेगी।"


def hide_totals_ask(name: str | None) -> str:
    return (
        f"राशन या बिल जैसे कुल खर्च छिपाएँ? {name or 'पैसे भेजने वाले'} को तब भी दिखेगा कि कितना जुड़ा, "
        "कितना खर्च हुआ और कितना बचा।"
    )


def hide_entries_ask(name: str | None) -> str:
    return f"हर खर्च छिपाएँ? अब से {name or 'पैसे भेजने वाले'} को सिर्फ़ कुल रकम दिखेगी।"


SHARE, HIDE, KEEP = "दिखाएँ", "छिपाएँ", "ऐसे ही रहने दें"
SHARED = "✅ अब से दिखेगा।"
HIDDEN = "🔒 अब से नहीं दिखेगा।"
UNCHANGED = "👍 ठीक है, कुछ नहीं बदला।"

# --- छोड़ना ---------------------------------------------------------------------------------------


def close_ask(name: str | None) -> str:
    return (
        "होम फंड बंद कर दूँ? घर पर कितना बचा है, यह फिर आपको नहीं दिखेगा। "
        f"{name or 'घर वालों'} की डायरी चलती रहेगी और कुछ मिटेगा नहीं।"
    )


def leave_ask(name: str | None) -> str:
    return f"होम फंड छोड़ दें? अब से {name or 'पैसे भेजने वाले'} को कुछ नहीं दिखेगा। आपकी डायरी आपके पास रहेगी।"


CLOSE, LEAVE, STAY = "बंद करें", "छोड़ें", "रहने दें"
CLOSED = "✅ होम फंड बंद हो गया। फिर से शुरू करने के लिए *होम फंड* भेजिए।"


def left_fund(name: str | None) -> str:
    return (
        f"✅ आपने होम फंड छोड़ दिया। अब {name or 'पैसे भेजने वाले'} को कुछ नहीं दिखेगा। आपकी डायरी पहले "
        "जैसी चलती रहेगी।"
    )


def ended(day: date, by: str) -> str:
    when = date_label(day)
    if by == "admin":
        return f"🏠 होम फंड {when} को बंद हो गया।"
    who = (
        f"घर वालों ने {when} को होम फंड छोड़ दिया"
        if by == "home"
        else f"पैसे भेजने वाले ने {when} को होम फंड बंद कर दिया"
    )
    return f"🏠 {who}।"


AGAIN_BELOW = "फिर से शुरू करने के लिए नीचे दबाइए।"
AGAIN = "फिर से शुरू करने के लिए *होम फंड* भेजिए।"


# --- एक बार बताना ---------------------------------------------------------------------------------

MENTION_PAYER = "🏠 क्या आप अक्सर घर पैसे भेजते हैं? होम फंड में आप और घर वाले, दोनों देख सकते हैं कि कितना बचा है।"
MENTION_HOME = "🏠 क्या कोई आपको घर के लिए पैसे भेजता है? होम फंड में वे बिना पूछे देख सकते हैं कि कितना बचा है।"
TELL_ME, NO_MENTION = "और बताइए", "नहीं, धन्यवाद"
HELP_LINE = "🏠 घर पैसे भेजते हैं, या घर पर पैसे मिलते हैं? *होम फंड* भेजिए।"

# --- सिर्फ़ पैसे भेजने वाले के लिए ------------------------------------------------------------------

START_CARD = (
    "*होम फंड: 30 दिन मुफ़्त 💛*\n\n"
    "जब चाहें देखिए कितना बचा है, हर हफ्ते एक हिसाब पाइए, और पैसा कम होने पर मैसेज। आपके और घर वालों "
    "के लिए Premium इसी में है।\n\n"
    "30 दिन मुफ़्त, फिर ₹299 महीना या ₹2,999 साल। कभी भी रद्द करें। घर वालों को कुछ नहीं देना है।"
)
START_BUTTON = "30 दिन मुफ़्त शुरू"


def paused_lead(entries: int) -> str:
    return (
        f"घर वालों ने होम फंड में {entries} खर्च जोड़े हैं। कितना बचा है यह देखते रहने के लिए अपना मुफ़्त "
        "महीना शुरू कीजिए।\n\n"
    )


PAUSED = (
    "🏠 होम फंड में आपकी तरफ़ का हिसाब रुका हुआ है। कुछ मिटा नहीं है। जारी रखने के लिए finboy.io पर होम फंड "
    "खोलिए।"
)
STOPPED_LEAD = (
    "आपका होम फंड रुका हुआ है, क्योंकि उसका भुगतान रुक गया है। कुछ मिटा नहीं है और घर वालों की डायरी चल "
    "रही है।\n\n"
)
RESTART_CARD = (
    "*होम फंड*\n\n"
    "जब चाहें देखिए कितना बचा है, हर हफ्ते एक हिसाब पाइए, और पैसा कम होने पर मैसेज। आपके और घर वालों "
    "के लिए Premium इसी में है।\n\n"
    "₹299 महीना या ₹2,999 साल। कभी भी रद्द करें। घर वालों को कुछ नहीं देना है।"
)
RESTART_BUTTON = "होम फंड जारी रखें"


def plan_on(price: int, day: str | None) -> str:
    text = "🏠 आपका होम फंड चालू है, आपके और घर वालों के Premium के साथ।"
    return text + (f" अगला भुगतान: {day} को {money(price)}।" if day else "")


PLAN_ATTENTION = "⚠️ होम फंड के भुगतान में समस्या है। ठीक करने के लिए finboy.io पर Plan खोलिए।"


def payment_failed(link: str) -> str:
    return f"⚠️ होम फंड का भुगतान नहीं हो पाया। कितना बचा है यह देखते रहने के लिए इसे खोलिए:\n{link}"


def stop_autopay_ask(day: str | None) -> str:
    text = "होम फंड का AutoPay बंद कर दूँ? आगे कोई पैसा नहीं कटेगा"
    return text + (f", और {day} तक आप फंड देख पाएँगे।" if day else "।")


AUTOPAY_STOPS = "\nइसका AutoPay भी बंद हो जाएगा, आगे कोई पैसा नहीं कटेगा।"
AUTOPAY_OFF = "\nइसका AutoPay बंद हो गया। अब कोई पैसा नहीं कटेगा।"
AUTOPAY_STOPPING = "\nइसका AutoPay बंद कर रहा हूँ। अभी न हो पाया तो कोशिश करता रहूँगा।"
