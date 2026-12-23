"""What someone new says before their first entry (docs/first-day-round/contract.md).

On 12 and 13 December 2026, households from an ad often wrote "ok", "ready", "FinBoy",
"ChatGPT" or "how does this work, explain in Malayalam" before trying an entry. The advisor
answered these with "What would you like help with?", often in English. A household with no
entries yet now gets a two-line how-to in its language instead, with no model call.

Only whole messages count: an opener inside a sentence is that sentence. Questions about money,
like "how can I save 5000 a month", aren't openers and still reach the advisor.
"""

import re

# Acknowledgements, greetings, thanks and calls for help, as a whole message.
_WORDS = frozenset(
    {
        # okay / yes
        "ok", "okay", "okey", "oke", "okk", "okkk", "okke", "okie", "k", "kk", "m ok", "ok ok",
        "ok da", "ok bro", "ok sir", "ok ji", "okay sir", "yes", "yeah", "ya", "yea", "yep",
        "haa", "haan", "han", "ha", "hmm", "hm", "hmmm", "sure", "fine", "done", "ready",
        "i am ready", "im ready", "alright", "all right", "sheri", "seri", "shari", "sari",
        "ശരി", "ഓക്കെ", "ഓക്കേ", "ആ", "ഉം", "accha", "acha", "achha", "अच्छा", "ठीक", "ठीक है",
        "theek", "theek hai", "thik hai", "हाँ", "हां", "haan ji", "ji", "जी",
        # greetings
        "hi", "hii", "hiii", "hello", "helo", "hey", "hai", "hlo", "hy", "namaste", "namaskar",
        "namaskaram", "നമസ്കാരം", "नमस्ते", "good morning", "gm", "good evening",
        "good afternoon", "hi finboy", "hello finboy", "hey finboy", "hai finboy",
        # the name, or what people take it for
        "finboy", "fin boy", "ഫിൻബോയ്", "फिनबॉय", "chatgpt", "chat gpt",
        # thanks
        "thanks", "thank you", "thankyou", "thank u", "thx", "tq", "ty", "nanni", "നന്ദി",
        "धन्यवाद", "shukriya",
        # help
        "help", "help me", "menu", "info", "how", "what", "explain",
    }
)  # fmt: skip

# "How does this work?" and its kin, in English, Manglish, Malayalam, Hinglish and Hindi. Asking
# how to save or spend is a money question for the advisor, so only using FinBoy counts here.
_HOW = re.compile(
    r"how (?:does|do|will|would) (?:this|it|finboy|you) work"
    r"|how (?:this|it|finboy) works?"
    r"|how (?:to|do i|can i|should i) (?:use|start|add|record|send|enter|begin)\b.*"
    r"|what (?:is|s) (?:this|finboy|fin boy|this app|this for)"
    r"|what (?:can|do|does) (?:you|finboy|this) do"
    r"|who are you"
    r"|(?:ith|ithu|ee app|ee|idh|idhu)\b.*\b(?:engane|engine|enganeya|enthanu|entha|enthu)\b.*"
    r"|.*\bvivarik.*"
    r"|engane (?:use|upayog).*"
    r"|.*(?:ഇത്|ഇതെ|ഇതു|ഈ ആപ്പ്).*(?:ങ്ങനെ|എന്താണ്|എന്ത്).*"
    r"|എങ്ങനെ (?:ഉപയോഗ|തുടങ്ങ|ചേർക്ക).*"
    r"|.*(?:വിശദീകരി).*"
    r"|(?:ye|yeh|ya) (?:kya|kaise).*"
    r"|kaise (?:use|kaam|chalta|istemal).*"
    r"|.*(?:यह|ये|इसे|इसको) (?:क्या|कैसे).*"
    r"|कैसे (?:इस्तेमाल|उपयोग|काम).*"
)
_MOST_WORDS = 12  # a longer message is something to read, not an opener
_PUNCTUATION = re.compile(r"[.,!?।¿¡:;\"'()\-]+|[\U0001F300-\U0001FAFF☀-➿️]+")


def opener(text: str) -> bool:
    """Whether a whole typed message is an opener: an acknowledgement, a greeting, thanks, the
    name, a call for help, emoji alone, or a question about how FinBoy works."""
    plain = " ".join(_PUNCTUATION.sub(" ", text.casefold()).split())
    if not plain:
        return bool(text.strip())  # emoji or punctuation alone, like "👍" or "🙏"
    if any(character.isdigit() for character in plain):
        return False  # "chai 20" is an entry, "ok 20" may be one
    if plain in _WORDS:
        return True
    return len(plain.split()) <= _MOST_WORDS and _HOW.fullmatch(plain) is not None
