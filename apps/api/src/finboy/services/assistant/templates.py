"""Trusted templates; neither models nor email/question text compose financial claims."""

from finboy.core.languages import Language
from finboy.services.assistant.language import money, spoken_money

DISCLAIMER = (
    "This models cash flow from FinBoy's tracked records. "
    "It is not a recommendation to purchase any security."
)
RECORDS_NOTE = "Based on email-derived and confirmed records. Your actual bank balance may differ."

# Each style shares the same engine facts, while speech always uses a native script.
COPY: dict[str, dict[str, str]] = {
    "en": {
        # Totals and balance (docs/totals-round): engine figures, no model.
        "totals": (
            "Spent today {today} · this week {week} · this month {month}. Money in this "
            "month: {income}."
        ),
        "totals_span": "Spent in this period: {spent}. Money in: {income}.",
        "totals_top": "Most this month:",
        "totals_top_span": "Most on:",
        "totals_category": (
            "Spent on {category}: today {today} · this week {week} · this month {month}."
        ),
        "totals_category_span": "Spent on {category} in this period: {spent}.",
        "balance_left": (
            "Left this month: {left} ({income} in, {spent} spent). This is from your records,"
            " not your bank balance."
        ),
        "balance_short": (
            "{short} more went out than came in this month ({income} in, {spent} spent). This"
            " is from your records, not your bank balance."
        ),
        "balance_left_span": (
            "Left in this period: {left} ({income} in, {spent} spent). This is from your "
            "records, not your bank balance."
        ),
        "balance_short_span": (
            "{short} more went out than came in during this period ({income} in, {spent} spent)."
        ),
        "balance_no_income": (
            "No money in is recorded yet, so what's left can't be worked out. Spent so far: "
            "{spent}."
        ),
        "budget_left": "This month's budget is {limit}: {left} left ({spent} spent).",
        "budget_over": "This month's budget is {limit}: over by {over} ({spent} spent).",
        "spending_query": "Confirmed net spending in this period: {value}.",
        "category_spending": "Confirmed net spending for {category} in this period: {value}.",
        "income_query": "Tracked income in this period: {value}.",
        "unallocated_query": "Estimated unallocated amount: {value}.",
        "upcoming_commitments": "Unpaid tracked obligations, including overdue: {value}.",
        "simulation": (
            "Tracked income: {income}. Confirmed net outflows: {outflows}. Tracked"
            " unpaid obligations (including overdue): {upcoming}. "
            "Proposed monthly commitment: {proposed}. "
            "Estimated unallocated amount after the proposal: {remaining}."
        ),
        "merchant_lookup": (
            "Matching confirmed records are shown below. Individual amounts are "
            "evidence, not a calculated merchant total."
        ),
        "pending": "{count} items awaiting confirmation are excluded.",
        "coverage": RECORDS_NOTE,
        "decline": (
            "I cannot recommend a fund, stock, or portfolio. I can explain "
            "bookkeeping concepts or model a monthly commitment against tracked "
            "cash flow."
        ),
        "scope": (
            "I can answer questions about your email-derived ledger, obligations, "
            "and cash-flow simulations."
        ),
        "clarify": (
            "Please specify one monthly rupee amount or a period as YYYY-MM. I can "
            "report confirmed records and model monthly commitments."
        ),
        "empty": "There are no matching confirmed records in this period.",
        "sip": (
            "A SIP is a scheduled periodic investment. A cash-flow simulation "
            "checks how a proposed payment affects tracked available money; it does"
            " not predict returns or recommend a fund."
        ),
        "emi": (
            "An EMI is a scheduled loan instalment. FinBoy treats an upcoming "
            "instalment as an obligation and a confirmed payment according to its "
            "ledger category."
        ),
        "upi": (
            "UPI is a payment system. A payment notification is evidence to "
            "reconcile with other records, not proof of your account's available "
            "funds."
        ),
        "diversification": (
            "Diversification spreads exposure across investments. It does not "
            "remove risk. I can offer neutral education and cash-flow simulations."
        ),
        "index_fund": (
            "An index fund aims to track a specified market index. Fees, tracking "
            "differences, and market risk affect outcomes. I cannot select a fund "
            "for you."
        ),
    },
    "hi": {
        # Totals and balance (docs/totals-round): engine figures, no model.
        "totals": "आज खर्च {today} · इस हफ्ते {week} · इस महीने {month}। इस महीने आए: {income}।",
        "totals_span": "इस अवधि में खर्च: {spent}। आए: {income}।",
        "totals_top": "इस महीने सबसे ज़्यादा:",
        "totals_top_span": "सबसे ज़्यादा:",
        "totals_category": "{category} पर खर्च: आज {today} · इस हफ्ते {week} · इस महीने {month}।",
        "totals_category_span": "इस अवधि में {category} पर खर्च: {spent}।",
        "balance_left": (
            "इस महीने बचे: {left} ({income} आए, {spent} खर्च)। यह आपके दर्ज हिसाब से है, बैंक बैलेंस नहीं।"
        ),
        "balance_short": (
            "इस महीने आए से {short} ज़्यादा खर्च हुए ({income} आए, {spent} खर्च)। यह आपके "
            "दर्ज हिसाब से है, बैंक बैलेंस नहीं।"
        ),
        "balance_left_span": (
            "इस अवधि में बचे: {left} ({income} आए, {spent} खर्च)। यह आपके दर्ज हिसाब से है, बैंक बैलेंस नहीं।"
        ),
        "balance_short_span": ("इस अवधि में आए से {short} ज़्यादा खर्च हुए ({income} आए, {spent} खर्च)।"),
        "balance_no_income": (
            "अभी कोई आमदनी दर्ज नहीं है, इसलिए बचे पैसे नहीं निकल सकते। अब तक खर्च: {spent}।"
        ),
        "budget_left": "इस महीने का बजट {limit}: {left} बचे ({spent} खर्च)।",
        "budget_over": "इस महीने का बजट {limit}: {over} से पार ({spent} खर्च)।",
        "spending_query": "इस अवधि में पुष्टि किया गया शुद्ध खर्च: {value}।",
        "category_spending": "इस अवधि में {category} पर पुष्टि किया गया शुद्ध खर्च: {value}।",
        "income_query": "इस अवधि में दर्ज आय: {value}।",
        "unallocated_query": "अनुमानित अनावंटित राशि: {value}।",
        "upcoming_commitments": "बकाया सहित अवैतनिक दर्ज दायित्व: {value}।",
        "simulation": (
            "दर्ज आय: {income}। पुष्टि किया गया शुद्ध खर्च: {outflows}। अवैतनिक "
            "भुगतान: {upcoming}। प्रस्तावित मासिक भुगतान: {proposed}। प्रस्ताव के "
            "बाद अनुमानित अनावंटित राशि: {remaining}।"
        ),
        "merchant_lookup": (
            "संबंधित पुष्टि किए गए रिकॉर्ड नीचे हैं। अलग-अलग राशियाँ साक्ष्य हैं; यह व्यापारी का कुल खर्च नहीं है।"
        ),
        "pending": "पुष्टि की प्रतीक्षा में {count} रिकॉर्ड गणना से बाहर हैं।",
        "coverage": (
            "यह ईमेल से मिले और पुष्टि किए गए रिकॉर्ड पर आधारित है। आपके बैंक खाते "
            "की वास्तविक उपलब्ध राशि अलग हो सकती है।"
        ),
        "decline": (
            "मैं किसी फंड, शेयर या पोर्टफोलियो की सिफारिश नहीं कर सकता। मैं लेखांकन"
            " समझा सकता हूँ या दर्ज नकदी प्रवाह पर मासिक भुगतान का प्रभाव दिखा सकता"
            " हूँ।"
        ),
        "scope": ("मैं ईमेल से मिले लेजर, अवैतनिक भुगतान और नकदी प्रवाह के बारे में प्रश्नों का उत्तर दे सकता हूँ।"),
        "clarify": (
            "कृपया रुपये में एक मासिक राशि या वर्ष और महीने की अवधि स्पष्ट करें। "
            "मैं पुष्टि किए गए रिकॉर्ड और मासिक भुगतान का मॉडल दिखा सकता हूँ।"
        ),
        "empty": "इस अवधि में संबंधित पुष्टि किए गए रिकॉर्ड नहीं हैं।",
        "sip": (
            "एस आई पी एक नियमित अंतराल पर किया जाने वाला निवेश है। नकदी प्रवाह का "
            "मॉडल दर्ज धन पर प्रस्तावित भुगतान का असर दिखाता है। यह रिटर्न का "
            "अनुमान या फंड की सिफारिश नहीं है।"
        ),
        "emi": (
            "ई एम आई ऋण की नियमित किस्त है। आने वाली किस्त एक दायित्व है और पुष्टि "
            "किया गया भुगतान लेजर में दर्ज होता है।"
        ),
        "upi": (
            "यू पी आई एक भुगतान प्रणाली है। भुगतान की सूचना अन्य रिकॉर्ड से मिलाने "
            "का साक्ष्य है, उपलब्ध धन का प्रमाण नहीं।"
        ),
        "diversification": (
            "विविधीकरण निवेश को अलग-अलग क्षेत्रों में बाँटता है। इससे जोखिम समाप्त "
            "नहीं होता। मैं सामान्य जानकारी और नकदी प्रवाह का मॉडल दे सकता हूँ।"
        ),
        "index_fund": (
            "इंडेक्स फंड किसी बाज़ार सूचकांक का अनुसरण करता है। शुल्क और बाज़ार "
            "जोखिम परिणाम को प्रभावित करते हैं। मैं आपके लिए फंड नहीं चुन सकता।"
        ),
    },
    "ml": {
        # Totals and balance (docs/totals-round): engine figures, no model.
        "totals": "ഇന്ന് ചെലവ് {today} · ഈ ആഴ്ച {week} · ഈ മാസം {month}. ഈ മാസം വന്നത്: {income}.",
        "totals_span": "ഈ കാലയളവിലെ ചെലവ്: {spent}. വന്നത്: {income}.",
        "totals_top": "ഈ മാസം കൂടുതൽ:",
        "totals_top_span": "കൂടുതൽ:",
        "totals_category": "{category} — ഇന്ന് {today} · ഈ ആഴ്ച {week} · ഈ മാസം {month}.",
        "totals_category_span": "{category} — ഈ കാലയളവിലെ ചെലവ്: {spent}.",
        "balance_left": (
            "ഈ മാസം ബാക്കി: {left} ({income} വന്നു, {spent} ചെലവായി). ഇത് നിങ്ങൾ ചേർത്ത "
            "കണക്കിൽ നിന്നാണ്, ബാങ്ക് ബാലൻസ് അല്ല."
        ),
        "balance_short": (
            "ഈ മാസം വന്നതിനേക്കാൾ {short} കൂടുതൽ ചെലവായി ({income} വന്നു, {spent} ചെലവായി). "
            "ഇത് നിങ്ങൾ ചേർത്ത കണക്കിൽ നിന്നാണ്, ബാങ്ക് ബാലൻസ് അല്ല."
        ),
        "balance_left_span": (
            "ഈ കാലയളവിൽ ബാക്കി: {left} ({income} വന്നു, {spent} ചെലവായി). ഇത് നിങ്ങൾ ചേർത്ത "
            "കണക്കിൽ നിന്നാണ്, ബാങ്ക് ബാലൻസ് അല്ല."
        ),
        "balance_short_span": (
            "ഈ കാലയളവിൽ വന്നതിനേക്കാൾ {short} കൂടുതൽ ചെലവായി ({income} വന്നു, {spent} ചെലവായി)."
        ),
        "balance_no_income": (
            "വരവ് ഒന്നും ഇതുവരെ ചേർത്തിട്ടില്ല, അതുകൊണ്ട് ബാക്കി കണക്കാക്കാൻ പറ്റില്ല. ഇതുവരെ ചെലവ്: {spent}."
        ),
        "budget_left": "ഈ മാസത്തെ ബജറ്റ് {limit}: ബാക്കി {left} ({spent} ചെലവായി).",
        "budget_over": "ഈ മാസത്തെ ബജറ്റ് {limit}: {over} കവിഞ്ഞു ({spent} ചെലവായി).",
        "spending_query": "ഈ കാലയളവിലെ സ്ഥിരീകരിച്ച അറ്റ ചെലവ്: {value}.",
        "category_spending": ("ഈ കാലയളവിൽ {category} എന്ന വിഭാഗത്തിലെ സ്ഥിരീകരിച്ച അറ്റ ചെലവ്: {value}."),
        "income_query": "ഈ കാലയളവിൽ രേഖപ്പെടുത്തിയ വരുമാനം: {value}.",
        "unallocated_query": "കണക്കാക്കിയ നീക്കിവയ്ക്കാത്ത തുക: {value}.",
        "upcoming_commitments": "കുടിശ്ശിക ഉൾപ്പെടെയുള്ള അടയ്ക്കാത്ത രേഖപ്പെടുത്തിയ ബാധ്യതകൾ: {value}.",
        "simulation": (
            "രേഖപ്പെടുത്തിയ വരുമാനം: {income}. സ്ഥിരീകരിച്ച അറ്റ ചെലവ്: {outflows}."
            " അടയ്ക്കാത്ത ബാധ്യതകൾ: {upcoming}. നിർദ്ദേശിച്ച പ്രതിമാസ തുക: "
            "{proposed}. നിർദ്ദേശത്തിനു ശേഷം കണക്കാക്കിയ നീക്കിവയ്ക്കാത്ത തുക: "
            "{remaining}."
        ),
        "merchant_lookup": (
            "ബന്ധപ്പെട്ട സ്ഥിരീകരിച്ച രേഖകൾ താഴെ കാണാം. ഓരോ തുകയും തെളിവാണ്; വ്യാപാരിയുടെ ആകെ ചെലവ് കണക്കാക്കിയിട്ടില്ല."
        ),
        "pending": "സ്ഥിരീകരണത്തിനായി കാത്തിരിക്കുന്ന {count} രേഖകൾ കണക്കിൽ ഉൾപ്പെടുത്തിയിട്ടില്ല.",
        "coverage": (
            "ഇത് ഇമെയിലുകളിൽ നിന്ന് ലഭിച്ചതും സ്ഥിരീകരിച്ചതുമായ രേഖകളെ "
            "അടിസ്ഥാനമാക്കുന്നു. ബാങ്ക് അക്കൗണ്ടിലെ യഥാർത്ഥ ലഭ്യമായ തുക "
            "വ്യത്യാസപ്പെടാം."
        ),
        "decline": (
            "ഒരു ഫണ്ടോ ഓഹരിയോ പോർട്ട്ഫോളിയോയോ നിർദ്ദേശിക്കാൻ എനിക്ക് കഴിയില്ല. "
            "കണക്കെടുപ്പ് വിശദീകരിക്കാനോ രേഖപ്പെടുത്തിയ പണമൊഴുക്കിൽ പ്രതിമാസ "
            "തുകയുടെ സ്വാധീനം കാണിക്കാനോ കഴിയും."
        ),
        "scope": (
            "ഇമെയിലിൽ നിന്നുള്ള കണക്കുകൾ, ബാധ്യതകൾ, പണമൊഴുക്കിന്റെ മാതൃകകൾ "
            "എന്നിവയെക്കുറിച്ചുള്ള ചോദ്യങ്ങൾക്ക് ഉത്തരം നൽകാം."
        ),
        "clarify": (
            "ദയവായി രൂപയിൽ ഒരു പ്രതിമാസ തുകയോ വർഷവും മാസവും ചേർന്ന കാലയളവോ "
            "വ്യക്തമാക്കുക. സ്ഥിരീകരിച്ച രേഖകളും പ്രതിമാസ തുകയുടെ മാതൃകയും "
            "കാണിക്കാം."
        ),
        "empty": "ഈ കാലയളവിൽ ബന്ധപ്പെട്ട സ്ഥിരീകരിച്ച രേഖകളില്ല.",
        "sip": (
            "എസ് ഐ പി നിശ്ചിത ഇടവേളകളിൽ നടത്തുന്ന നിക്ഷേപമാണ്. പണമൊഴുക്കിന്റെ മാതൃക"
            " രേഖപ്പെടുത്തിയ പണത്തിൽ നിർദ്ദേശിച്ച തുകയുടെ സ്വാധീനം കാണിക്കുന്നു. "
            "ഇത് ലാഭം പ്രവചിക്കുകയോ ഫണ്ട് നിർദ്ദേശിക്കുകയോ ചെയ്യുന്നില്ല."
        ),
        "emi": (
            "ഇ എം ഐ വായ്പയുടെ നിശ്ചിത ഗഡുവാണ്. വരാനിരിക്കുന്ന ഗഡു ഒരു ബാധ്യതയും സ്ഥിരീകരിച്ച അടവ് ലെജറിലെ രേഖയുമാണ്."
        ),
        "upi": (
            "യു പി ഐ ഒരു പണമിടപാട് സംവിധാനമാണ്. ഒരു അറിയിപ്പ് മറ്റു രേഖകളുമായി "
            "ഒത്തുനോക്കാനുള്ള തെളിവാണ്; ലഭ്യമായ പണത്തിന്റെ തെളിവല്ല."
        ),
        "diversification": (
            "വൈവിധ്യവൽക്കരണം നിക്ഷേപം വിവിധ മേഖലകളിലായി വിതരണം ചെയ്യുന്നു. ഇത് "
            "അപകടസാധ്യത ഇല്ലാതാക്കുന്നില്ല. പൊതുവിവരവും പണമൊഴുക്കിന്റെ മാതൃകയും "
            "നൽകാം."
        ),
        "index_fund": (
            "ഇൻഡക്സ് ഫണ്ട് ഒരു വിപണി സൂചികയെ പിന്തുടരാൻ ശ്രമിക്കുന്നു. ഫീസും "
            "വിപണിയിലെ അപകടസാധ്യതയും ഫലത്തെ ബാധിക്കും. നിങ്ങൾക്കായി ഫണ്ട് "
            "തിരഞ്ഞെടുക്കാനാവില്ല."
        ),
    },
    "hinglish": {
        # Totals and balance (docs/totals-round): engine figures, no model.
        "totals": (
            "Aaj kharch {today} · is hafte {week} · is mahine {month}. Is mahine aaye: {income}."
        ),
        "totals_span": "Is period ka kharch: {spent}. Aaye: {income}.",
        "totals_top": "Is mahine sabse zyada:",
        "totals_top_span": "Sabse zyada:",
        "totals_category": (
            "{category} par kharch: aaj {today} · is hafte {week} · is mahine {month}."
        ),
        "totals_category_span": "Is period mein {category} par kharch: {spent}.",
        "balance_left": (
            "Is mahine bache: {left} ({income} aaye, {spent} kharch). Yeh aapke darj hisaab "
            "se hai, bank balance nahi."
        ),
        "balance_short": (
            "Is mahine aaye se {short} zyada kharch hue ({income} aaye, {spent} kharch). Yeh "
            "aapke darj hisaab se hai, bank balance nahi."
        ),
        "balance_left_span": (
            "Is period mein bache: {left} ({income} aaye, {spent} kharch). Yeh aapke darj "
            "hisaab se hai, bank balance nahi."
        ),
        "balance_short_span": (
            "Is period mein aaye se {short} zyada kharch hue ({income} aaye, {spent} kharch)."
        ),
        "balance_no_income": (
            "Abhi koi aamdani darj nahi hai, isliye bache paise nahi nikal sakte. Ab tak "
            "kharch: {spent}."
        ),
        "budget_left": "Is mahine ka budget {limit}: {left} bache ({spent} kharch).",
        "budget_over": "Is mahine ka budget {limit}: {over} se paar ({spent} kharch).",
        "spending_query": "Is period ka confirmed net kharch: {value}.",
        "category_spending": "Is period mein {category} ka confirmed net kharch: {value}.",
        "income_query": "Is period ki recorded income: {value}.",
        "unallocated_query": "Estimated unallocated rakam: {value}.",
        "upcoming_commitments": "Overdue samet unpaid tracked payments: {value}.",
        "simulation": (
            "Recorded income: {income}. Confirmed net kharch: {outflows}. Unpaid"
            " payments: {upcoming}. Proposed monthly payment: {proposed}. Proposal "
            "ke baad estimated unallocated rakam: {remaining}."
        ),
        "merchant_lookup": (
            "Matching confirmed records neeche hain. Yeh individual evidence hai; "
            "merchant ka total calculate nahi kiya gaya."
        ),
        "pending": "Confirmation ke liye pending {count} records calculation se bahar hain.",
        "coverage": (
            "Yeh email-derived aur confirmed records par based hai. Bank mein "
            "actual available rakam alag ho sakti hai."
        ),
        "decline": (
            "Main fund, stock ya portfolio recommend nahi kar sakta. Bookkeeping "
            "samjha sakta hoon ya tracked cash flow par monthly payment model kar "
            "sakta hoon."
        ),
        "scope": (
            "Main email-derived ledger, upcoming payments aur cash-flow simulation "
            "ke sawalon ka jawab de sakta hoon."
        ),
        "clarify": "Ek monthly rupee amount ya YYYY-MM period batayein.",
        "empty": "Is period mein matching confirmed records nahi hain.",
        "sip": (
            "SIP regular interval par investment hai. Cash-flow model proposed "
            "payment ka tracked paise par asar dikhata hai; return prediction ya "
            "fund recommendation nahi."
        ),
        "emi": (
            "EMI loan ki regular instalment hai. Upcoming instalment obligation "
            "hai; confirmed payment ledger mein record hota hai."
        ),
        "upi": (
            "UPI ek payment system hai. Notification reconciliation ka evidence "
            "hai, available paise ka proof nahi."
        ),
        "diversification": (
            "Diversification investments ko alag exposures mein baantta hai. Risk khatam nahi hota."
        ),
        "index_fund": (
            "Index fund market index ko track karta hai. Fees aur market risk "
            "results ko affect karte hain. Main fund select nahi kar sakta."
        ),
    },
    "manglish": {
        # Totals and balance (docs/totals-round): engine figures, no model.
        "totals": (
            "Innu chelavu {today} · ee aazhcha {week} · ee maasam {month}. Ee maasam "
            "vannathu: {income}."
        ),
        "totals_span": "Ee periodile chelavu: {spent}. Vannathu: {income}.",
        "totals_top": "Ee maasam kooduthal:",
        "totals_top_span": "Kooduthal:",
        "totals_category": "{category} — innu {today} · ee aazhcha {week} · ee maasam {month}.",
        "totals_category_span": "{category} — ee periodile chelavu: {spent}.",
        "balance_left": (
            "Ee maasam baakki: {left} ({income} vannu, {spent} chelavayi). Ithu ningal "
            "chertha kanakkil ninnanu, bank balance alla."
        ),
        "balance_short": (
            "Ee maasam vannathinekkal {short} kooduthal chelavayi ({income} vannu, {spent} "
            "chelavayi). Ithu ningal chertha kanakkil ninnanu, bank balance alla."
        ),
        "balance_left_span": (
            "Ee periodil baakki: {left} ({income} vannu, {spent} chelavayi). Ithu ningal "
            "chertha kanakkil ninnanu, bank balance alla."
        ),
        "balance_short_span": (
            "Ee periodil vannathinekkal {short} kooduthal chelavayi ({income} vannu, {spent} "
            "chelavayi)."
        ),
        "balance_no_income": (
            "Varavu onnum ithuvare cherthittilla, athukondu baakki kanakkakkan pattilla. "
            "Ithuvare chelavu: {spent}."
        ),
        "budget_left": "Ee maasathe budget {limit}: baakki {left} ({spent} chelavayi).",
        "budget_over": "Ee maasathe budget {limit}: {over} kavinju ({spent} chelavayi).",
        "spending_query": "Ee periodile confirmed net chelavu: {value}.",
        "category_spending": "Ee periodil {category} categoryile confirmed net chelavu: {value}.",
        "income_query": "Ee periodil record cheytha varumanam: {value}.",
        "unallocated_query": "Kanakkakkiya neekkivaykkatha thuka: {value}.",
        "upcoming_commitments": "Kudishika ulppedeyulla adakkatha tracked badhyathakal: {value}.",
        "simulation": (
            "Record cheytha varumanam: {income}. Confirmed net chelavu: {outflows}."
            " Adakkatha badhyathakal: {upcoming}. Nirdeshicha prathimasa "
            "thuka: {proposed}. Athinu shesham kanakkakkiya neekkivaykkatha thuka: "
            "{remaining}."
        ),
        "merchant_lookup": (
            "Bandhappetta confirmed records thazhe undu. Oro thukayum evidence "
            "aanu; merchant total kanakkakkiyittilla."
        ),
        "pending": "Confirmation kathirikkunna {count} records kanakkil ulppeduthiyittilla.",
        "coverage": (
            "Email-derived confirmed records adisthanamakkiyathanu. Bankile "
            "yathartha labhyamaya thuka vyathyasappedam."
        ),
        "decline": (
            "Fund, stock, portfolio enniva recommend cheyyanavilla. Bookkeeping "
            "vivarikkam allenkil tracked cash flowil monthly payment model cheyyam."
        ),
        "scope": (
            "Email-derived ledger, badhyathakal, cash-flow simulation ennivayekkurichu chodikam."
        ),
        "clarify": "Oru monthly rupee thuka allenkil YYYY-MM period vyakthamakkuka.",
        "empty": "Ee periodil bandhappetta confirmed records illa.",
        "sip": (
            "SIP nischitha idavelakalil nadathunna nikshepam aanu. Cash-flow model "
            "proposed thukayude swadheenam kanikkunnu; labham pravachikkukayo fund "
            "nirdeshikkukayo cheyyunnilla."
        ),
        "emi": (
            "EMI vaypayude nischitha gadu aanu. Varanirikkunna gadu badhyathayum "
            "confirmed payment ledger recordum aanu."
        ),
        "upi": (
            "UPI oru payment system aanu. Notification mattu recordsumayi "
            "othunokkanulla evidence aanu; labhyamaya panathinte proof alla."
        ),
        "diversification": (
            "Diversification nikshepam pala mekhakalil vitharanam cheyyunnu. Risk illathakkunnilla."
        ),
        "index_fund": (
            "Index fund oru market index pinthudaran sramikkunnu. Feesum market "
            "riskum phalathine badhikkum. Fund thiranjedukkanavilla."
        ),
    },
}

