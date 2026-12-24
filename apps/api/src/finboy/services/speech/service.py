"""Reusable bounded speech APIs. Provider failure never affects a separate text answer."""

import logging
import re
from collections.abc import Callable
from typing import Literal

from openai import APIError, OpenAI

from finboy.core.config import Settings
from finboy.core.errors import ProviderUnavailable
from finboy.core.languages import Language
from finboy.services import standby
from finboy.services.assistant.language import normalize_speech
from finboy.services.speech import providers
from finboy.services.speech.media import InvalidAudio, decode_audio, pcm_to_wav, to_mp3
from finboy.services.speech.models import SynthesizedAudio, Transcript

SttProvider = Literal["groq", "openai", "sarvam"]
# Whisper reports names or ISO codes; Sarvam reports BCP-47 codes.
REPORTED_LANGUAGES: dict[str, Language] = {
    "en": "en",
    "english": "en",
    "en-in": "en",
    "hi": "hi",
    "hindi": "hi",
    "hi-in": "hi",
    "ml": "ml",
    "malayalam": "ml",
    "ml-in": "ml",
}
NATIVE_SCRIPTS = {"hi": (0x0900, 0x097F), "ml": (0x0D00, 0x0D7F)}
# Scripts FinBoy doesn't read, each with the supported language most likely spoken instead.
# Malayalam voice notes came back in Tamil script on 12 and 13 December 2026, so a transcript in
# a South Indian script is heard again as Malayalam, and one in a North Indian script as Hindi.
OTHER_SCRIPTS: tuple[tuple[int, int, Language], ...] = (
    (0x0B80, 0x0BFF, "ml"),  # Tamil
    (0x0C00, 0x0C7F, "ml"),  # Telugu
    (0x0C80, 0x0CFF, "ml"),  # Kannada
    (0x0980, 0x09FF, "hi"),  # Bengali
    (0x0A00, 0x0A7F, "hi"),  # Gurmukhi
    (0x0A80, 0x0AFF, "hi"),  # Gujarati
    (0x0B00, 0x0B7F, "hi"),  # Odia
    (0x0600, 0x06FF, "hi"),  # Arabic script, as Urdu is written
)

logger = logging.getLogger(__name__)


def script_language(reported: str | None, text: str) -> Language | Literal["unknown"]:
    """A model-reported language counts only when the transcript is written in its script."""
    language = REPORTED_LANGUAGES.get((reported or "").strip().lower())
    letters = [character for character in text if character.isalpha()]
    native = [character for character in letters if not character.isascii()]
    if language == "en":
        return "en" if letters and not native else "unknown"
    if language in NATIVE_SCRIPTS:
        low, high = NATIVE_SCRIPTS[language]
        if native and all(low <= ord(character) <= high for character in native):
            return language
    return "unknown"


def nearest_language(text: str) -> Language | None:
    """The supported language to hear a transcript again in, when it came back in a script
    FinBoy doesn't read. None when every letter is Latin, Devanagari or Malayalam."""
    for character in text:
        code = ord(character)
        for low, high, language in OTHER_SCRIPTS:
            if low <= code <= high:
                return language
    return None


def heard_again(
    first: Transcript, hint: Language | None, again: Callable[[Language], Transcript]
) -> Transcript:
    """One more pass, in the nearest supported language, for a transcript in another script.

    A chosen language was already the only one asked for, so it isn't asked again. The second
    transcript is kept only when it is in a script FinBoy reads. A failed retry keeps the first.
    """
    retry = nearest_language(first.transcript) if hint is None else None
    if retry is None:
        return first
    try:
        second = again(retry)
    except ProviderUnavailable:
        logger.info("speech.script_retry", extra={"outcome": "unavailable"})
        return first
    if second.transcript.strip() and nearest_language(second.transcript) is None:
        logger.info("speech.script_retry", extra={"outcome": "recovered"})
        return second
    logger.info("speech.script_retry", extra={"outcome": "unchanged"})
    return first


def silent(result: providers.GroqTranscription) -> bool:
    # Whisper's standard no-speech thresholds. Hallucinated filler on silence must not
    # reach the assistant from WhatsApp, where no one reviews the transcript first.
    return not result.text.strip() or (
        bool(result.segments)
        and all(s.no_speech_prob > 0.6 and s.avg_logprob < -1.0 for s in result.segments)
    )


def transcribe_routed(
    *, audio: bytes, content_type: str, settings: Settings, language_hint: Language | None = None
) -> tuple[Transcript, SttProvider]:
    if language_hint not in {None, "en", "hi", "ml"}:
        raise InvalidAudio()
    pcm = decode_audio(
        audio=audio,
        content_type=content_type,
        settings=settings,
        max_bytes=settings.speech_max_audio_bytes,
        max_seconds=settings.speech_max_duration_seconds,
    )
    wav = pcm_to_wav(pcm)
    if settings.speech_transcribe_provider == "sarvam":
        ready = bool(settings.openai_api_key and settings.openai_transcribe_model)
        limits = standby.short(settings) if ready else settings

        def with_sarvam() -> tuple[Transcript, SttProvider]:
            heard = sarvam_transcript(wav, language_hint, limits)
            return heard_again(
                heard, language_hint, lambda language: sarvam_transcript(wav, language, limits)
            ), "sarvam"

        return standby.run(
            "voice",
            with_sarvam,
            (lambda: with_openai(wav, language_hint, settings)) if ready else None,
        )
    if settings.speech_transcribe_provider == "groq" and language_hint != "ml":
        try:
            result = providers.groq_transcribe(wav, language_hint, settings)
        except providers.PROVIDER_ERRORS:
            # A Groq outage is reported, never silently retried with another provider.
            raise ProviderUnavailable("speech_unavailable") from None
        if silent(result):
            return Transcript(transcript="", detected_language="unknown"), "groq"
        detected = script_language(result.language, result.text)
        if detected in {"en", "hi"}:
            return Transcript(transcript=result.text.strip(), detected_language=detected), "groq"
        # Malayalam, a misdetected language or a mismatched script: one OpenAI pass.
    return with_openai(wav, language_hint, settings)


