import asyncio
import hashlib
import json
from functools import partial

import httpx
import pytest
from finboy.services.whatsapp import stages
from finboy.services.whatsapp.config import ChannelConfig
from finboy.services.whatsapp.meta import (
    DownloadedMedia,
    InvalidMedia,
    MetaClient,
    MetaUnavailable,
    SendUnknown,
    safe_media_url,
)


@pytest.mark.parametrize(
    "url",
    [
        "http://lookaside.fbsbx.com/audio",
        "https://localhost/audio",
        "https://lookaside.fbsbx.com.evil.test/audio",
        "https://user@lookaside.fbsbx.com/a",
        "https://lookaside.fbsbx.com:444/a",
        "https://127.0.0.1/a",
        "https://lookaside.fbsbx.com/a#fragment",
    ],
)
def test_no_arbitrary_media_urls(url: str) -> None:
    assert not safe_media_url(url)


def test_authenticated_media_and_upload(config: ChannelConfig) -> None:
    audio = b"synthetic bounded audio"
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.headers["authorization"] == "Bearer synthetic-access"
        if request.method == "POST":
            assert b"audio/mpeg" in request.content
            return httpx.Response(200, json={"id": "12345"})
        if request.url.host == "graph.facebook.com":
            assert request.url.params["phone_number_id"] == config.phone_id
            return httpx.Response(
                200,
                json={
                    "id": "1234",
                    "url": "https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=1234",
                    "mime_type": "audio/ogg",
                    "file_size": len(audio),
                    "sha256": hashlib.sha256(audio).hexdigest(),
                },
            )
        return httpx.Response(200, content=audio, headers={"content-type": "audio/ogg"})

    client = MetaClient(config, transport=httpx.MockTransport(handler))
    try:
        with stages.collect() as spent:
            result = client.download_audio("1234", "audio/ogg; codecs=opus")
        assert set(spent) == {"download"}
        assert result.data == audio and "synthetic bounded audio" not in repr(result)
        # Held for this message only, for the log of a household that agreed (conversation round).
        assert client.downloads == [result]
        assert client.upload_audio(b"synthetic mp3") == "12345"
        assert len(seen) == 3
    finally:
        client.close()


