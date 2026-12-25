"""The admin API's access rules, cookies and response boundary, without a database."""

import re
from collections.abc import Iterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, get_args
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.routing import APIRoute
from finboy.api.v1.admin import router as admin_router
from finboy.core.access import password_hash
from finboy.core.config import LOCAL_USER_ID, Settings
from finboy.db.models.admin import AdminEvent
from finboy.db.session import get_session
from finboy.main import create_app
from finboy.services.admin import auth, views
from finboy.services.admin.households import allowed, kind_of, sender_digest, status_of
from finboy.services.whatsapp.config import keyed_digest
from pydantic import BaseModel, SecretStr
from sqlalchemy.orm import Session

from .support import LOGIN, ORIGIN, PASSWORD, admin_row, live_session

HOUSEHOLD_PASSWORD = "synthetic-household-password"
NOW = datetime(2026, 11, 5, 9, 30, tzinfo=UTC)


@pytest.fixture
def production_app() -> Iterator[FastAPI]:
    settings = Settings(
        _env_file=None,
        environment="production",
        database_url="postgresql+psycopg://test:test@127.0.0.1:1/finboy_test",
        cors_origins=[ORIGIN],
        web_app_url=ORIGIN,
        web_session_key=Fernet.generate_key().decode(),
        household_password_hash=password_hash(HOUSEHOLD_PASSWORD),
    )
    app = create_app(settings)
    yield app
    app.state.engine.dispose()


def client_for(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url=ORIGIN)


def code(response: httpx.Response) -> str:
    return response.json()["error"]["code"]


def admin_routes() -> Iterator[APIRoute]:
    """The admin router's own routes (FastAPI keeps included routers nested in `app.routes`)."""
    for route in admin_router.routes:
        assert isinstance(route, APIRoute)
        yield route


@pytest.mark.anyio
async def test_every_admin_route_needs_an_admin_session_even_on_loopback(
    client: httpx.AsyncClient, session: MagicMock
) -> None:
    checked = []
    for route in admin_routes():
        path = "/api/v1" + route.path
        if path == LOGIN:
            continue
        url = re.sub(r"\{[^}]+\}", str(uuid4()), path)
        for method in route.methods:
            response = await client.request(method, url, json={} if method == "POST" else None)
            assert (response.status_code, code(response)) == (401, "admin_required"), path
            checked.append(path)
    assert len(checked) >= 24
    session.execute.assert_not_called()  # refused before any query


@pytest.mark.anyio
async def test_household_and_admin_sessions_never_open_each_other(
    production_app: FastAPI,
) -> None:
    async with client_for(production_app) as client:
        client.headers["origin"] = ORIGIN
        signed_in = await client.post("/api/v1/auth/login", json={"password": HOUSEHOLD_PASSWORD})
        assert signed_in.status_code == 200
        for path in ("/api/v1/admin/session", "/api/v1/admin/overview", "/api/v1/admin/audit"):
            response = await client.get(path)
            assert (response.status_code, code(response)) == (401, "admin_required")
    async with client_for(production_app) as client:
        client.cookies.set(auth.COOKIE, "synthetic-admin-token")
        for path in ("/api/v1/money/summary", "/api/v1/transactions", "/api/v1/account"):
            response = await client.get(path)
            assert (response.status_code, code(response)) == (401, "authentication_required")


@pytest.mark.anyio
async def test_admin_sign_in_sets_a_strict_host_only_cookie_and_needs_the_origin(
    production_app: FastAPI, capsys: pytest.CaptureFixture[str]
) -> None:
    admin = admin_row()
    db = MagicMock(spec=Session)
    db.scalar.return_value = admin
    production_app.dependency_overrides[get_session] = lambda: db
    body = {"email": "Admin@Example.test", "password": PASSWORD}
    async with client_for(production_app) as client:
        assert (await client.post(LOGIN, json=body)).status_code == 403  # no Origin
        client.headers["origin"] = "https://attacker.example.test"
        assert (await client.post(LOGIN, json=body)).status_code == 403
        client.headers["origin"] = ORIGIN
        wrong = await client.post(LOGIN, json={**body, "password": "SENSITIVE-wrong-password"})
        assert (wrong.status_code, code(wrong)) == (401, "admin_login_failed")
        assert "set-cookie" not in wrong.headers
        signed_in = await client.post(LOGIN, json=body)
        assert signed_in.status_code == 200
        assert signed_in.json() == {"email": "admin@example.test", "must_change_password": False}
        cookie = signed_in.headers["set-cookie"]
        assert cookie.startswith(f"{auth.COOKIE}=")
        for part in ("HttpOnly", "Secure", "SameSite=strict", "Path=/", "Max-Age=28800"):
            assert part in cookie
        assert "Domain=" not in cookie
    events = [call.args[0] for call in db.add.call_args_list]
    assert [event.action for event in events if isinstance(event, AdminEvent)] == [
        "login_failed",
        "login",
    ]
    logs = capsys.readouterr().out
    assert "SENSITIVE" not in logs and PASSWORD not in logs and "admin@example.test" not in logs


