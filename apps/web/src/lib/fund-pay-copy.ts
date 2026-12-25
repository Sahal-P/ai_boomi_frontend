// Paying for a Home Fund (docs/home-fund-round/contract.md), in the payer's own language. Only the
// person who sends the money ever sees these lines: the family at home is never shown a price.

import type { FundOffer, FundProduct } from "./api/billing.ts";
import { PAY_WORDS, type PayLanguage, type PayWords } from "./pay-copy.ts";
import { rupees } from "./plan.ts";

type ByPeriod = Record<FundProduct, (amount: string) => string>;

export type FundPayWords = {
  title: string;
  titleAgain: string;
  lead: string;
  benefits: [string, string, string];
  /** Above the two prices: from when they apply, or a question when a payment is due now. */
  from: (date: string) => string;
  legend: string;
  names: Record<FundProduct, string>;
  save: (amount: string) => string;
  /** The steps after the button: with free or paid days still to run, or with a payment now. */
  choose: string;
  check: string;
  approve: ByPeriod;
  until: { before: string; after: ByPeriod };
  renews: Record<FundProduct, string>;
  stop: string;
  /** Someone on ₹99 AutoPay moves over and never pays for both. */
  moves: string;
  start: string;
  again: string;
  unfinished: string;
  next: (date: string) => string;
  /** The person at home opened an old pay link. */
  freeTitle: string;
  freeDetail: string;
  result: PayWords["result"];
};

