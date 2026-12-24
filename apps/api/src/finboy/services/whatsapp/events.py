"""Bounded Meta event validation. Webhook bodies live only in request memory; a question's words
are kept only in the message log of a household that agreed (docs/conversation-round)."""

import hashlib
import hmac
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, ValidationError

from finboy.services.accounts import visits
from finboy.services.money.personal_categories import key
from finboy.services.whatsapp.config import ChannelConfig

logger = logging.getLogger(__name__)


class InvalidWebhook(Exception):
    pass


# Hindi बंद/शुरू and Malayalam നിർത്തുക/തുടങ്ങുക work like STOP/START for households who don't
# type English. Language words choose a reply language that sticks; a bare "hi" is a greeting.
COMMANDS = {
    "stop": "stop",
    "start": "start",
    "en": "en",
    "english": "en",
    "hindi": "hi",
    "हिंदी": "hi",
    "हिन्दी": "hi",
    "ml": "ml",
    "malayalam": "ml",
    "മലയാളം": "ml",
    "बंद": "stop",
    "शुरू": "start",
    "നിർത്തുക": "stop",
    "നിർത്തൂ": "stop",
    "തുടങ്ങുക": "start",
    "തുടങ്ങൂ": "start",
}
# A whole message asking for a reply language in a few more words, like "malayalathil para",
# "in english" or "हिंदी में बोलो". It chooses that language as the bare words above do
# (docs/first-day-round/contract.md).
ASKED_LANGUAGE = re.compile(
    r"(?:(?:reply|talk|speak|say it) )?(?:in )?"
    r"(?P<language>english|hindi|malayalam|malayalathil|malayalattil|malayalamil|malayalathilu"
    r"|മലയാളത്തിൽ|മലയാളം|हिंदी|हिन्दी|इंग्लिश|अंग्रेज़ी|अंग्रेजी)"
    r"(?: (?:il|lu|me|mein|mai|main|please|pls|plz|para+|praa?|parayu+|parayoo|parayamo"
    r"|paranju tharu|mathi|bolo|boliye|batao|venam|vennam|പറയൂ|പറ|പറയാമോ|മതി|में|मे|बोलो"
    r"|बोलिए|बताओ)){0,2}"
)
SPOKEN_LANGUAGES = {
    "english": "en",
    "इंग्लिश": "en",
    "अंग्रेज़ी": "en",
    "अंग्रेजी": "en",
    "hindi": "hi",
    "हिंदी": "hi",
    "हिन्दी": "hi",
}  # every other match names Malayalam
# A whole message asking to stop AutoPay: "cancel my subscription", "autopay बंद करो", "ഓട്ടോപേ
# നിർത്തൂ" (docs/safety-net-round/contract.md). A name or a number beside it means something else.
_PAID = r"(?:auto ?pay(?:ment)?|premium|subscription|membership|(?:free )?trial|plan)"
_PAID_HI = r"(?:ऑटो ?पे|प्रीमियम|सब्सक्रिप्शन|सदस्यता|(?:फ़्री |फ्री |मुफ़्त |मुफ्त )?ट्रायल|प्लान|" + _PAID + ")"
_PAID_ML = r"(?:ഓട്ടോ ?പേ|ഓട്ടോ ?പെ|പ്രീമിയം|സബ്സ്ക്രിപ്ഷൻ|(?:ഫ്രീ |സൗജന്യ )?ട്രയൽ|പ്ലാൻ|" + _PAID + ")"
_DO_ML = r"(?:ചെയ്യൂ|ചെയ്യുക|ചെയ്യണം|ചെയ്യാമോ|ആക്കൂ|ആക്കുക|ആക്കണം)"
_DO_MANGLISH = r"(?:cheyyu|cheyyoo|cheyyuka|cheyyanam|cheyyamo|aakku|akku|aakkanam|akkanam)"
STOP_AUTOPAY = re.compile(
    key(
        r"(?:(?:please|pls|plz|how to|how do i|how can i|can i|can you|i want to|want to|i need to"
        r"|need to) )*(?:stop|cancel|turn off|switch off|end|disable|deactivate|remove"
        r"|unsubscribe(?: from)?) (?:my |the |this |your )?(?:finboy )?(?:premium )?"
        + _PAID
        + r"(?: (?:please|pls|plz|now|today))*|unsubscribe|"
        + _PAID
        + r" (?:stop|cancel|cancellation|off)(?: (?:please|pls|plz))?"
        r"|(?:मेरा |मेरी |मुझे |mera |meri |mujhe )?"
        + _PAID_HI
        + r" (?:को |ko )?(?:बंद|बन्द|रद्द|कैंसल|कैंसिल|cancel|stop|band|bandh|radd)"
        r"(?: (?:करो|करें|करे|करदो|कर दो|कर दीजिए|कीजिए|करना है|करना|कर|karo|kardo|kar do"
        r"|kar dijiye|kijiye|karna hai|karna|kare|karein|karen))?"
        r"|(?:എന്റെ |എൻ്റെ |എൻറെ |എനിക്ക് |ente |enikku |enikk )?"
        + _PAID_ML
        + r" (?:നിർത്തൂ|നിർത്തു|നിർത്തുക|നിർത്തണം|നിർത്താൻ|നിർത്താമോ|റദ്ദാക്കൂ|റദ്ദാക്കുക|റദ്ദാക്കണം"
        r"|വേണ്ട|വേണ്ടാ|ഒഴിവാക്കൂ|ഒഴിവാക്കണം|(?:ക്യാൻസൽ|കാൻസൽ|ഓഫ്)(?: "
        + _DO_ML
        + r")?|nirthu|nirthoo|nirthuka|nirthanam|nirthan|nirthamo|venda|ozhivakku|ozhivakkanam"
        r"|(?:cancel|off) " + _DO_MANGLISH + ")"
    )
)
AD_ID = re.compile(r"[0-9]{1,32}")