@pytest.mark.anyio
async def test_admin_writes_are_capped_at_8_kb(production_app: FastAPI) -> None:
    async with client_for(production_app) as client:
        client.headers["origin"] = ORIGIN
        response = await client.post(
            LOGIN, json={"email": "admin@example.test", "password": "x" * 9000}
        )
        assert response.status_code == 413


@pytest.mark.anyio
async def test_sign_in_attempts_are_limited_per_address(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(auth, "check_password", lambda *_: False)  # keeps the test fast
    body = {"email": "nobody@example.test", "password": "synthetic-wrong-password"}
    statuses = [(await client.post(LOGIN, json=body)).status_code for _ in range(11)]
    assert statuses == [401] * 10 + [429]
    other = await client.post(LOGIN, json={**body, "email": "someone@example.test"})
    assert (other.status_code, code(other)) == (429, "try_later")


@pytest.mark.anyio
async def test_sign_in_errors_never_echo_what_was_typed(client: httpx.AsyncClient) -> None:
    response = await client.post(
        LOGIN, json={"email": "admin@example.test", "password": "SENSITIVE" * 40}
    )
    assert response.status_code == 422 and "SENSITIVE" not in response.text


@pytest.mark.anyio
async def test_a_temporary_password_opens_only_the_password_routes(
    client: httpx.AsyncClient, session: MagicMock
) -> None:
    admin = admin_row(must_change_password=True)
    session.execute.return_value.one_or_none.return_value = (
        admin,
        live_session(admin, "synthetic-token"),
    )
    client.cookies.set(auth.DEV_COOKIE, "synthetic-token")
    for path in ("/api/v1/admin/overview", "/api/v1/admin/households", "/api/v1/admin/audit"):
        blocked = await client.get(path)
        assert (blocked.status_code, code(blocked)) == (403, "admin_password_change_required")
    view = await client.get("/api/v1/admin/session")
    assert view.json() == {"email": "admin@example.test", "must_change_password": True}


def models_in(annotation: Any) -> Iterator[type[BaseModel]]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        yield annotation
        for field in annotation.model_fields.values():
            yield from models_in(field.annotation)
    for argument in get_args(annotation):
        yield from models_in(argument)


# Nothing an admin sees may carry a household's content (contract). Since the names and search
# round an admin sees who a household is: its name, phone number and email.
NEVER = (
    "sender",
    "merchant",
    "payee",
    "category",
    "label",
    "note",
    "transcript",
    "message_text",
    "hash",
    "token",
    "secret",
    "key",
    "encrypted",
    "memory",
    "chat",
    "upi",
    "vpa",
    "card",
    "bank",
)
# FinBoy's own ₹299 sales are the only money shown.
OWN_MONEY = {("PaymentRow", "amount_minor"), ("Overview", "received_this_month_minor")}
# The exceptions: the kept messages of households that agreed (docs/conversation-round), returned
# only by the household's messages route, and a feedback report written for the team
# (docs/feedback-round), returned only by its own route.
CONTENT = {views.MessageRow, views.MessagePage, views.FeedbackDetail}
CONTENT_ROUTES = {"/admin/households/{household_id}/messages", "/admin/feedback/{feedback_id}"}


def test_admin_responses_have_no_field_for_household_content() -> None:
    returned: set[type[BaseModel]] = set()
    for route in admin_routes():
        found = set(models_in(route.response_model))
        assert all(model.__module__ == views.__name__ for model in found), route.path
        assert not found & CONTENT or route.path in CONTENT_ROUTES, route.path
        returned |= found
    returned |= {views.AdminSession, views.Done}  # sign-in and sign-out build their own reply
    assert len(returned) >= 20
    assert returned >= CONTENT
    for model in returned - CONTENT:
        for field in model.model_fields:
            assert not any(word in field for word in NEVER), (model.__name__, field)
            if "amount" in field or field.endswith("_minor"):
                assert (model.__name__, field) in OWN_MONEY


def plan(renewal: str | None = None) -> Any:
    return SimpleNamespace(at_home=False, renewal=renewal)


@pytest.mark.parametrize(
    ("kind", "status", "billing", "renewal", "expected"),
    [
        ("owner", "active", True, None, []),
        ("former_pilot", "active", True, None, []),
        ("self_serve", "deleted", True, None, []),
        ("pending", "active", True, None, ["erase"]),
        ("pilot", "active", True, None, ["suspend", "erase"]),
        ("pilot", "suspended", True, None, ["restore", "erase"]),
        ("self_serve", "suspended", True, "autopay", ["restore", "erase"]),
        ("self_serve", "active", False, None, ["sign_out", "suspend", "erase"]),
        (
            "self_serve",
            "active",
            True,
            "manual",
            ["sign_out", "suspend", "erase", "premium", "pay_link"],
        ),
        (
            "self_serve",
            "active",
            True,
            "autopay",
            ["sign_out", "suspend", "erase", "premium", "pay_link", "autopay_cancel"],
        ),
    ],
)
def test_each_kind_of_household_allows_only_its_own_actions(
    settings: Settings,
    kind: views.Kind,
    status: views.Status,
    billing: bool,
    renewal: str | None,
    expected: list[str],
) -> None:
    configured = settings.model_copy(update={"billing_enabled": billing})
    assert allowed(kind, status, plan(renewal), configured) == expected


def test_household_kinds_and_statuses() -> None:
    other = uuid4()
    assert kind_of(LOCAL_USER_ID, True, None, None) == "owner"
    assert kind_of(other, True, None, None) == "pilot"
    assert kind_of(other, False, "google", NOW) == "self_serve"
    assert kind_of(other, False, "whatsapp", None) == "pending"
    assert kind_of(other, False, None, None) == "former_pilot"
    assert status_of(None, None) == "active"
    assert status_of(None, NOW) == "suspended"
    assert status_of(NOW, NOW) == "deleted"


def test_phone_search_uses_the_stored_sender_hash_and_never_the_number(
    settings: Settings,
) -> None:
    key = Fernet.generate_key().decode()
    keyed = settings.model_copy(update={"token_encryption_key": SecretStr(key)})
    stored = keyed_digest(key.encode(), "sender", "919812345678")
    for typed in ("9812345678", "+91 98123 45678", "91-9812-345678"):
        assert sender_digest(keyed, typed) == stored
    assert sender_digest(keyed, "98123") is None
    assert sender_digest(settings, "9812345678") is None  # no key, no search


def test_every_path_id_is_a_uuid() -> None:
    params = [param for route in admin_routes() for param in route.dependant.path_params]
    ids = [param for param in params if param.name != "what"]
    assert {param.name for param in ids} == {
        "household_id",
        "payment_id",
        "admin_id",
        "message_id",
        "feedback_id",
    }
    assert all(param.field_info.annotation is UUID for param in ids)
    # The one word in a path is which Home Fund action to take, from a fixed list.
    (what,) = [param for param in params if param.name == "what"]
    assert set(get_args(what.field_info.annotation)) == {
        "cancel-invites",
        "remove",
        "close",
        "include",
        "exclude",
    }


@pytest.mark.anyio
async def test_day_filters_arrive_as_text_and_are_read_as_numbers(
    client: httpx.AsyncClient, session: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    from finboy.api.v1 import admin as routes

    admin = admin_row()
    session.execute.return_value.one_or_none.return_value = (
        admin,
        live_session(admin, "synthetic-token"),
    )
    client.cookies.set(auth.DEV_COOKIE, "synthetic-token")
    asked: list[object] = []
    counts = views.SignupCounts(
        enabled=True,
        open=True,
        agreed=0,
        pending=0,
        limit=100,
        waitlist=0,
        waitlist_languages={},
        oldest_waiting_since=None,
        stale_pending=0,
    )

    def signups(_session, _settings, _now, days=None):
        asked.append(days)
        return counts.model_copy(update={"sources_days": days})

    def search(_session, _settings, **filters):
        asked.append((filters["now"] - filters["active_since"]).days)
        return views.HouseholdPage(items=[], total=0, offset=0, next_offset=None)

    monkeypatch.setattr(routes.overview, "signups", signups)
    monkeypatch.setattr(routes.households, "search", search)
    assert (await client.get("/api/v1/admin/signups?days=7")).json()["sources_days"] == 7
    assert (await client.get("/api/v1/admin/signups")).status_code == 200
    assert (await client.get("/api/v1/admin/households?active=30")).status_code == 200
    assert asked == [7, 30, 30]
    assert (await client.get("/api/v1/admin/signups?days=400")).status_code == 422


@pytest.mark.anyio
async def test_growth_reads_its_period_and_refuses_others(
    client: httpx.AsyncClient, session: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    from finboy.api.v1 import admin as routes
    from finboy.services.admin import growth

    admin = admin_row()
    session.execute.return_value.one_or_none.return_value = (
        admin,
        live_session(admin, "synthetic-token"),
    )
    client.cookies.set(auth.DEV_COOKIE, "synthetic-token")
    asked: list[str] = []

    def build(_session, period, now, *, home_fund):
        assert home_fund is False  # the switch is off, so the page has no Home Fund part
        asked.append(period)
        return growth.assemble(period, now.date(), [], {}, [], growth.funnel_totals([]))

    monkeypatch.setattr(routes.growth, "growth", build)
    response = await client.get("/api/v1/admin/growth?period=12w")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert (response.json()["period"], response.json()["unit"]) == ("12w", "week")
    assert (await client.get("/api/v1/admin/growth")).json()["period"] == "30d"
    assert (await client.get("/api/v1/admin/growth?period=7d")).status_code == 422
    assert asked == ["12w", "30d"]
