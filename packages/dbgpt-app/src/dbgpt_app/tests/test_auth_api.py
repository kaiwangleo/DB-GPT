"""End-to-end tests for the authentication FastAPI routers."""

from datetime import timedelta

from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.pool import StaticPool

from dbgpt.storage.metadata import db
from dbgpt_app.config import AuthParameters
from dbgpt_app.openapi.auth.api import admin_router, router
from dbgpt_app.openapi.auth.models import AuthUserEntity
from dbgpt_app.openapi.auth.service import AuthService
from dbgpt_serve.utils.auth import configure_auth, get_user_from_headers


def _app_and_service():
    db.init_db(
        "sqlite:///:memory:",
        engine_args={
            "connect_args": {"check_same_thread": False},
            "poolclass": StaticPool,
        },
    )
    db.create_all()
    config = AuthParameters(
        enabled=True,
        password_min_length=8,
        cookie_name="test_session",
        cookie_secure=False,
    )
    configure_auth(config)
    service = AuthService(config)
    with db.session() as session:
        session.add(
            AuthUserEntity(
                id="admin-1",
                email="admin@company.com",
                display_name="Admin",
                password_hash=service.hash_password("AdminPassword1!"),
                role="admin",
                status="active",
                enabled=True,
                must_change_password=False,
            )
        )
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.include_router(admin_router, prefix="/api")
    protected = APIRouter()

    @protected.get("/business", dependencies=[Depends(get_user_from_headers)])
    def business():
        return {"ok": True}

    app.include_router(protected)
    return app, service


def test_login_cookie_me_business_and_logout_flow():
    app, _ = _app_and_service()
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@company.com", "password": "AdminPassword1!"},
        )
        assert login.status_code == 200
        assert "test_session=" in login.headers["set-cookie"]
        assert login.json()["user"]["role"] == "admin"
        assert client.get("/api/v1/auth/me").status_code == 200
        assert client.get("/business").json() == {"ok": True}
        assert client.post("/api/v1/auth/logout").status_code == 204
        assert client.get("/api/v1/auth/me").status_code == 401
        assert (
            client.get("/business", headers={"user-id": "forged-admin"}).status_code
            == 401
        )


def test_formal_password_change_rotates_cookie_without_invalidating_other_sessions():
    app, service = _app_and_service()
    with db.session() as session:
        session.add(
            AuthUserEntity(
                id="change-user",
                email="change@company.com",
                display_name="Change",
                password_hash=service.hash_password("OldPassword1!"),
                role="user",
                status="active",
                enabled=True,
                must_change_password=False,
            )
        )

    with TestClient(app) as first_client, TestClient(app) as second_client:
        assert first_client.post(
            "/api/v1/auth/login",
            json={"email": "change@company.com", "password": "OldPassword1!"},
        ).status_code == 200
        assert second_client.post(
            "/api/v1/auth/login",
            json={"email": "change@company.com", "password": "OldPassword1!"},
        ).status_code == 200
        changed = first_client.post(
            "/api/v1/auth/password/change",
            json={
                "current_password": "OldPassword1!",
                "new_password": "NewPassword1!",
            },
        )
        assert changed.status_code == 200
        assert "test_session=" in changed.headers["set-cookie"]
        assert first_client.get("/business").status_code == 200
        assert second_client.get("/business").status_code == 200
        assert second_client.post(
            "/api/v1/auth/login",
            json={"email": "change@company.com", "password": "NewPassword1!"},
        ).status_code == 200


def test_formal_password_change_rejects_invalid_current_password():
    app, service = _app_and_service()
    with db.session() as session:
        session.add(
            AuthUserEntity(
                id="change-invalid-user",
                email="change-invalid@company.com",
                display_name="Change Invalid",
                password_hash=service.hash_password("OldPassword1!"),
                role="user",
                status="active",
                enabled=True,
                must_change_password=False,
            )
        )
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/login",
            json={"email": "change-invalid@company.com", "password": "OldPassword1!"},
        )
        failed = client.post(
            "/api/v1/auth/password/change",
            json={
                "current_password": "WrongPassword1!",
                "new_password": "NewPassword1!",
            },
        )
        assert failed.status_code == 400
        assert failed.json()["detail"]["code"] == "PASSWORD_CHANGE_FAILED"
        assert "password" not in failed.text.lower() or "change failed" in failed.text.lower()


def test_admin_invite_password_is_immediately_usable():
    app, _ = _app_and_service()
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/login",
            json={"email": "admin@company.com", "password": "AdminPassword1!"},
        )
        invited = client.post(
            "/api/v1/admin/users",
            json={"email": "user@company.com", "display_name": "User"},
        )
        assert invited.status_code == 200
        temporary_password = invited.json()["temporary_password"]
        client.post("/api/v1/auth/logout")
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "user@company.com", "password": temporary_password},
        )
        assert login.json()["password_change_required"] is False
        assert client.get("/business").status_code == 200


def test_regular_user_cannot_use_admin_router():
    app, service = _app_and_service()
    with db.session() as session:
        session.add(
            AuthUserEntity(
                id="user-1",
                email="regular@company.com",
                display_name="Regular",
                password_hash=service.hash_password("RegularPassword1!"),
                role="user",
                status="active",
                enabled=True,
                must_change_password=False,
            )
        )
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "regular@company.com", "password": "RegularPassword1!"},
        )
        assert login.status_code == 200
        denied = client.post(
            "/api/v1/admin/users",
            json={"email": "another@company.com", "display_name": "Another"},
        )
        assert denied.status_code == 403


