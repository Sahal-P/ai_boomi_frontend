import { HOME_FUND_PRICE, TRIAL_DAYS } from "./pricing.ts";

/** The words of /home-fund and /ml/home-fund. The two chats aren't here: they are FinBoy's own
 *  replies, in fund-chat.json. */
export type FundLandingCopy = {
  path: string;
  other: { href: string; lang: string; label: string };
  skip: string;
  metadata: { title: string; description: string };
  start: Record<"chat" | "dashboard" | "loading" | "web", string>;
  hero: { eyebrow: string; title: string; body: string; assurances: readonly string[]; terms: [string, string, string] };
  chats: { title: string; body: string; payer: string; home: string; today: string; you: string; example: string };
  steps: { title: string; items: readonly { title: string; body: string }[] };
  sees: { title: string; body: string; yes: { title: string; items: readonly string[] }; no: { title: string; items: readonly string[] } };
  price: { title: string; month: [string, string]; year: string; free: string; items: readonly string[]; paying: string };
  questions: { title: string; items: readonly { question: string; answer: string }[] };
  close: string;
};

const { month, year } = HOME_FUND_PRICE;

export const FUND_LANDING: Record<"en" | "ml", FundLandingCopy> = {
  en: {
    path: "/home-fund",
    other: { href: "/ml/home-fund", lang: "ml", label: "മലയാളം" },
    skip: "Skip to content",
    metadata: {
      title: "Home Fund: know what's left at home | FinBoy",
      description:
        "You send the money, your family spends it. With a Home Fund on WhatsApp, you both see what's left. Free to start, and your family never pays.",
    },
    start: { chat: "Start on WhatsApp", dashboard: "Open your Home Fund", loading: "Open FinBoy", web: "Get started" },
    hero: {
      eyebrow: "Home Fund",
      title: "Know what's left at home, without asking.",
      body: "You send money home from abroad. Your family tells FinBoy what it spends, on WhatsApp. You both see what's left.",
      assurances: ["No app to install", "No bank login", "Your family never pays"],
      terms: [
        `Free to start. After ${TRIAL_DAYS} days free, the person who sends the money pays ${month} a month or ${year} a year. By continuing, you agree to our `,
        "Terms",
        ".",
      ],
    },
    chats: {
      title: "Two chats. One balance.",
      body: "Each of you writes in your own chat, in your own language. What's left is the same on both phones.",
      payer: "The phone abroad",
      home: "The phone at home",
      today: "Today",
      you: "You",
      example: "An invented example. The replies and buttons are the ones FinBoy sends.",
    },
    steps: {
      title: "How it starts",
      items: [
        { title: "Send “Hi”", body: "The message is ready when you tap the button. FinBoy asks whether you send the money or you're at home." },
        { title: "Forward the invitation", body: "Pick your family on WhatsApp and send it. They tap ✅ Join. No password, and nothing to install." },
        { title: "Carry on as usual", body: "You say what you sent. They say what they spent: typed, as a voice note, or as a photo of the bill." },
      ],
    },
    sees: {
      title: "What you see, and what you don't",
      body: "Your family sees this list before they join, and can change what they share at any time.",
      yes: {
        title: "You see",
        items: [
          "Money added, and what's spent",
          "What's left, and about how many days it may last",
          "Totals like groceries or bills, unless your family hides them",
        ],
      },
      no: {
        title: "You don't see",
        items: [
          "Anything your family keeps private",
          "Their messages, voice notes and photos",
          "Each thing they buy, unless they choose to share it",
        ],
      },
    },
    price: {
      title: "One price, for the person who sends the money",
      month: [month, " a month"],
      year: `or ${year} a year`,
      free: `First ${TRIAL_DAYS} days free.`,
      items: [
        "What's left at home, any time you ask",
        "One summary a week, and a message when it runs low",
        "FinBoy Premium for you and your family",
        "Your family never pays, and never sees a price",
      ],
      paying: "Pay through Razorpay with UPI AutoPay or an Indian card. Cancel any time: your side pauses, and nothing is deleted.",
    },
    questions: {
      title: "Before you start",
      items: [
        {
          question: "Does FinBoy hold or move the money?",
          answer: "No. You send it the way you do today. FinBoy only keeps count of what was sent and what was spent.",
        },
        {
          question: "What does my family have to do?",
          answer: "Tap Join once in WhatsApp, then send what they spend, like “fish 500”. They never need the website, a password or a payment.",
        },
        {
          question: "Can they keep something to themselves?",
          answer: "Yes. They add the word “personal”, or tap 🔒 Private. It doesn't come out of the Home Fund, and you can't see it.",
        },
        {
          question: "I send dirhams, not rupees",
          answer: "Say it as you sent it, like “sent 2000 AED home”. FinBoy asks how many rupees arrived and counts those.",
        },
        {
          question: "How do I pay from abroad?",
          answer: "With UPI AutoPay from an Indian bank account, or with an Indian card. Cards from other countries don't work yet.",
        },
        {
          question: "What if I stop paying?",
          answer: "Your side pauses and nothing is deleted. Your family's diary goes on as before, and they aren't told.",
        },
        {
          question: "Which languages?",
          answer: "English, Hindi and Malayalam, typed or spoken. You and your family can each use your own.",
        },
      ],
    },
    close: "Start today. It takes one message.",
  },
  ml: {
    path: "/ml/home-fund",
    other: { href: "/home-fund", lang: "en", label: "English" },
    skip: "ഉള്ളടക്കത്തിലേക്ക്",
    metadata: {
      title: "ഹോം ഫണ്ട്: വീട്ടിൽ എത്ര ബാക്കിയുണ്ടെന്ന് അറിയാം | FinBoy",
      description:
        "പണം അയക്കുന്നത് നിങ്ങൾ, ചെലവാക്കുന്നത് വീട്ടുകാർ. WhatsApp-ലെ ഹോം ഫണ്ടിൽ ബാക്കി എത്രയെന്ന് രണ്ടുപേർക്കും കാണാം. തുടങ്ങാൻ സൗജന്യം.",
    },
    start: { chat: "WhatsApp-ൽ തുടങ്ങാം", dashboard: "ഹോം ഫണ്ട് തുറക്കാം", loading: "FinBoy തുറക്കാം", web: "തുടങ്ങാം" },
    hero: {
      eyebrow: "ഹോം ഫണ്ട്",
      title: "വീട്ടിൽ പണം എത്ര ബാക്കിയുണ്ടെന്ന് ചോദിക്കാതെ അറിയാം.",
      body: "വിദേശത്ത് നിന്ന് പണം അയക്കുന്നത് നിങ്ങൾ. ചെലവ് വീട്ടുകാർ WhatsApp-ൽ FinBoy-യോട് പറയും. ബാക്കി എത്രയെന്ന് രണ്ടുപേർക്കും കാണാം.",
      assurances: ["ആപ്പ് വേണ്ട", "ബാങ്ക് ലോഗിൻ വേണ്ട", "വീട്ടുകാർ പണം നൽകേണ്ട"],
      terms: [
        `തുടങ്ങാൻ സൗജന്യം. ${TRIAL_DAYS} ദിവസത്തെ സൗജന്യത്തിന് ശേഷം പണം അയക്കുന്നയാൾക്ക് മാസം ${month} അല്ലെങ്കിൽ വർഷം ${year}. തുടരുന്നതിലൂടെ നിങ്ങൾ ഞങ്ങളുടെ `,
        "നിബന്ധനകൾ",
        " അംഗീകരിക്കുന്നു.",
      ],
    },
    chats: {
      title: "രണ്ട് ചാറ്റ്, ഒരൊറ്റ ബാക്കി",
      body: "ഓരോരുത്തരും സ്വന്തം ചാറ്റിൽ, സ്വന്തം ഭാഷയിൽ. ബാക്കി തുക രണ്ട് ഫോണിലും ഒന്നുതന്നെ.",
      payer: "വിദേശത്തെ ഫോൺ",
      home: "വീട്ടിലെ ഫോൺ",
      today: "ഇന്ന്",
      you: "നിങ്ങൾ",
      example: "ഇത് ഒരു ഉദാഹരണം മാത്രം. മറുപടികളും ബട്ടണുകളും FinBoy അയക്കുന്നവ തന്നെ.",
    },
    steps: {
      title: "എങ്ങനെ തുടങ്ങാം",
      items: [
        {
          title: "“നമസ്കാരം” അയക്കൂ",
          body: "ബട്ടൺ അമർത്തിയാൽ മെസേജ് തയ്യാറായിരിക്കും. നിങ്ങൾ പണം അയക്കുന്നയാളാണോ വീട്ടിലുള്ളയാളാണോ എന്ന് FinBoy ചോദിക്കും.",
        },
        {
          title: "ക്ഷണം അയച്ചുകൊടുക്കൂ",
          body: "WhatsApp-ൽ വീട്ടുകാരെ തിരഞ്ഞെടുത്ത് അയക്കൂ. അവർ ✅ ചേരാം അമർത്തിയാൽ മതി. പാസ്‌വേഡ് വേണ്ട, ഒന്നും ഇൻസ്റ്റാൾ ചെയ്യേണ്ട.",
        },
        {
          title: "പതിവുപോലെ തുടരൂ",
          body: "അയച്ച പണം നിങ്ങൾ പറയൂ. ചെലവ് വീട്ടുകാർ പറയും: എഴുതിയോ, വോയ്സ് നോട്ടായോ, ബില്ലിന്റെ ഫോട്ടോയായോ.",
        },
      ],
    },
    sees: {
      title: "നിങ്ങൾ എന്ത് കാണും, എന്ത് കാണില്ല",
      body: "ചേരുന്നതിന് മുമ്പ് വീട്ടുകാർ ഈ പട്ടിക കാണും. എന്ത് പങ്കുവെക്കണമെന്ന് അവർക്ക് എപ്പോൾ വേണമെങ്കിലും മാറ്റാം.",
      yes: {
        title: "നിങ്ങൾ കാണും",
        items: [
          "ചേർത്ത പണവും ആകെ ചെലവും",
          "ബാക്കി എത്ര, ഏകദേശം എത്ര ദിവസത്തേക്ക്",
          "പലചരക്കോ ബില്ലുകളോ പോലുള്ളവയുടെ ആകെ തുക, വീട്ടുകാർ മറച്ചിട്ടില്ലെങ്കിൽ",
        ],
      },
      no: {
        title: "നിങ്ങൾ കാണില്ല",
        items: [
          "വീട്ടുകാർ സ്വകാര്യമായി വെച്ചത്",
          "അവരുടെ മെസേജുകളും വോയ്സ് നോട്ടുകളും ഫോട്ടോകളും",
          "വാങ്ങുന്ന ഓരോ സാധനവും, അവർ പങ്കുവെച്ചാൽ ഒഴികെ",
        ],
      },
    },
    price: {
      title: "ഒരൊറ്റ വില, പണം അയക്കുന്നയാൾക്ക് മാത്രം",
      month: [`മാസം ${month}`, ""],
      year: `അല്ലെങ്കിൽ വർഷം ${year}`,
      free: `ആദ്യത്തെ ${TRIAL_DAYS} ദിവസം സൗജന്യം.`,
      items: [
        "വീട്ടിൽ ബാക്കി എത്രയെന്ന് എപ്പോൾ ചോദിച്ചാലും അറിയാം",
        "ആഴ്ചയിൽ ഒരു കണക്കും, പണം കുറയുമ്പോൾ ഒരു മെസേജും",
        "നിങ്ങൾക്കും വീട്ടുകാർക്കും FinBoy Premium",
        "വീട്ടുകാർ പണം നൽകേണ്ട, വില അവരെ കാണിക്കുകയുമില്ല",
      ],
      paying: "Razorpay വഴി UPI AutoPay അല്ലെങ്കിൽ ഇന്ത്യൻ കാർഡ് ഉപയോഗിച്ച് നൽകാം. എപ്പോൾ വേണമെങ്കിലും റദ്ദാക്കാം: നിങ്ങളുടെ വശം താൽക്കാലികമായി നിൽക്കും, ഒന്നും മായില്ല.",
    },
    questions: {
      title: "തുടങ്ങും മുമ്പ്",
      items: [
        {
          question: "പണം FinBoy കൈകാര്യം ചെയ്യുമോ?",
          answer: "ഇല്ല. ഇപ്പോൾ അയക്കുന്നതുപോലെ തന്നെ നിങ്ങൾ പണം അയക്കും. എത്ര അയച്ചു, എത്ര ചെലവായി എന്ന കണക്ക് മാത്രമാണ് FinBoy സൂക്ഷിക്കുന്നത്.",
        },
        {
          question: "വീട്ടുകാർ എന്താണ് ചെയ്യേണ്ടത്?",
          answer: "WhatsApp-ൽ ഒരു തവണ ചേരാം അമർത്തുക. പിന്നെ ചെലവ് അയക്കുക, ഉദാ. “മീൻ 500”. വെബ്സൈറ്റോ പാസ്‌വേഡോ പണമോ വേണ്ട.",
        },
        {
          question: "അവർക്ക് ചിലത് സ്വകാര്യമായി വെക്കാമോ?",
          answer: "വെക്കാം. “സ്വകാര്യം” എന്ന് ചേർത്താൽ മതി, അല്ലെങ്കിൽ 🔒 സ്വകാര്യം അമർത്തുക. അത് ഹോം ഫണ്ടിൽ നിന്ന് കുറയില്ല, നിങ്ങൾ കാണുകയുമില്ല.",
        },
        {
          question: "ഞാൻ അയക്കുന്നത് ദിർഹമാണ്, രൂപയല്ല",
          answer: "അയച്ചതുപോലെ പറയൂ, ഉദാ. “വീട്ടിലേക്ക് 2000 ദിർഹം അയച്ചു”. എത്ര രൂപ കിട്ടിയെന്ന് FinBoy ചോദിക്കും, കണക്കിൽ വരുന്നത് രൂപയാണ്.",
        },
        {
          question: "വിദേശത്ത് നിന്ന് എങ്ങനെ പണം നൽകും?",
          answer: "ഇന്ത്യൻ ബാങ്ക് അക്കൗണ്ടിൽ നിന്ന് UPI AutoPay, അല്ലെങ്കിൽ ഇന്ത്യൻ കാർഡ്. മറ്റ് രാജ്യങ്ങളിലെ കാർഡുകൾ ഇപ്പോൾ എടുക്കില്ല.",
        },
        {
          question: "പണം നൽകുന്നത് നിർത്തിയാലോ?",
          answer: "നിങ്ങളുടെ വശം താൽക്കാലികമായി നിൽക്കും, ഒന്നും മായില്ല. വീട്ടുകാരുടെ ഡയറി പഴയതുപോലെ തുടരും, അവരെ അറിയിക്കുകയുമില്ല.",
        },
        {
          question: "ഏതൊക്കെ ഭാഷകളിൽ?",
          answer: "മലയാളം, ഇംഗ്ലീഷ്, ഹിന്ദി. എഴുതാം, പറയാം. നിങ്ങൾക്കും വീട്ടുകാർക്കും വേറെ വേറെ ഭാഷയാവാം.",
        },
      ],
    },
    close: "ഇന്നുതന്നെ തുടങ്ങാം. ഒരു മെസേജ് മതി.",
  },
};