for style, merchant, period in [
    (
        "en",
        "Confirmed gross spending: {gross}. Refunds and reversals: {refunds}. "
        "Net spending: {value}.",
        "Which period should I use? Choose today, yesterday, this month, last month, "
        "or a month like September.",
    ),
    (
        "hi",
        "पुष्टि किया गया कुल खर्च: {gross}। वापसी और उलटे भुगतान: {refunds}। शुद्ध खर्च: {value}।",
        "कौन सी अवधि चाहिए? आज, बीते कल, इस महीने, पिछले महीने या सितंबर जैसा कोई महीना चुनें।",
    ),
    (
        "ml",
        "സ്ഥിരീകരിച്ച ആകെ ചെലവ്: {gross}. മടക്കങ്ങളും തിരിച്ചിടലുകളും: {refunds}. അറ്റ ചെലവ്: {value}.",
        "ഏത് കാലയളവ് വേണം? ഇന്ന്, ഇന്നലെ, ഈ മാസം, കഴിഞ്ഞ മാസം അല്ലെങ്കിൽ സെപ്റ്റംബർ പോലെ ഒരു മാസം തിരഞ്ഞെടുക്കുക.",
    ),
    (
        "hinglish",
        "Confirmed kul kharch: {gross}. Refunds aur reversals: {refunds}. Net kharch: {value}.",
        "Kaunsa period chahiye? Aaj, beeta kal, is mahine, pichle mahine "
        "ya September jaisa koi mahina chunein.",
    ),
    (
        "manglish",
        "Confirmed aake chelavu: {gross}. Thirike kittiyathu: {refunds}. Net chelavu: {value}.",
        "Ethu period venam? Innu, innale, ee masam, kazhinja masam "
        "allenkil September pole oru masam thiranjedukkuka.",
    ),
]:
    COPY[style]["merchant_total"] = merchant
    COPY[style]["clarify_period"] = period