export const FUND_PAY_WORDS: Record<PayLanguage, FundPayWords> = {
  en: {
    title: "Your Home Fund, free for 30 days",
    titleAgain: "Continue your Home Fund",
    lead: "See what's left at home any time. Premium is included for you and your family.",
    benefits: ["One summary a week", "A message when it runs low", "Your family never pays"],
    from: (date) => `After ${date}`,
    legend: "How do you want to pay?",
    names: { fund_month: "Monthly", fund_year: "Yearly" },
    save: (amount) => `Save ${amount}`,
    choose: "Choose a UPI app or a card.",
    check: "Approve ₹5. It only checks the payment, and Razorpay refunds it automatically.",
    approve: {
      fund_month: (amount) => `Approve ${amount} for the first month.`,
      fund_year: (amount) => `Approve ${amount} for the first year.`,
    },
    until: {
      before: "Nothing more is charged until ",
      after: {
        fund_month: (amount) => `. After that it's ${amount} a month.`,
        fund_year: (amount) => `. After that it's ${amount} a year.`,
      },
    },
    renews: { fund_month: "It renews every month until you stop it.", fund_year: "It renews every year until you stop it." },
    stop: 'To stop, send "stop autopay" on WhatsApp.',
    moves: "Your ₹99 AutoPay ends by itself, so you never pay for both.",
    start: "Start 30 free days",
    again: "Continue Home Fund",
    unfinished: "Not finished yet. You can try again any time.",
    next: (date) => `Your next payment is on ${date}.`,
    freeTitle: "FinBoy is free for you",
    freeDetail: "There's nothing to pay.",
    result: {
      ...PAY_WORDS.en.result,
      paid: "Your Home Fund is on",
      trialStarted: "Your 30 free days have started",
      paidThrough: (date) => `Paid until ${date}.`,
      autopay: "It renews by itself until you stop it.",
      scheduled: "Your Home Fund is on",
      scheduledFor: (date) => `Your first payment is on ${date}.`,
      confirmingDetail: "This usually takes under a minute. You can go back to WhatsApp. Your Home Fund switches on by itself.",
      slow: "Still confirming with your bank. Your Home Fund switches on as soon as it does. If money left your account and it doesn't, your bank returns it.",
    },
  },
  hi: {
    title: "आपका होम फंड, 30 दिन मुफ़्त",
    titleAgain: "होम फंड जारी रखें",
    lead: "घर में कितना बचा है, जब चाहें देखिए। आपके और घर वालों के लिए Premium इसी में है।",
    benefits: ["हर हफ्ते एक हिसाब", "पैसा कम होने पर मैसेज", "घर वालों को कुछ नहीं देना है"],
    from: (date) => `${date} के बाद`,
    legend: "भुगतान कैसे करेंगे?",
    names: { fund_month: "हर महीने", fund_year: "हर साल" },
    save: (amount) => `${amount} की बचत`,
    choose: "कोई UPI ऐप या कार्ड चुनिए।",
    check: "₹5 मंज़ूर कीजिए। यह सिर्फ़ जाँच के लिए है, Razorpay इसे अपने-आप लौटा देगा।",
    approve: {
      fund_month: (amount) => `पहले महीने के ${amount} मंज़ूर कीजिए।`,
      fund_year: (amount) => `पहले साल के ${amount} मंज़ूर कीजिए।`,
    },
    until: {
      before: "",
      after: {
        fund_month: (amount) => ` तक और कोई पैसा नहीं कटेगा। उसके बाद ${amount} महीना।`,
        fund_year: (amount) => ` तक और कोई पैसा नहीं कटेगा। उसके बाद ${amount} साल।`,
      },
    },
    renews: { fund_month: "बंद करने तक हर महीने अपने-आप चलता रहेगा।", fund_year: "बंद करने तक हर साल अपने-आप चलता रहेगा।" },
    stop: 'बंद करना हो, तो WhatsApp पर "autopay बंद करो" भेजिए।',
    moves: "आपका ₹99 वाला AutoPay अपने-आप बंद हो जाएगा, दोनों का पैसा नहीं कटेगा।",
    start: "30 दिन मुफ़्त शुरू करें",
    again: "होम फंड जारी रखें",
    unfinished: "अभी पूरा नहीं हुआ। आप कभी भी फिर कोशिश कर सकते हैं।",
    next: (date) => `अगला भुगतान ${date} को होगा।`,
    freeTitle: "FinBoy आपके लिए मुफ़्त है",
    freeDetail: "आपको कुछ नहीं देना है।",
    result: {
      ...PAY_WORDS.hi.result,
      paid: "आपका होम फंड चालू है",
      trialStarted: "आपके 30 मुफ़्त दिन शुरू हो गए",
      paidThrough: (date) => `${date} तक का भुगतान हो गया।`,
      autopay: "बंद करने तक यह अपने-आप चलता रहेगा।",
      scheduled: "आपका होम फंड चालू है",
      scheduledFor: (date) => `पहला भुगतान ${date} को होगा।`,
      confirmingDetail: "आमतौर पर एक मिनट से कम लगता है। आप WhatsApp पर लौट सकते हैं। होम फंड अपने-आप चालू हो जाएगा।",
      slow: "बैंक से पुष्टि अभी बाकी है। पुष्टि होते ही होम फंड चालू होगा। अगर पैसा कटा और पुष्टि नहीं हुई, तो बैंक पैसा लौटा देगा।",
    },
  },
  ml: {
    title: "നിങ്ങളുടെ ഹോം ഫണ്ട്, 30 ദിവസം സൗജന്യം",
    titleAgain: "ഹോം ഫണ്ട് തുടരാം",
    lead: "വീട്ടിൽ ബാക്കി എത്രയെന്ന് എപ്പോൾ വേണമെങ്കിലും കാണാം. നിങ്ങൾക്കും വീട്ടുകാർക്കും Premium ഇതിലുണ്ട്.",
    benefits: ["ആഴ്ചയിൽ ഒരു കണക്ക്", "പണം കുറയുമ്പോൾ മെസേജ്", "വീട്ടുകാർ പണം നൽകേണ്ട"],
    from: (date) => `${date}-ന് ശേഷം`,
    legend: "എങ്ങനെ പണമടയ്ക്കണം?",
    names: { fund_month: "മാസം", fund_year: "വർഷം" },
    save: (amount) => `${amount} ലാഭം`,
    choose: "ഒരു UPI ആപ്പോ കാർഡോ തിരഞ്ഞെടുക്കൂ.",
    check: "₹5 അംഗീകരിക്കൂ. ഇത് പരിശോധനയ്ക്ക് മാത്രമാണ്, Razorpay ഇത് തനിയെ തിരികെ നൽകും.",
    approve: {
      fund_month: (amount) => `ആദ്യ മാസത്തെ ${amount} അംഗീകരിക്കൂ.`,
      fund_year: (amount) => `ആദ്യ വർഷത്തെ ${amount} അംഗീകരിക്കൂ.`,
    },
    until: {
      before: "",
      after: {
        fund_month: (amount) => ` വരെ മറ്റൊന്നും ഈടാക്കില്ല. അതിനുശേഷം മാസം ${amount}.`,
        fund_year: (amount) => ` വരെ മറ്റൊന്നും ഈടാക്കില്ല. അതിനുശേഷം വർഷം ${amount}.`,
      },
    },
    renews: { fund_month: "നിർത്തുന്നതുവരെ മാസംതോറും തനിയെ പുതുക്കും.", fund_year: "നിർത്തുന്നതുവരെ വർഷംതോറും തനിയെ പുതുക്കും." },
    stop: 'നിർത്താൻ, WhatsApp-ൽ "autopay നിർത്തൂ" എന്ന് അയക്കൂ.',
    moves: "₹99-ന്റെ AutoPay തനിയെ നിൽക്കും, രണ്ടിനും പണം പോകില്ല.",
    start: "30 ദിവസം സൗജന്യം",
    again: "ഹോം ഫണ്ട് തുടരാം",
    unfinished: "ഇത് പൂർത്തിയായില്ല. എപ്പോൾ വേണമെങ്കിലും വീണ്ടും ശ്രമിക്കാം.",
    next: (date) => `അടുത്ത പേയ്മെന്റ് ${date}-ന്.`,
    freeTitle: "FinBoy നിങ്ങൾക്ക് സൗജന്യമാണ്",
    freeDetail: "ഒന്നും അടയ്ക്കേണ്ട.",
    result: {
      ...PAY_WORDS.ml.result,
      paid: "നിങ്ങളുടെ ഹോം ഫണ്ട് ഓണാണ്",
      trialStarted: "നിങ്ങളുടെ 30 സൗജന്യ ദിവസം തുടങ്ങി",
      paidThrough: (date) => `${date} വരെ പണമടച്ചു.`,
      autopay: "നിർത്തുന്നതുവരെ തനിയെ പുതുക്കും.",
      scheduled: "നിങ്ങളുടെ ഹോം ഫണ്ട് ഓണാണ്",
      scheduledFor: (date) => `ആദ്യ പേയ്മെന്റ് ${date}-ന്.`,
      confirmingDetail: "സാധാരണ ഒരു മിനിറ്റിൽ താഴെ മതി. WhatsApp-ലേക്ക് മടങ്ങാം. ഹോം ഫണ്ട് തനിയെ ഓണാകും.",
      slow: "ബാങ്കിന്റെ ഉറപ്പ് ഇനിയും വന്നിട്ടില്ല. ഉറപ്പായാൽ ഹോം ഫണ്ട് ഓണാകും. പണം പോയിട്ടും ഉറപ്പായില്ലെങ്കിൽ ബാങ്ക് തിരികെ തരും.",
    },
  },
};

export const fundPrice = (offer: FundOffer, product: FundProduct): string =>
  rupees(product === "fund_year" ? offer.year_minor : offer.month_minor);

/** What a year paid at once saves against twelve months. */
export const yearSaves = (offer: FundOffer): string => rupees(offer.month_minor * 12 - offer.year_minor);

/** Razorpay's own window is in English or Hindi; this line names what is paid for. */
export const fundDescription = (offer: FundOffer, product: FundProduct): string =>
  `FinBoy Home Fund · ${fundPrice(offer, product)}/${product === "fund_year" ? "year" : "month"}`;