@pytest.mark.parametrize(
    "fault",
    [
        "expired",
        "oversize",
        "bad_mime",
        "redirect",
        "wrong_hash",
        "wrong_host",
        "wrong_id",
        "auth",
        "quota",
    ],
)
def test_media_failures_are_bounded(config: ChannelConfig, fault: str) -> None:
    seen = []
    audio = b"synthetic"

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "graph.facebook.com":
            if fault in {"expired", "auth", "quota"}:
                return httpx.Response(
                    {"expired": 404, "auth": 401, "quota": 429}[fault],
                    json={"error": "private provider error"},
                )
            return httpx.Response(
                200,
                json={
                    "id": "999" if fault == "wrong_id" else "1234",
                    "url": "https://evil.test/a"
                    if fault == "wrong_host"
                    else "https://lookaside.fbsbx.com/a",
                    "mime_type": "image/png" if fault == "bad_mime" else "audio/ogg",
                    "file_size": 4 * 1024 * 1024 if fault == "oversize" else len(audio),
                    "sha256": "0" * 64
                    if fault == "wrong_hash"
                    else hashlib.sha256(audio).hexdigest(),
                },
            )
        if fault == "redirect":
            return httpx.Response(302, headers={"location": "http://127.0.0.1/private"})
        return httpx.Response(200, content=audio, headers={"content-type": "audio/ogg"})

    client = MetaClient(config, transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(MetaUnavailable) as error:
            client.download_audio("1234", "audio/ogg")
        assert "private" not in str(error.value)
        assert all(r.url.host in {"graph.facebook.com", "lookaside.fbsbx.com"} for r in seen)
    finally:
        client.close()


@pytest.mark.parametrize("fault", ["timeout", "server", "malformed", "quota", "auth"])
def test_send_has_no_automatic_retry_and_uncertain_outcomes(
    config: ChannelConfig, fault: str
) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert json.loads(request.content)["text"]["preview_url"] is False
        assert json.loads(request.content)["to"] == "+919000000001"
        if fault == "timeout":
            raise httpx.ReadTimeout("private text and token")
        if fault == "malformed":
            return httpx.Response(200, json={"messages": []})
        return httpx.Response({"server": 503, "quota": 429, "auth": 401}[fault])

    client = MetaClient(config, transport=httpx.MockTransport(handler))
    try:
        expected = SendUnknown if fault in {"timeout", "server", "malformed"} else MetaUnavailable
        with pytest.raises(expected):
            client.send("919000000001", text="synthetic answer")
        assert len(calls) == 1
    finally:
        client.close()


def test_unknown_recipient_never_reaches_meta(config: ChannelConfig) -> None:
    transport = httpx.MockTransport(lambda _: pytest.fail("not authorized"))
    client = MetaClient(config, transport=transport)
    try:
        with pytest.raises(MetaUnavailable):
            client.send("919000000099", text="answer")
        with pytest.raises(InvalidMedia):
            client.download_audio("https://evil.test/a", "audio/ogg")
    finally:
        client.close()


@pytest.mark.anyio
@pytest.mark.parametrize("stalls", [False, True], ids=["rejected", "stalled"])
async def test_typing_uses_inbound_id_and_never_blocks_reply(
    config: ChannelConfig, monkeypatch: pytest.MonkeyPatch, stalls: bool
) -> None:
    seen: list[httpx.Request] = []
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def typing(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        started.set()
        if stalls:
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                raise
        return httpx.Response(429)

    monkeypatch.setattr(
        httpx, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(typing))
    )
    reply_transport = httpx.MockTransport(
        lambda _: httpx.Response(200, json={"messages": [{"id": "wamid.reply"}]})
    )
    client = MetaClient(config, transport=reply_transport)
    try:
        client.start_typing(asyncio.get_running_loop(), "wamid.inbound")
        await asyncio.wait_for(started.wait(), 1)
        reply = await asyncio.wait_for(
            asyncio.to_thread(client.send, "919000000001", text="answer"), 1
        )
        assert reply == "wamid.reply"
        if stalls:
            await asyncio.wait_for(cancelled.wait(), 1)
        (request,) = seen
        assert request.method == "POST"
        assert (
            str(request.url)
            == f"https://graph.facebook.com/{config.version}/{config.phone_id}/messages"
        )
        assert request.headers["authorization"] == "Bearer synthetic-access"
        assert json.loads(request.content) == {
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": "wamid.inbound",
            "typing_indicator": {"type": "text"},
        }
    finally:
        client.close()


@pytest.mark.parametrize(
    "fault", [None, "gif", "oversize", "audio_for_image", "content_type", "hash", "webhook_mime"]
)
def test_image_download_bounds(config: ChannelConfig, fault: str | None) -> None:
    image = b"synthetic png"
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "graph.facebook.com":
            return httpx.Response(
                200,
                json={
                    "id": "5678",
                    "url": "https://lookaside.fbsbx.com/i",
                    "mime_type": {"gif": "image/gif", "audio_for_image": "audio/ogg"}.get(
                        fault or "", "image/png"
                    ),
                    "file_size": 6 * 1024 * 1024 if fault == "oversize" else len(image),
                    "sha256": "0" * 64 if fault == "hash" else hashlib.sha256(image).hexdigest(),
                },
            )
        return httpx.Response(
            200,
            content=image,
            headers={"content-type": "image/jpeg" if fault == "content_type" else "image/png"},
        )

    client = MetaClient(config, transport=httpx.MockTransport(handler))
    try:
        webhook = "audio/ogg" if fault == "webhook_mime" else "image/png"
        if fault is None:
            assert client.download_image("5678", webhook) == DownloadedMedia(image, "image/png")
        else:
            with pytest.raises(InvalidMedia):
                client.download_image("5678", webhook)
        assert all(r.url.host in {"graph.facebook.com", "lookaside.fbsbx.com"} for r in seen)
        assert not seen if fault == "webhook_mime" else seen
        # Audio keeps its own smaller limit even though images may be 5 MiB.
        with pytest.raises(InvalidMedia):
            client.download_audio("5678", "image/png")
    finally:
        client.close()