def asks_to_stop_autopay(text: str) -> bool:
    plain = " ".join(re.sub(r"[.,!?।*\"'🙏]+", " ", key(text)).split())
    return STOP_AUTOPAY.fullmatch(plain) is not None


def asked_language(text: str) -> str | None:
    """The language a whole message asks for in a few words, if it is only that."""
    plain = " ".join(re.sub(r"[.,!?।🙏]+", " ", text.casefold()).split())
    found = ASKED_LANGUAGE.fullmatch(plain)
    return SPOKEN_LANGUAGES.get(found["language"], "ml") if found else None


@dataclass(frozen=True)
class AdClick:
    """The Meta ad a household's message came from: a click-to-WhatsApp ad's `referral`.

    Only the ad's ID, whether it was an ad or a boosted post, and the app it ran in are read.
    The click ID, the ad's words and its media are never kept (docs/first-day-round).
    """

    ad_id: str
    kind: Literal["ad", "post"]
    network: Literal["instagram", "facebook", "other"]


def _network(url: object) -> Literal["instagram", "facebook", "other"]:
    host = ""
    if isinstance(url, str) and len(url) <= 2048:
        try:
            host = (urlsplit(url).hostname or "").casefold()
        except ValueError:
            host = ""
    if host in {"instagram.com", "instagr.am"} or host.endswith(".instagram.com"):
        return "instagram"
    if host in {"facebook.com", "fb.com", "fb.me", "m.me"} or host.endswith(
        (".facebook.com", ".fb.com", ".fb.me")
    ):
        return "facebook"
    return "other"


def ad_click(referral: object) -> AdClick | None:
    """The ad a message's `referral` names; None for anything else or anything unreadable."""
    if not isinstance(referral, dict):
        return None
    ad_id, kind = referral.get("source_id"), referral.get("source_type", "ad")
    if not isinstance(ad_id, str) or not AD_ID.fullmatch(ad_id) or kind not in {"ad", "post"}:
        return None
    return AdClick(ad_id, kind, _network(referral.get("source_url")))


@dataclass(frozen=True)
class InboundQuestion:
    message_id: str
    sender: str = field(repr=False)
    provider_at: datetime
    kind: Literal["text", "audio", "image", "document", "button"]
    text: str = field(default="", repr=False)
    media_id: str | None = None
    mime_type: str | None = None
    # Our own opaque reply-button ID (fb1:<prompt>:<choice>); never the button's title.
    button_id: str | None = None
    # The FinBoy message a swipe-reply quotes (WhatsApp `context.id`), to find that card.
    context_id: str | None = None
    # The page visit a prefilled greeting came from (docs/ad-journey-round/contract.md); the
    # " (ref XXXXXX)" it arrived with is already gone from `text`.
    ref: str | None = None
    # The click-to-WhatsApp ad it came from, when Meta says so (docs/first-day-round).
    ad: AdClick | None = None

    @property
    def command(self) -> str | None:
        text = self.text.strip().lower()
        if not text:
            return None
        return (
            COMMANDS.get(text)
            or asked_language(text)
            or ("stop_autopay" if asks_to_stop_autopay(text) else None)
        )


