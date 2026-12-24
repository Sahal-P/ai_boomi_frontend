// The WhatsApp pay page in the conversation's language (docs/subscription-round/contract.md).
// The rest of the web app is English; this page is opened from a Hindi or Malayalam chat.

import type { StopReason } from "./api/billing.ts";

export type PayLanguage = "en" | "hi" | "ml";

const LOCALES: Record<PayLanguage, string> = { en: "en-IN", hi: "hi-IN", ml: "ml-IN" };

export function payDate(value: string, language: PayLanguage): string {
  return new Intl.DateTimeFormat(LOCALES[language], {
    day: "numeric",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

export type PayWords = {
  title: string;
  perMonth: string;
  lead: string;
  benefits: [string, string, string, string];
  trial: (date: string) => string;
  next: (date: string) => string;
  pay: string;
  opening: string;
  numberShared: string;
  secure: string;
  autopay: string;
  unavailable: string;
  allSet: (date: string) => string;
  back: string;
  expired: string;
  loading: string;
  failedTitle: string;
  terms: string;
  refunds: string;
  result: {
    paid: string;
    trialStarted: string;
    paidThrough: (date: string) => string;
    autopay: string;
    done: string;
    scheduled: string;
    scheduledFor: (date: string) => string;
    cancelled: string;
    cancelledDetail: string;
    checking: string;
    confirming: string;
    confirmingDetail: string;
    slow: string;
    failed: string;
    failedDetail: string;
    retry: string;
  };
};

export const PAY_WORDS: Record<PayLanguage, PayWords> = {
  en: {
    title: "FinBoy Premium",
    perMonth: "/ month",
    lead: "Everything FinBoy can do, every day. Cancel any time.",
    benefits: [
      "Voice notes and spoken replies",
      "Answers to any question about your money",
      "Photos of bills and UPI screenshots, read for you",
      "Months of history from a Google Pay statement",
    ],
    trial: (date) => `Your free trial continues until ${date}; your first paid month starts then.`,
    next: (date) => `Your next month starts on ${date}, when this one ends.`,
    pay: "Pay and Continue",
    opening: "Opening Razorpay…",
    numberShared: "Razorpay gets your WhatsApp number, so you needn't type it.",
    secure: "Secure payment with Razorpay.",
    autopay: "Renews monthly. Cancel any time.",
    unavailable: "New subscriptions are temporarily unavailable.",
    allSet: (date) => `You're all set — Premium until ${date}.`,
    back: "Back to WhatsApp",
    expired: "This link has expired. Send any message to FinBoy on WhatsApp for a new one.",
    loading: "Loading…",
    failedTitle: "Payment couldn't start",
    terms: "Terms",
    refunds: "Refunds",
    result: {
      paid: "You're on Premium",
      trialStarted: "Trial started",
      paidThrough: (date) => `Paid through ${date}.`,
      autopay: "Your subscription renews monthly.",
      done: "Done",
      scheduled: "Subscription scheduled",
      scheduledFor: (date) => `Your first ₹99 debit is scheduled for ${date}.`,
      cancelled: "Subscription cancelled",
      cancelledDetail: "Future debits have stopped.",
      checking: "Checking your payment…",
      confirming: "Confirming with your bank…",
      confirmingDetail: "This usually takes under a minute. You can go back to WhatsApp — Premium switches on by itself.",
      slow: "Still confirming with your bank. Premium switches on as soon as it does; if money left your account and it doesn't, your bank returns it.",
      failed: "Payment didn't go through",
      failedDetail: "No charge was made. If money left your account, your bank returns it within 5–7 working days.",
      retry: "Try again",
    },
  },
  hi: {
    title: "FinBoy Premium",
    perMonth: "/ महीना",
    lead: "FinBoy की हर सुविधा, हर दिन। कभी भी बंद कर सकते हैं।",
    benefits: [
      "वॉइस नोट और बोलकर जवाब",
      "अपने पैसों के बारे में कोई भी सवाल",
      "बिल की फ़ोटो और UPI स्क्रीनशॉट पढ़कर हिसाब",
      "Google Pay स्टेटमेंट से महीनों का हिसाब",
    ],
    trial: (date) => `आपका मुफ़्त Premium ${date} तक चलेगा; पहला भुगतान वाला महीना उसके बाद शुरू होगा।`,
    next: (date) => `आपका अगला महीना ${date} से शुरू होगा, जब यह ख़त्म होगा।`,
    pay: "भुगतान कर आगे बढ़ें",
    opening: "Razorpay खुल रहा है…",
    numberShared: "आपका WhatsApp नंबर Razorpay को दिया जाएगा, ताकि आपको लिखना न पड़े।",
    secure: "Razorpay से सुरक्षित भुगतान।",
    autopay: "हर महीने नवीनीकरण होगा। कभी भी बंद करें।",
    unavailable: "नए सब्सक्रिप्शन अभी उपलब्ध नहीं हैं।",
    allSet: (date) => `सब ठीक है — Premium ${date} तक है।`,
    back: "WhatsApp पर वापस जाएँ",
    expired: "यह लिंक पुराना हो गया है। नया लिंक पाने के लिए FinBoy को WhatsApp पर कोई भी संदेश भेजिए।",
    loading: "लोड हो रहा है…",
    failedTitle: "भुगतान शुरू नहीं हो पाया",
    terms: "शर्तें",
    refunds: "रिफ़ंड",
    result: {
      paid: "आपका Premium चालू है",
      trialStarted: "मुफ़्त ट्रायल शुरू हो गया",
      paidThrough: (date) => `${date} तक का भुगतान हो गया।`,
      autopay: "सदस्यता हर महीने नवीनीकृत होगी।",
      done: "ठीक है",
      scheduled: "सदस्यता तय है",
      scheduledFor: (date) => `पहला ₹99 भुगतान ${date} को होगा।`,
      cancelled: "सदस्यता रद्द है",
      cancelledDetail: "आगे कोई भुगतान नहीं कटेगा।",
      checking: "आपका भुगतान देख रहे हैं…",
      confirming: "आपके बैंक से पुष्टि हो रही है…",
      confirmingDetail: "आमतौर पर एक मिनट से कम लगता है। आप WhatsApp पर लौट सकते हैं — Premium अपने-आप चालू हो जाएगा।",
      slow: "बैंक से पुष्टि अभी बाकी है। पुष्टि होते ही Premium चालू होगा; अगर पैसा कटा और पुष्टि नहीं हुई, तो बैंक पैसा लौटा देगा।",
      failed: "भुगतान नहीं हो पाया",
      failedDetail: "कोई पैसा नहीं लिया गया। अगर आपके खाते से पैसा कटा है, तो बैंक 5–7 कामकाजी दिनों में लौटा देगा।",
      retry: "फिर से कोशिश करें",
    },
  },
  ml: {
    title: "FinBoy Premium",
    perMonth: "/ മാസം",
    lead: "FinBoy-ന്റെ എല്ലാ സൗകര്യങ്ങളും, എല്ലാ ദിവസവും. എപ്പോൾ വേണമെങ്കിലും നിർത്താം.",
    benefits: [
      "വോയ്സ് നോട്ടുകളും ശബ്ദത്തിലുള്ള മറുപടികളും",
      "നിങ്ങളുടെ പണത്തെക്കുറിച്ചുള്ള ഏത് ചോദ്യത്തിനും മറുപടി",
      "ബില്ലിന്റെ ഫോട്ടോയും UPI സ്ക്രീൻഷോട്ടും വായിച്ച് കണക്ക്",
      "Google Pay സ്റ്റേറ്റ്മെന്റിൽ നിന്ന് മാസങ്ങളുടെ കണക്ക്",
    ],
    trial: (date) => `നിങ്ങളുടെ സൗജന്യ Premium ${date} വരെ തുടരും; ആദ്യ പണമടച്ച മാസം അതിനുശേഷം തുടങ്ങും.`,
    next: (date) => `നിങ്ങളുടെ അടുത്ത മാസം ${date}-ന് തുടങ്ങും, ഇത് തീരുമ്പോൾ.`,
    pay: "പണമടച്ച് തുടരൂ",
    opening: "Razorpay തുറക്കുന്നു…",
    numberShared: "നിങ്ങളുടെ WhatsApp നമ്പർ Razorpay-ക്ക് നൽകും, അതുകൊണ്ട് നിങ്ങൾ എഴുതേണ്ട.",
    secure: "Razorpay വഴിയുള്ള സുരക്ഷിത പേയ്മെന്റ്.",
    autopay: "മാസംതോറും പുതുക്കും. എപ്പോൾ വേണമെങ്കിലും നിർത്താം.",
    unavailable: "പുതിയ സബ്സ്ക്രിപ്ഷനുകൾ ഇപ്പോൾ ലഭ്യമല്ല.",
    allSet: (date) => `എല്ലാം ശരിയാണ് — Premium ${date} വരെ ഉണ്ട്.`,
    back: "WhatsApp-ലേക്ക് മടങ്ങൂ",
    expired: "ഈ ലിങ്കിന്റെ കാലാവധി കഴിഞ്ഞു. പുതിയ ലിങ്കിന് FinBoy-ക്ക് WhatsApp-ൽ ഏതെങ്കിലും സന്ദേശം അയക്കൂ.",
    loading: "ലോഡ് ചെയ്യുന്നു…",
    failedTitle: "പേയ്മെന്റ് തുടങ്ങാനായില്ല",
    terms: "നിബന്ധനകൾ",
    refunds: "റീഫണ്ട്",
    result: {
      paid: "നിങ്ങളുടെ Premium ഓണാണ്",
      trialStarted: "സൗജന്യ ട്രയൽ തുടങ്ങി",
      paidThrough: (date) => `${date} വരെ പണമടച്ചു.`,
      autopay: "സബ്സ്ക്രിപ്ഷൻ മാസംതോറും പുതുക്കും.",
      done: "ശരി",
      scheduled: "സബ്സ്ക്രിപ്ഷൻ ഷെഡ്യൂൾ ചെയ്തു",
      scheduledFor: (date) => `ആദ്യ ₹99 പേയ്മെന്റ് ${date}-ന് നടക്കും.`,
      cancelled: "സബ്സ്ക്രിപ്ഷൻ റദ്ദാക്കി",
      cancelledDetail: "ഇനി പണം ഈടാക്കില്ല.",
      checking: "നിങ്ങളുടെ പേയ്മെന്റ് പരിശോധിക്കുന്നു…",
      confirming: "നിങ്ങളുടെ ബാങ്കിൽ നിന്ന് ഉറപ്പാക്കുന്നു…",
      confirmingDetail: "സാധാരണ ഒരു മിനിറ്റിൽ താഴെ മതി. WhatsApp-ലേക്ക് മടങ്ങാം — Premium സ്വയം ഓണാകും.",
      slow: "ബാങ്കിന്റെ ഉറപ്പ് ഇനിയും വന്നിട്ടില്ല. ഉറപ്പായാൽ Premium ഓണാകും; പണം പോയിട്ടും ഉറപ്പായില്ലെങ്കിൽ ബാങ്ക് തിരികെ തരും.",
      failed: "പേയ്മെന്റ് നടന്നില്ല",
      failedDetail: "പണമൊന്നും എടുത്തിട്ടില്ല. അക്കൗണ്ടിൽ നിന്ന് പണം പോയെങ്കിൽ 5–7 പ്രവൃത്തി ദിവസത്തിനകം ബാങ്ക് തിരികെ തരും.",
      retry: "വീണ്ടും ശ്രമിക്കൂ",
    },
  },
};

// The title's yellow heart is drawn beside it (FreeMonthArt): an emoji of it vanishes on yellow.
export const TRIAL_OFFER_WORDS = {
  en: {
    title: "Unlock FinBoy Premium for FREE",
    lead: "Enjoy 30 days of full Premium access.",
    benefits: ["No subscription fee for 30 days", "Cancel anytime", "₹99/month after your trial"],
    start: "Start My Free Trial",
    choose: "Choose Google Pay, PhonePe or another UPI app.",
    approve: "Approve ₹5. It only checks the payment, and Razorpay refunds it automatically.",
    until: { before: "Nothing more is charged until ", after: ". After that it's ₹99 a month." },
    stop: 'To stop, send "stop autopay" on WhatsApp before then.',
    question: "Not finished yet. What stopped you?",
    reasons: { app: "My payment app didn't open", amount: "I don't want to pay ₹5", autopay: "I don't want AutoPay", later: "Later" },
    thanks: "Thanks. You can try again any time.",
    otherBrowser: "Tap ⋮ at the top, choose Open in Chrome, then try again.",
    refreshed: "The offer expired. Review the new payment date before continuing.",
  },
  hi: {
    title: "FinBoy Premium मुफ़्त में पाएं",
    lead: "30 दिनों तक Premium की सभी सुविधाएँ पाएं।",
    benefits: ["30 दिनों तक कोई सदस्यता शुल्क नहीं", "कभी भी रद्द करें", "ट्रायल के बाद ₹99 प्रति माह"],
    start: "मेरा मुफ़्त ट्रायल शुरू करें",
    choose: "Google Pay, PhonePe या कोई और UPI ऐप चुनिए।",
    approve: "₹5 मंज़ूर कीजिए। यह सिर्फ़ जाँच के लिए है, Razorpay इसे अपने-आप लौटा देगा।",
    until: { before: "", after: " तक और कोई पैसा नहीं कटेगा। उसके बाद ₹99 महीना।" },
    stop: 'बंद करना हो, तो उससे पहले WhatsApp पर "autopay बंद करो" भेजिए।',
    question: "अभी पूरा नहीं हुआ। क्या रुकावट आई?",
    reasons: { app: "पेमेंट ऐप नहीं खुला", amount: "₹5 नहीं देने हैं", autopay: "AutoPay नहीं चाहिए", later: "बाद में" },
    thanks: "धन्यवाद। आप कभी भी फिर कोशिश कर सकते हैं।",
    otherBrowser: "ऊपर ⋮ दबाइए, Open in Chrome चुनिए, फिर कोशिश कीजिए।",
    refreshed: "ऑफ़र की अवधि खत्म हो गई। जारी रखने से पहले नई भुगतान तारीख देखें।",
  },
  ml: {
    title: "FinBoy Premium സൗജന്യമായി നേടൂ",
    lead: "30 ദിവസം എല്ലാ Premium സൗകര്യങ്ങളും ഉപയോഗിക്കൂ.",
    benefits: ["30 ദിവസം സബ്സ്ക്രിപ്ഷൻ ഫീസ് ഇല്ല", "എപ്പോൾ വേണമെങ്കിലും റദ്ദാക്കാം", "ട്രയലിന് ശേഷം മാസം ₹99"],
    start: "സൗജന്യ ട്രയൽ തുടങ്ങൂ",
    choose: "Google Pay, PhonePe അല്ലെങ്കിൽ മറ്റൊരു UPI ആപ്പ് തിരഞ്ഞെടുക്കൂ.",
    approve: "₹5 അംഗീകരിക്കൂ. ഇത് പരിശോധനയ്ക്ക് മാത്രമാണ്, Razorpay ഇത് തനിയെ തിരികെ നൽകും.",
    until: { before: "", after: " വരെ മറ്റൊന്നും ഈടാക്കില്ല. അതിനുശേഷം മാസം ₹99." },
    stop: 'നിർത്താൻ, അതിനുമുമ്പ് WhatsApp-ൽ "autopay നിർത്തൂ" എന്ന് അയക്കൂ.',
    question: "ഇത് പൂർത്തിയായില്ല. എന്തായിരുന്നു തടസ്സം?",
    reasons: { app: "പേയ്മെന്റ് ആപ്പ് തുറന്നില്ല", amount: "₹5 നൽകാൻ താൽപര്യമില്ല", autopay: "AutoPay വേണ്ട", later: "പിന്നീട്" },
    thanks: "നന്ദി. എപ്പോൾ വേണമെങ്കിലും വീണ്ടും ശ്രമിക്കാം.",
    otherBrowser: "മുകളിലെ ⋮ അമർത്തി Open in Chrome തിരഞ്ഞെടുത്ത് വീണ്ടും ശ്രമിക്കൂ.",
    refreshed: "ഓഫറിന്റെ കാലാവധി കഴിഞ്ഞു. തുടരുന്നതിന് മുമ്പ് പുതിയ പേയ്മെന്റ് തീയതി നോക്കൂ.",
  },
} satisfies Record<PayLanguage, {
  title: string; lead: string; benefits: string[]; start: string;
  // The three steps after the button, how to stop, and what is asked when the window is closed.
  choose: string; approve: string; until: { before: string; after: string }; stop: string;
  question: string; reasons: Record<StopReason, string>; thanks: string; otherBrowser: string;
  refreshed: string;
}>;

export function trialChargeDate(value: string, language: PayLanguage): string {
  return new Intl.DateTimeFormat(LOCALES[language], {
    dateStyle: "long",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}