def test_duplicate_invitation_has_clear_error_and_no_secret_leak():
    app, _ = _app_and_service()
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/login",
            json={"email": "admin@company.com", "password": "AdminPassword1!"},
        )
        first = client.post(
            "/api/v1/admin/users",
            json={"email": "duplicate@company.com", "display_name": "Duplicate"},
        )
        assert first.status_code == 200
        temporary_password = first.json()["temporary_password"]
        second = client.post(
            "/api/v1/admin/users",
            json={"email": "DUPLICATE@company.com", "display_name": "Duplicate"},
        )
        assert second.status_code == 400
        assert "already invited" in second.json()["detail"]["message"]
        assert temporary_password not in second.text
        with db.session() as session:
            user = session.scalar(
                select(AuthUserEntity).where(
                    AuthUserEntity.email == "duplicate@company.com"
                )
            )
            assert user is not None
            assert user.password_hash != temporary_password


def test_admin_user_list_and_cookie_security_attributes():
    app, _ = _app_and_service()
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@company.com", "password": "AdminPassword1!"},
        )
        set_cookie = login.headers["set-cookie"].lower()
        assert "httponly" in set_cookie
        assert "samesite=lax" in set_cookie
        listed = client.get("/api/v1/admin/users")
        assert listed.status_code == 200
        assert listed.json()[0]["email"] == "admin@company.com"
        assert "password_hash" not in listed.text


def test_expired_invite_remains_valid_with_correct_password():
    app, service = _app_and_service()
    with db.session() as session:
        user, temporary_password = service.invite_user(
            session,
            actor=session.scalar(
                select(AuthUserEntity).where(
                    AuthUserEntity.email == "admin@company.com"
                )
            ),
            email="expired@company.com",
            display_name="Expired",
        )
        user.expires_at = service._now() - timedelta(minutes=1)
    with TestClient(app) as client:
        unknown = client.post(
            "/api/v1/auth/login",
            json={"email": "missing@company.com", "password": "WrongPassword1!"},
        )
        expired = client.post(
            "/api/v1/auth/login",
            json={"email": "expired@company.com", "password": temporary_password},
        )
        assert unknown.status_code == 401
        assert expired.status_code == 200


def test_failed_logins_do_not_lock_and_removed_admin_actions_return_404():
    app, service = _app_and_service()
    with db.session() as session:
        session.add(
            AuthUserEntity(
                id="locked-user",
                email="locked@company.com",
                display_name="Locked",
                password_hash=service.hash_password("LockedPassword1!"),
                role="user",
                status="active",
                enabled=True,
                must_change_password=False,
            )
        )
    with TestClient(app) as user_client:
        for _ in range(5):
            assert user_client.post(
                "/api/v1/auth/login",
                json={"email": "locked@company.com", "password": "WrongPassword1!"},
            ).status_code == 401
        with db.session() as session:
            unlocked = session.get(AuthUserEntity, "locked-user")
            assert unlocked.status != "locked"
            assert unlocked.locked_until is None
    with TestClient(app) as user_client:
        assert user_client.post(
            "/api/v1/auth/login",
            json={"email": "locked@company.com", "password": "LockedPassword1!"},
        ).status_code == 200
    with TestClient(app) as admin_client:
        admin_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@company.com", "password": "AdminPassword1!"},
        )
        for path in ("disable", "enable", "unlock", "revoke-sessions"):
            assert admin_client.post(f"/api/v1/admin/users/locked-user/{path}").status_code == 404


def test_reset_password_replaces_password_without_revoking_existing_cookie():
    app, service = _app_and_service()
    with db.session() as session:
        session.add(
            AuthUserEntity(
                id="managed-user",
                email="managed@company.com",
                display_name="Managed",
                password_hash=service.hash_password("ManagedPassword1!"),
                role="user",
                status="active",
                enabled=True,
                must_change_password=False,
            )
        )

    with TestClient(app) as user_client:
        assert user_client.post(
            "/api/v1/auth/login",
            json={"email": "managed@company.com", "password": "ManagedPassword1!"},
        ).status_code == 200
        assert user_client.get("/business").status_code == 200
        with TestClient(app) as admin_client:
            admin_client.post(
                "/api/v1/auth/login",
                json={"email": "admin@company.com", "password": "AdminPassword1!"},
            )
            reset = admin_client.post("/api/v1/admin/users/managed-user/reset-password")
            assert reset.status_code == 200
            temporary_password = reset.json()["temporary_password"]
            assert temporary_password
            assert "password_hash" not in reset.text
        assert user_client.get("/business").status_code == 200

    # Reset replaces the password but keeps existing sessions valid.
    with db.session() as session:
        managed = session.get(AuthUserEntity, "managed-user")
        assert managed.must_change_password is False
        assert managed.status == "active"
    with TestClient(app) as user_client:
        assert user_client.post(
            "/api/v1/auth/login",
            json={"email": "managed@company.com", "password": temporary_password},
        ).status_code == 200
        reset_login = user_client.post(
            "/api/v1/auth/login",
            json={"email": "managed@company.com", "password": "ManagedPassword1!"},
        )
        assert reset_login.status_code == 401