for style, text in {
    "en": "Which merchant should I match? Use the name shown in your records.",
    "hi": "किस व्यापारी का खर्च चाहिए? रिकॉर्ड में दिखा नाम बताएं।",
    "ml": "ഏത് വ്യാപാരിയുടെ ചെലവ് വേണം? രേഖകളിലുള്ള പേര് പറയുക.",
    "hinglish": "Kis merchant ka kharch chahiye? Records mein dikhne wala naam batayein.",
    "manglish": "Ethu merchantinte chelavu venam? Recordsilulla peru parayuka.",
}.items():
    COPY[style]["clarify_merchant"] = text


for style, text in {
    "en": (
        "Monthly proposals use the current month's tracked records. "
        "Use this month for a simulation, or ask about historical spending and income separately."
    ),
    "hi": (
        "मासिक प्रस्ताव इस महीने के दर्ज रिकॉर्ड पर आधारित हैं। "
        "मॉडल के लिए इस महीने को चुनें; पुराने खर्च और आय के बारे में अलग पूछें।"
    ),
    "ml": (
        "പ്രതിമാസ നിർദ്ദേശങ്ങൾക്ക് ഈ മാസത്തെ രേഖകൾ ഉപയോഗിക്കുന്നു. "
        "മാതൃകയ്ക്ക് ഈ മാസം തിരഞ്ഞെടുക്കുക; പഴയ ചെലവും വരുമാനവും വേറെ ചോദിക്കാം."
    ),
    "hinglish": (
        "Monthly proposal is mahine ke records par based hai. "
        "Simulation ke liye is mahine ko chunein; purana kharch aur income alag poochhein."
    ),
    "manglish": (
        "Monthly proposal ee masathe records upayogikkunnu. "
        "Simulationinu ee masam chodikuka; pazhaya chelavum varumanavum vere chodikam."
    ),
}.items():
    COPY[style]["clarify_simulation_period"] = text
