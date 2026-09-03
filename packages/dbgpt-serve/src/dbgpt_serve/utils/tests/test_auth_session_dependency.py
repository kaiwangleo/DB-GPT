"""Tests for the cookie-backed global authentication dependency."""

from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy.pool import StaticPool
from starlette.requests import Request

from dbgpt.storage.metadata import db
from dbgpt_app.config import AuthParameters
from dbgpt_app.openapi.auth.models import AuthSessionEntity, AuthUserEntity
from dbgpt_app.openapi.auth.service import AuthService
from dbgpt_serve.utils.auth import configure_auth, get_user_from_headers


def _request(path: str) -> Request:
    return Request({"type": "http", "method": "GET", "path": path, "headers": []})


@pytest.fixture()
def configured_auth():
    db.init_db(
        "sqlite:///:memory:",
        engine_args={
            "connect_args": {"check_same_thread": False},
            "poolclass": StaticPool,
        },
    )
    db.create_all()
    config = AuthParameters(enabled=True, password_min_length=8)
    configure_auth(config)
    service = AuthService(config)
    with db.session() as session:
        user = AuthUserEntity(
            id="user-1",
            email="user@company.com",
            display_name="User",
            password_hash=service.hash_password("Password1!"),
            role="user",
            status="active",
            enabled=True,
            must_change_password=False,
        )
        token = "session-token"
        session.add(
            AuthSessionEntity(
                id="session-1",
                user_id=user.id,
                token_hash=service.hash_session_token(token),
                purpose="login",
                expires_at=service._now() + timedelta(hours=1),
            )
        )
        session.add(user)
    yield token
    configure_auth(AuthParameters(enabled=False))


def test_cookie_session_is_required_when_auth_enabled(configured_auth):
    with pytest.raises(HTTPException) as exc:
        get_user_from_headers(_request("/api/v1/chat/prepare"), None, None)
    assert exc.value.status_code == 401


def test_cookie_session_injects_server_user(configured_auth):
    user = get_user_from_headers(
        _request("/api/v1/chat/prepare"), None, configured_auth
    )
    assert user.user_id == "user-1"
    assert user.email == "user@company.com"
    assert user.role == "user"


def test_invited_session_can_access_business_routes(configured_auth):
    from dbgpt_serve.utils import auth as auth_module

    with db.session() as session:
        user = session.get(AuthUserEntity, "user-1")
        user.must_change_password = True
    allowed = auth_module.get_user_from_headers(
        _request("/api/v1/chat/prepare"), None, configured_auth
    )
    assert allowed.user_id == "user-1"