MESSAGE_ID = re.compile(r"[A-Za-z0-9_.=+/-]{1,256}")


class TextBody(BaseModel):
    body: str = Field(min_length=1, max_length=2000, repr=False)


class AudioBody(BaseModel):
    id: str = Field(pattern=r"^[0-9]{1,64}$")
    mime_type: str = Field(min_length=1, max_length=100)


class ImageBody(AudioBody):
    """Only the Graph media ID and MIME are read; caption and webhook URL are ignored."""


class DocumentBody(AudioBody):
    """A PDF statement: only the media ID and MIME are read; the file name and caption aren't."""


# Choices are short words, list-row categories ("food_dining") or item numbers ("i3").
BUTTON_ID = r"^fb1:[0-9a-f]{32}:[a-z0-9_]{2,16}$"


class ButtonReply(BaseModel):
    """Only our opaque ID is read; the displayed title is ignored."""

    id: str = Field(pattern=BUTTON_ID)


class InteractiveBody(BaseModel):
    type: str = Field(max_length=32)
    button_reply: ButtonReply | None = None
    list_reply: ButtonReply | None = None  # a row of FinBoy's own list message


class TemplateButton(BaseModel):
    """A template quick reply carries our ID as its payload."""

    payload: str = Field(pattern=BUTTON_ID)


class Context(BaseModel):
    """Only the quoted message's ID is read; one that doesn't look like an ID is ignored."""

    id: str | None = Field(default=None, max_length=256)

    @property
    def message_id(self) -> str | None:
        return self.id if self.id and MESSAGE_ID.fullmatch(self.id) else None


class Message(BaseModel):
    id: str = Field(min_length=1, max_length=256, pattern=r"^[A-Za-z0-9_.=+/-]+$")
    from_: str = Field(alias="from", pattern=r"^[0-9]{7,20}$", repr=False)
    timestamp: str = Field(pattern=r"^[0-9]{1,12}$")
    type: str = Field(max_length=64)
    text: TextBody | None = None
    audio: AudioBody | None = None
    image: ImageBody | None = None
    document: DocumentBody | None = None
    interactive: InteractiveBody | None = None
    button: TemplateButton | None = None
    context: Context | None = None


class Status(BaseModel):
    id: str = Field(min_length=1, max_length=256)
    status: Literal["sent", "delivered", "read", "failed"]
    recipient_id: str = Field(pattern=r"^[0-9]{7,20}$", repr=False)


def verify_signature(raw: bytes, signature: str, config: ChannelConfig) -> bool:
    expected = "sha256=" + hmac.new(config.app_secret.encode(), raw, hashlib.sha256).hexdigest()
    return len(signature) == 71 and hmac.compare_digest(signature.encode(), expected.encode())


def parse_events(raw: bytes, config: ChannelConfig) -> tuple[list[InboundQuestion], list[Status]]:
    """The events in one signed call. Only an unreadable or oversized body is rejected: an item
    FinBoy can't read, or one for another account or number, is skipped and logged, so one odd
    message never costs the others (docs/whatsapp.md, "Webhook")."""
    try:
        data = json.loads(raw)
    except ValueError, RecursionError:
        raise InvalidWebhook from None
    if not isinstance(data, dict) or data.get("object") != "whatsapp_business_account":
        raise InvalidWebhook
    entries = data.get("entry", [])
    if not isinstance(entries, list) or len(entries) > 16:
        raise InvalidWebhook
    questions: list[InboundQuestion] = []
    statuses: list[Status] = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("id") != config.account_id:
            _skipped("entry", "other_account")
            continue
        changes = entry.get("changes", [])
        if not isinstance(changes, list) or len(changes) > 16:
            raise InvalidWebhook
        for change in changes:
            found = _change(change, config)
            if found is None:
                continue
            messages, updates = found
            questions += [q for item in messages if (q := _question(item, config)) is not None]
            statuses += [s for update in updates if (s := _status(update)) is not None]
    if len(questions) > 32 or len(statuses) > 64:
        raise InvalidWebhook
    return questions, statuses


MESSAGE_TYPES = {"text", "audio", "image", "document", "interactive", "button"}
# Future provider statuses ("played", ...) are acknowledged with no invented transition.
KNOWN_STATUSES = {"sent", "delivered", "read", "failed"}