def with_openai(
    wav: bytes, language_hint: Language | None, settings: Settings
) -> tuple[Transcript, SttProvider]:
    first = openai_transcribe(wav, language_hint, settings)
    return heard_again(
        first, language_hint, lambda language: openai_transcribe(wav, language, settings)
    ), "openai"


def sarvam_transcript(wav: bytes, language_hint: Language | None, settings: Settings) -> Transcript:
    try:
        heard = providers.sarvam_transcribe(wav, language_hint, settings)
    except providers.PROVIDER_ERRORS:
        # The caller lets OpenAI take over (services/standby.py).
        raise ProviderUnavailable("speech_unavailable") from None
    text = heard.transcript.strip()
    if not text or not heard.language_code:
        # Nothing heard: WhatsApp has no one reviewing the transcript, so never guess.
        return Transcript(transcript="", detected_language="unknown")
    return Transcript(transcript=text, detected_language=script_language(heard.language_code, text))


def transcribe_audio(
    *, audio: bytes, content_type: str, settings: Settings, language_hint: Language | None = None
) -> Transcript:
    return transcribe_routed(
        audio=audio, content_type=content_type, settings=settings, language_hint=language_hint
    )[0]


def openai_transcribe(wav: bytes, language_hint: Language | None, settings: Settings) -> Transcript:
    if not settings.openai_api_key or not settings.openai_transcribe_model:
        raise ProviderUnavailable("configuration_missing")
    # Verified model uses plural languages. Do not silently route to deprecated models.
    if settings.openai_transcribe_model != "gpt-transcribe":
        raise ProviderUnavailable("configuration_missing")
    try:
        with OpenAI(
            api_key=settings.openai_api_key.get_secret_value(),
            timeout=settings.speech_timeout_seconds,
            max_retries=settings.provider_max_retries,
        ) as client:
            result = client.audio.transcriptions.create(
                model=settings.openai_transcribe_model,
                file=("question.wav", wav, "audio/wav"),
                prompt=(
                    "A bookkeeping question in English, Hindi, or Malayalam. Preserve the "
                    "original language."
                ),
                extra_body={
                    "languages": [language_hint] if language_hint else ["en", "hi", "ml"],
                    "keywords": ["SIP", "UPI", "EMI", "salary", "Swiggy", "Zomato", "Amazon"],
                },
            )
        data = result.model_dump()
        text = data.get("text")
        languages = data.get("languages", [])
        codes = {entry.get("code") for entry in languages if isinstance(entry, dict)}
        if not isinstance(text, str) or len(text) > 2000:
            raise ProviderUnavailable("speech_unavailable")
        # One reported language, and only when the transcript is written in its script: a Tamil-
        # script transcript reported as Hindi got a Hindi reply on 12 December 2026.
        reported = next(iter(codes)) if len(codes) == 1 else None
        detected = (
            reported
            if isinstance(reported, str)
            and reported in {"en", "hi", "ml"}
            and script_language(reported, text) == reported
            else "unknown"
        )
        # Unknown/mixed remains unknown even with a hint; UI keeps the transcript editable.
        return Transcript(transcript=text.strip(), detected_language=detected)
    except APIError, ValueError, TypeError, KeyError:
        raise ProviderUnavailable("speech_unavailable") from None


def synthesize_speech(*, text: str, language: Language, settings: Settings) -> SynthesizedAudio:
    if (
        language not in {"en", "hi", "ml"}
        or not text.strip()
        or len(text) > settings.speech_max_text_characters
    ):
        raise InvalidAudio()
    text = normalize_speech(text, language)
    # Do not turn romanized responses into unverified pronunciation through the wrong locale.
    if language == "hi" and not re.search(r"[\u0900-\u097f]", text):
        raise InvalidAudio()
    if language == "ml" and not re.search(r"[\u0d00-\u0d7f]", text):
        raise InvalidAudio()
    if language == "ml" and settings.malayalam_tts_provider != "sarvam":
        raise ProviderUnavailable("configuration_missing")  # Malayalam replies stay written
    try:
        if language == "ml":
            audio, mime = providers.sarvam_synthesize(text, settings)
            mp3 = to_mp3(audio, mime, settings)
        else:
            audio, mime = providers.resemble_synthesize(text, language, settings)
            mp3 = to_mp3(audio, mime, settings)
        return SynthesizedAudio(data=mp3)
    except (*providers.PROVIDER_ERRORS, InvalidAudio):
        raise ProviderUnavailable("speech_unavailable") from None
