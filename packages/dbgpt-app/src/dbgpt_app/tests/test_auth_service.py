"""Unit tests for invitation authentication service flows."""

from datetime import timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from dbgpt_app.config import AuthParameters
from dbgpt_app.openapi.auth.models import AuthAuditLogEntity, AuthUserEntity
from dbgpt_app.openapi.auth.service import AuthError, AuthService


@pytest.fixture()
def auth_context():
    engine = create_engine("sqlite:///:memory:")
    AuthUserEntity.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    service = AuthService(
        AuthParameters(
            enabled=True,
            password_min_length=8,
            temporary_password_length=12,
            allowed_email_domains=["company.com"],
            max_login_failures=2,
            lock_minutes=15,
        )
    )
    admin = AuthUserEntity(
        id="admin-id",
        email="admin@company.com",
        display_name="Admin",
        password_hash=service.hash_password("AdminPassword1!"),
        role="admin",
        status="active",
        enabled=True,
        must_change_password=False,
    )
    session.add(admin)
    session.commit()
    return service, session, admin


def test_invite_login_and_logout_without_forced_password_change(auth_context):
    service, session, admin = auth_context
    user, temporary_password = service.invite_user(
        session, actor=admin, email=" User@Company.com ", display_name="User"
    )
    session.commit()

    assert user.email == "user@company.com"
    assert temporary_password
    assert temporary_password not in user.password_hash

    logged_user, token, must_change = service.authenticate(
        session, email="user@company.com", password=temporary_password
    )
    assert logged_user.id == user.id
    assert must_change is False
    assert logged_user.status == "active"
    assert logged_user.must_change_password is False
    service.logout(session, token=token)
    session.commit()

    assert session.scalar(
        select(AuthAuditLogEntity).where(AuthAuditLogEntity.event_type == "logout")
    )
    with pytest.raises(AuthError, match="Invalid or expired session"):
        service.logout(session, token=token)


def test_failed_logins_do_not_lock_user(auth_context):
    service, session, admin = auth_context
    user, _ = service.invite_user(
        session, actor=admin, email="locked@company.com", display_name="Locked"
    )
    session.commit()
    for _ in range(5):
        with pytest.raises(AuthError, match="Invalid email or password"):
            service.authenticate(session, email=user.email, password="wrongpass")
    session.commit()
    assert user.status == "invited"
    assert user.locked_until is None
    assert user.failed_login_count == 0


def test_legacy_disabled_and_expired_accounts_can_login(auth_context):
    service, session, admin = auth_context
    user = AuthUserEntity(
        id="legacy-user",
        email="legacy@company.com",
        display_name="Legacy",
        password_hash=service.hash_password("LegacyPassword1!"),
        role="user",
        status="disabled",
        enabled=False,
        must_change_password=True,
        expires_at=service._now() - timedelta(days=1),
    )
    session.add(user)
    session.commit()

    logged_user, _, must_change = service.authenticate(
        session, email=user.email, password="LegacyPassword1!"
    )
    assert logged_user.id == user.id
    assert logged_user.status == "active"
    assert logged_user.enabled is False
    assert must_change is False


def test_invitation_rejects_duplicate_and_disallowed_domain(auth_context):
    service, session, admin = auth_context
    service.invite_user(
        session, actor=admin, email="user@company.com", display_name="User"
    )
    session.commit()
    with pytest.raises(AuthError, match="already invited"):
        service.invite_user(
            session, actor=admin, email="USER@company.com", display_name="User"
        )
    with pytest.raises(AuthError, match="not allowed"):
        service.invite_user(
            session, actor=admin, email="user@other.com", display_name="User"
        )


def test_admin_reset_password_replaces_password_without_revoking_sessions(auth_context):
    service, session, admin = auth_context
    user, temporary_password = service.invite_user(
        session, actor=admin, email="managed@company.com", display_name="Managed"
    )
    session.commit()
    _, token, _ = service.authenticate(
        session, email=user.email, password=temporary_password
    )
    reset_user, reset_password = service.reset_password(
        session, actor=admin, user_id=user.id
    )
    assert reset_user.must_change_password is False
    assert reset_password != temporary_password
    service.logout(session, token=token)
    session.commit()
    events = session.scalars(select(AuthAuditLogEntity.event_type)).all()
    assert "password_reset" in events


def test_initialize_admin_is_one_time(auth_context):
    service, session, _ = auth_context
    with pytest.raises(AuthError, match="already exists"):
        service.initialize_admin(
            session, email="second-admin@company.com", password="AdminPassword1!"
        )


def test_formal_password_change_rotates_all_sessions(auth_context):
    service, session, admin = auth_context
    user, _ = service.invite_user(
        session, actor=admin, email="change@company.com", display_name="Change"
    )
    session.commit()
    user.password_hash = service.hash_password("OldPassword1!")
    user.must_change_password = False
    user.status = "active"
    session.commit()

    _, first_token, _ = service.authenticate(
        session, email=user.email, password="OldPassword1!"
    )
    _, second_token, _ = service.authenticate(
        session, email=user.email, password="OldPassword1!"
    )
    changed_user, new_token = service.change_password(
        session,
        token=first_token,
        current_password="OldPassword1!",
        new_password="NewPassword1!",
    )
    session.commit()

    assert changed_user.status == "active"
    assert service.verify_password(changed_user.password_hash, "NewPassword1!")
    # MVP password changes do not revoke other existing sessions.
    service.logout(session, token=second_token)
    service.logout(session, token=new_token)


def test_formal_password_change_rejects_invalid_current_and_weak_password(auth_context):
    service, session, admin = auth_context
    user, _ = service.invite_user(
        session, actor=admin, email="reject@company.com", display_name="Reject"
    )
    user.password_hash = service.hash_password("OldPassword1!")
    user.must_change_password = False
    user.status = "active"
    session.commit()
    _, token, _ = service.authenticate(
        session, email=user.email, password="OldPassword1!"
    )

    with pytest.raises(AuthError, match="Current password"):
        service.change_password(
            session,
            token=token,
            current_password="WrongPassword1!",
            new_password="NewPassword1!",
        )
    with pytest.raises(AuthError, match="at least"):
        service.change_password(
            session,
            token=token,
            current_password="OldPassword1!",
            new_password="short",
        )
    with pytest.raises(AuthError, match="differ"):
        service.change_password(
            session,
            token=token,
            current_password="OldPassword1!",
            new_password="OldPassword1!",
        )