for style, text in {
    "en": "Include one proposed monthly amount in rupees, such as 'Model 5000 monthly this month'.",
    "hi": "रुपये में एक मासिक प्रस्तावित राशि बताएं, जैसे 'इस महीने 5000 का मासिक मॉडल दिखाएं'।",
    "ml": "രൂപയിൽ ഒരു പ്രതിമാസ തുക പറയുക, ഉദാഹരണത്തിന് 'ഈ മാസം 5000 പ്രതിമാസം മാതൃക കാണിക്കുക'.",
    "hinglish": "Ek monthly rupee rakam batayein, jaise 'Is mahine 5000 monthly model karein'.",
    "manglish": "Monthly thuka rupayil parayuka; 'Ee masam 5000 model cheyyuka' pole.",
}.items():
    COPY[style]["clarify_amount"] = text

CATEGORY_NAMES: dict[str, tuple[str, str, str]] = {
    "food_dining": ("food and dining", "खाने", "ഭക്ഷണം"),
    "groceries": ("groceries", "किराने", "പലചരക്ക്"),
    "rent": ("rent", "किराये", "വാടക"),
    "transport": ("transport", "परिवहन", "ഗതാഗതം"),
    "shopping": ("shopping", "खरीदारी", "ഷോപ്പിംഗ്"),
    "utilities": ("utilities", "बुनियादी सेवाओं", "അടിസ്ഥാന സേവനങ്ങൾ"),
    "subscriptions": ("subscriptions", "सदस्यताओं", "വരിസംഖ്യ"),
    "travel": ("travel", "यात्रा", "വിനോദയാത്ര"),
    "health": ("health", "स्वास्थ्य", "ആരോഗ്യം"),
    "education": ("education", "शिक्षा", "വിദ്യാഭ്യാസം"),
    "investments": ("investments", "निवेश", "നിക്ഷേപം"),
    "loan_emi": ("loan instalments", "ऋण की किस्तों", "വായ്പാ ഗഡു"),
    "fees": ("fees", "शुल्क", "ഫീസ്"),
    "transfer": ("transfers", "अंतरण", "കൈമാറ്റം"),
    "other": ("other", "अन्य", "മറ്റുള്ളവ"),
    "salary": ("salary", "वेतन", "ശമ്പളം"),
    "other_income": ("other income", "अन्य आय", "മറ്റു വരുമാനം"),
    "farming": ("farming", "खेती", "കൃഷി"),
    "livestock": ("livestock", "पशुओं", "കന്നുകാലികൾ"),
    "phone_recharge": ("phone recharge", "मोबाइल रिचार्ज", "ഫോൺ റീചാർജ്"),
    "family_events": ("weddings and festivals", "शादी-त्योहारों", "കല്യാണവും ഉത്സവങ്ങളും"),
    "work": ("work", "काम", "ജോലി"),
    "friends": ("friends and outings", "दोस्तों और घूमने", "സുഹൃത്തുക്കൾ"),
    "remittance": ("money to or from family", "परिवार के लेन-देन", "കുടുംബത്തിനുള്ള പണം"),
    "wages": ("wages", "मज़दूरी", "കൂലി"),
    "farm_sales": ("farm sales", "फसल और दूध की बिक्री", "കാർഷിക വിൽപ്പന"),
    "govt_benefit": ("government payments", "सरकारी पैसों", "സർക്കാർ സഹായം"),
}


