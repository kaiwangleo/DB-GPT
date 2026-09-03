"""Core service for invitation-based local authentication.

The service deliberately accepts a SQLAlchemy session so routers and CLI commands
can control transaction boundaries. Raw passwords and session tokens are never
persisted; only Argon2id hashes and SHA-256 token digests are stored.
"""

from __future__ import annotations

import hashlib
import secrets
import string
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from sqlalchemy import select
from sqlalchemy.orm import Session

from dbgpt_app.config import AuthParameters

from .models import AuthAuditLogEntity, AuthSessionEntity, AuthUserEntity


class AuthError(Exception):
    """Expected authentication or authorization failure."""


class AuthService:
    """Authentication operations backed by the phase 2 ORM entities."""

    _password_alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_"

    def __init__(self, config: Optional[AuthParameters] = None):
        self.config = config or AuthParameters(enabled=True)
        self._password_hasher = PasswordHasher()

    @staticmethod
    def normalize_email(email: str) -> str:
        """Normalize and validate an email login identifier."""
        normalized = email.strip().lower()
        if (
            normalized.count("@") != 1
            or normalized.startswith("@")
            or normalized.endswith("@")
        ):
            raise AuthError("Invalid email address")
        local, domain = normalized.split("@", 1)
        if not local or "." not in domain or any(ch.isspace() for ch in normalized):
            raise AuthError("Invalid email address")
        return normalized

    def _check_email_domain(self, email: str) -> None:
        allowed = self.config.allowed_email_domains
        if allowed and email.rsplit("@", 1)[1] not in allowed:
            raise AuthError("Email domain is not allowed")

    def validate_password(self, password: str) -> None:
        if len(password) < self.config.password_min_length:
            raise AuthError(
                f"Password must be at least {self.config.password_min_length} "
                "characters"
            )

    def hash_password(self, password: str) -> str:
        self.validate_password(password)
        return self._password_hasher.hash(password)

    def verify_password(self, password_hash: str, password: str) -> bool:
        try:
            return self._password_hasher.verify(password_hash, password)
        except (InvalidHashError, VerifyMismatchError, VerificationError):
            return False

    def generate_temporary_password(self) -> str:
        length = self.config.temporary_password_length
        return "".join(secrets.choice(self._password_alphabet) for _ in range(length))

    @staticmethod
    def hash_session_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc).replace(tzinfo=None)

    def _audit(
        self,
        session: Session,
        event_type: str,
        *,
        user_id: Optional[str] = None,
        actor_user_id: Optional[str] = None,
        success: bool = True,
        client_ip: Optional[str] = None,
        detail: Optional[dict] = None,
    ) -> None:
        session.add(
            AuthAuditLogEntity(
                user_id=user_id,
                actor_user_id=actor_user_id,
                event_type=event_type,
                success=success,
                client_ip=client_ip,
                detail_json=detail,
            )
        )

    def invite_user(
        self,
        session: Session,
        *,
        actor: AuthUserEntity,
        email: str,
        display_name: str,
        role: str = "user",
    ) -> tuple[AuthUserEntity, str]:
        if actor.role != "admin":
            raise AuthError("Administrator permission required")
        normalized_email = self.normalize_email(email)
        self._check_email_domain(normalized_email)
        if session.scalar(
            select(AuthUserEntity).where(AuthUserEntity.email == normalized_email)
        ):
            raise AuthError("Email is already invited")
        temporary_password = self.generate_temporary_password()
        user = AuthUserEntity(
            id=str(uuid.uuid4()),
            email=normalized_email,
            display_name=display_name.strip() or normalized_email,
            password_hash=self.hash_password(temporary_password),
            role=role,
            status="invited",
            enabled=True,
            must_change_password=False,
            expires_at=None,
            created_by=actor.id,
        )
        session.add(user)
        self._audit(session, "user_invited", user_id=user.id, actor_user_id=actor.id)
        return user, temporary_password

    def _find_session_user(
        self, session: Session, token: str
    ) -> tuple[AuthSessionEntity, AuthUserEntity]:
        token_hash = self.hash_session_token(token)
        auth_session = session.scalar(
            select(AuthSessionEntity).where(
                AuthSessionEntity.token_hash == token_hash,
                AuthSessionEntity.revoked_at.is_(None),
            )
        )
        now = self._now()
        if not auth_session or auth_session.expires_at <= now:
            raise AuthError("Invalid or expired session")
        user = session.get(AuthUserEntity, auth_session.user_id)
        if not user:
            raise AuthError("Invalid or expired session")
        auth_session.last_seen_at = now
        return auth_session, user

    def authenticate(
        self,
        session: Session,
        *,
        email: str,
        password: str,
        client_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> tuple[AuthUserEntity, str, bool]:
        normalized_email = self.normalize_email(email)
        user = session.scalar(
            select(AuthUserEntity).where(AuthUserEntity.email == normalized_email)
        )
        now = self._now()
        valid = bool(user and self.verify_password(user.password_hash, password))
        if not valid:
            self._audit(
                session,
                "login_failed",
                user_id=user.id if user else None,
                success=False,
                client_ip=client_ip,
            )
            session.commit()
            raise AuthError("Invalid email or password")
        # MVP accounts use the assigned password directly without forced rotation.
        user.must_change_password = False
        user.status = "active"
        user.last_login_at = now
        token = secrets.token_urlsafe(32)
        auth_session = AuthSessionEntity(
            id=str(uuid.uuid4()),
            user_id=user.id,
            token_hash=self.hash_session_token(token),
            purpose="login",
            expires_at=now + timedelta(seconds=self.config.session_ttl_seconds),
            client_ip=client_ip,
            user_agent=user_agent,
        )
        session.add(auth_session)
        self._audit(
            session,
            "login_succeeded",
            user_id=user.id,
            success=True,
            client_ip=client_ip,
        )
        return user, token, False

    def initial_password_change(
        self, session: Session, *, token: str, new_password: str
    ) -> tuple[AuthUserEntity, str]:
        auth_session, user = self._find_session_user(session, token)
        if auth_session.purpose != "temporary" or not user.must_change_password:
            raise AuthError("Initial password change is not required")
        user.password_hash = self.hash_password(new_password)
        user.must_change_password = False
        user.status = "active"
        user.password_changed_at = self._now()
        formal_token = secrets.token_urlsafe(32)
        session.add(
            AuthSessionEntity(
                id=str(uuid.uuid4()),
                user_id=user.id,
                token_hash=self.hash_session_token(formal_token),
                purpose="login",
                expires_at=self._now()
                + timedelta(seconds=self.config.session_ttl_seconds),
            )
        )
        self._audit(session, "password_initial_changed", user_id=user.id)
        return user, formal_token

    def change_password(
        self,
        session: Session,
        *,
        token: str,
        current_password: str,
        new_password: str,
        client_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> tuple[AuthUserEntity, str]:
        """Change a formal user's password and rotate every active session."""
        auth_session, user = self._find_session_user(session, token)
        if auth_session.purpose != "login" or user.must_change_password:
            self._audit(
                session,
                "password_change_failed",
                user_id=user.id,
                success=False,
                client_ip=client_ip,
                detail={"reason": "formal_session_required"},
            )
            session.commit()
            raise AuthError("Formal session required")
        if not self.verify_password(user.password_hash, current_password):
            self._audit(
                session,
                "password_change_failed",
                user_id=user.id,
                success=False,
                client_ip=client_ip,
                detail={"reason": "current_password_invalid"},
            )
            session.commit()
            raise AuthError("Current password is invalid")
        if current_password == new_password:
            self._audit(
                session,
                "password_change_failed",
                user_id=user.id,
                success=False,
                client_ip=client_ip,
                detail={"reason": "password_reused"},
            )
            session.commit()
            raise AuthError("New password must differ from current password")
        try:
            password_hash = self.hash_password(new_password)
        except AuthError:
            self._audit(
                session,
                "password_change_failed",
                user_id=user.id,
                success=False,
                client_ip=client_ip,
                detail={"reason": "password_policy"},
            )
            session.commit()
            raise

        now = self._now()
        user.password_hash = password_hash
        user.must_change_password = False
        user.status = "active"
        user.password_changed_at = now
        formal_token = secrets.token_urlsafe(32)
        session.add(
            AuthSessionEntity(
                id=str(uuid.uuid4()),
                user_id=user.id,
                token_hash=self.hash_session_token(formal_token),
                purpose="login",
                expires_at=now + timedelta(seconds=self.config.session_ttl_seconds),
                client_ip=client_ip,
                user_agent=user_agent,
            )
        )
        self._audit(
            session,
            "password_changed",
            user_id=user.id,
            client_ip=client_ip,
        )
        return user, formal_token

    def logout(self, session: Session, *, token: str) -> None:
        auth_session, user = self._find_session_user(session, token)
        auth_session.revoked_at = self._now()
        self._audit(session, "logout", user_id=user.id)

    def _require_admin(self, actor: AuthUserEntity) -> None:
        if actor.role != "admin":
            raise AuthError("Administrator permission required")

    def reset_password(
        self, session: Session, *, actor: AuthUserEntity, user_id: str
    ) -> tuple[AuthUserEntity, str]:
        """Generate a replacement password for an MVP account."""
        self._require_admin(actor)
        user = session.get(AuthUserEntity, user_id)
        if not user:
            raise AuthError("User not found")
        temporary_password = self.generate_temporary_password()
        user.password_hash = self.hash_password(temporary_password)
        user.must_change_password = False
        user.status = "active"
        user.password_changed_at = self._now()
        self._audit(session, "password_reset", user_id=user.id, actor_user_id=actor.id)
        return user, temporary_password

    def initialize_admin(
        self,
        session: Session,
        *,
        email: str,
        password: str,
        display_name: str = "Administrator",
    ) -> AuthUserEntity:
        """Create the first administrator; refuse to overwrite an existing account."""
        normalized_email = self.normalize_email(email)
        self._check_email_domain(normalized_email)
        if session.scalar(select(AuthUserEntity).where(AuthUserEntity.role == "admin")):
            raise AuthError("An administrator already exists")
        user = AuthUserEntity(
            id=str(uuid.uuid4()),
            email=normalized_email,
            display_name=display_name.strip() or "Administrator",
            password_hash=self.hash_password(password),
            role="admin",
            status="active",
            enabled=True,
            must_change_password=False,
        )
        session.add(user)
        self._audit(session, "admin_initialized", user_id=user.id)
        return user