def _skipped(stage: str, outcome: str, error: ValidationError | None = None) -> None:
    """An item FinBoy can't read: logged by where it failed (`field` is a path such as
    `from` or `text.body`), never by its value."""
    extra = {"stage": stage, "outcome": outcome}
    problems = error.errors(include_url=False, include_input=False) if error else []
    if problems:
        extra["field"] = ".".join(str(part) for part in problems[0]["loc"])
        extra["error_type"] = problems[0]["type"]
    logger.warning("whatsapp.webhook_item_skipped", extra=extra)


def _change(change: object, config: ChannelConfig) -> tuple[list[object], list[object]] | None:
    """A change's messages and statuses, or None for one FinBoy doesn't read."""
    if not isinstance(change, dict):
        _skipped("change", "malformed")
        return None
    if change.get("field") != "messages":
        return None
    value = change.get("value")
    if not isinstance(value, dict) or value.get("messaging_product") != "whatsapp":
        _skipped("change", "malformed")
        return None
    metadata = value.get("metadata")
    if not isinstance(metadata, dict) or metadata.get("phone_number_id") != config.phone_id:
        _skipped("change", "other_number")
        return None
    messages, updates = value.get("messages", []), value.get("statuses", [])
    if not isinstance(messages, list) or not isinstance(updates, list):
        _skipped("change", "malformed")
        return None
    if len(messages) > 32 or len(updates) > 64:
        raise InvalidWebhook
    return messages, updates


def _question(item: object, config: ChannelConfig) -> InboundQuestion | None:
    """One inbound message as a question; None for a kind FinBoy doesn't use (acknowledged
    quietly) or one it can't read (skipped and logged)."""
    if not isinstance(item, dict):
        _skipped("message", "malformed")
        return None
    kind = item.get("type")
    if kind not in MESSAGE_TYPES or (kind == "document" and not config.statements):
        return None
    interactive = item.get("interactive")
    if kind == "interactive" and (
        not isinstance(interactive, dict)
        or interactive.get("type") not in {"button_reply", "list_reply"}
    ):
        return None  # Flow and other replies are not used by FinBoy; acknowledge only.
    try:
        msg = Message.model_validate(item)
        when = datetime.fromtimestamp(int(msg.timestamp), UTC)
    except ValidationError as error:
        _skipped("message", "invalid", error)
        return None
    except ValueError, OverflowError, OSError:
        _skipped("message", "invalid_time")
        return None
    quoted = msg.context.message_id if msg.context else None
    # Meta names the click-to-WhatsApp ad on the messages it brought; read apart from the
    # message, so an odd referral never costs the message itself.
    ad = ad_click(item.get("referral"))
    if msg.type == "text" and msg.text is not None:
        body, ref = visits.split_ref(msg.text.body)
        return InboundQuestion(
            msg.id, msg.from_, when, "text", body, context_id=quoted, ref=ref, ad=ad
        )
    if msg.type == "audio" and msg.audio is not None:
        return InboundQuestion(
            msg.id,
            msg.from_,
            when,
            "audio",
            media_id=msg.audio.id,
            mime_type=msg.audio.mime_type,
            context_id=quoted,
            ad=ad,
        )
    if msg.type == "image" and msg.image is not None:
        return InboundQuestion(
            msg.id,
            msg.from_,
            when,
            "image",
            media_id=msg.image.id,
            mime_type=msg.image.mime_type,
            ad=ad,
        )
    if msg.type == "document" and msg.document is not None:
        return InboundQuestion(
            msg.id,
            msg.from_,
            when,
            "document",
            media_id=msg.document.id,
            mime_type=msg.document.mime_type,
            ad=ad,
        )
    if (
        msg.type == "interactive"
        and msg.interactive is not None
        and (reply := msg.interactive.button_reply or msg.interactive.list_reply)
    ):
        # A list row works exactly like a button: FinBoy's own opaque ID only.
        return InboundQuestion(msg.id, msg.from_, when, "button", button_id=reply.id)
    if msg.type == "button" and msg.button is not None:
        return InboundQuestion(msg.id, msg.from_, when, "button", button_id=msg.button.payload)
    _skipped("message", "missing_body")
    return None


def _status(update: object) -> Status | None:
    if not isinstance(update, dict) or update.get("status") not in KNOWN_STATUSES:
        return None
    try:
        return Status.model_validate(update)
    except ValidationError as error:
        _skipped("status", "invalid", error)
        return None