def render(
    key: str,
    style: str,
    language: Language,
    *,
    values: dict[str, int] | None = None,
    category: str | None = None,
    count: int = 0,
    speech: bool = False,
) -> str:
    chosen = language if speech else style
    replacements: dict[str, str | int] = {"count": count}
    for name, amount in (values or {}).items():
        replacements[name] = spoken_money(amount, language) if speech else money(amount)
    if category:
        names = CATEGORY_NAMES[category]
        replacements["category"] = names[{"en": 0, "hi": 1, "ml": 2}.get(chosen, 0)]
    result = COPY[chosen][key].format(**replacements)
    if speech:
        result = result.replace(
            "YYYY-MM", {"en": "year and month", "hi": "वर्ष और महीना", "ml": "വർഷവും മാസവും"}[language]
        )
    return result


def speech_disclaimer(language: Language) -> str:
    return {
        "en": DISCLAIMER,
        "hi": (
            "यह फ़िनबॉय के दर्ज रिकॉर्ड से नकदी प्रवाह का मॉडल है। यह किसी "
            "प्रतिभूति को खरीदने की सिफारिश नहीं है।"
        ),
        "ml": (
            "ഇത് ഫിൻബോയ് രേഖപ്പെടുത്തിയ കണക്കുകളെ അടിസ്ഥാനമാക്കിയ പണമൊഴുക്കിന്റെ "
            "മാതൃകയാണ്. ഏതെങ്കിലും നിക്ഷേപം വാങ്ങാനുള്ള നിർദ്ദേശമല്ല."
        ),
    }[language]
