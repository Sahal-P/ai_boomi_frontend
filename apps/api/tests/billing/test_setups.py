"""Telling an app's own browser from a real one (docs/trial-setup-round/contract.md)."""

import pytest
from finboy.api.v1.billing import LinkStepInput
from finboy.services.billing import setups
from pydantic import ValidationError

ANDROID = "Mozilla/5.0 (Linux; Android 15; SM-A155F{wv}) AppleWebKit/537.36 (KHTML, like Gecko) "
IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X)"
    " AppleWebKit/605.1.15 (KHTML, like Gecko) "
)


@pytest.mark.parametrize(
    ("user_agent", "expected"),
    [
        (ANDROID.format(wv="") + "Chrome/143.0.0.0 Mobile Safari/537.36", "chrome"),
        (
            ANDROID.format(wv="; wv") + "Version/4.0 Chrome/143.0.0.0 Mobile Safari/537.36",
            "in_app",
        ),
        (
            ANDROID.format(wv="") + "Chrome/143.0.0.0 Mobile Safari/537.36 Instagram 401.0",
            "in_app",
        ),
        (ANDROID.format(wv="") + "Chrome/143.0.0.0 Safari/537.36 WhatsApp/2.26", "in_app"),
        (
            ANDROID.format(wv="") + "SamsungBrowser/29.0 Chrome/136.0.0.0 Mobile Safari/537.36",
            "samsung",
        ),
        (ANDROID.format(wv="") + "Chrome/143.0.0.0 Mobile Safari/537.36 OPR/92.0", "other"),
        (ANDROID.format(wv="") + "Chrome/143.0.0.0 Mobile Safari/537.36 EdgA/143.0", "other"),
        (IPHONE + "Version/26.1 Mobile/15E148 Safari/604.1", "safari"),
        (IPHONE + "CriOS/143.0.0.0 Mobile/15E148 Safari/604.1", "chrome"),
        (IPHONE + "Mobile/15E148", "in_app"),
        ("", "other"),
        ("curl/8.7", "other"),
        ("x" * 5000 + "Chrome/143", "other"),
    ],
)
def test_browser_classes(user_agent: str, expected: str) -> None:
    assert setups.browser(user_agent) == expected


@pytest.mark.parametrize(
    "body",
    [
        {"step": "closed", "reason": "app"},
        {"step": "failed"},
        {"step": "failed", "failure": "payment_declined"},
        {"step": "stopped"},
        {"step": "stopped", "reason": "too expensive"},
        {"step": "stopped", "reason": "app", "failure": "pin"},
        {"step": "finished"},
    ],
)
def test_the_page_can_only_send_fixed_codes(body: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        LinkStepInput.model_validate({"token": "t" * 40, **body})
