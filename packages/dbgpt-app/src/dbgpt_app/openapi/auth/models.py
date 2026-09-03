"""SQLAlchemy entities for invitation-based local authentication."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)

from dbgpt.storage.metadata import Model


class AuthUserEntity(Model):
    """An invited or active DB-GPT user identified by normalized email."""

    __tablename__ = "dbgpt_auth_user"
    __table_args__ = (
        Index("uk_dbgpt_auth_user_email", "email", unique=True),
        Index("idx_dbgpt_auth_user_status", "status"),
        Index("idx_dbgpt_auth_user_expires", "expires_at"),
    )

    id = Column(String(36), primary_key=True, nullable=False)
    email = Column(String(320), nullable=False)
    display_name = Column(String(128), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="user", server_default="user")
    status = Column(
        String(16), nullable=False, default="invited", server_default="invited"
    )
    enabled = Column(Boolean, nullable=False, default=True, server_default="1")
    must_change_password = Column(
        Boolean, nullable=False, default=True, server_default="1"
    )
    failed_login_count = Column(Integer, nullable=False, default=0, server_default="0")
    locked_until = Column(DateTime, nullable=True)
    password_changed_at = Column(DateTime, nullable=True)
    last_login_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    created_by = Column(String(36), nullable=True)
    created_at = Column(
        DateTime, nullable=False, default=datetime.now, server_default=func.now()
    )
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        server_default=func.now(),
    )


class AuthSessionEntity(Model):
    """A hashed browser session token bound to one authentication user."""

    __tablename__ = "dbgpt_auth_session"
    __table_args__ = (
        Index("uk_dbgpt_auth_session_token", "token_hash", unique=True),
        Index("idx_dbgpt_auth_session_user", "user_id"),
        Index("idx_dbgpt_auth_session_expiry", "expires_at"),
    )

    id = Column(String(36), primary_key=True, nullable=False)
    user_id = Column(
        String(36),
        ForeignKey("dbgpt_auth_user.id", ondelete="CASCADE"),
        nullable=False,
    )
    token_hash = Column(String(64), nullable=False)
    purpose = Column(
        String(32), nullable=False, default="login", server_default="login"
    )
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    client_ip = Column(String(64), nullable=True)
    user_agent = Column(String(512), nullable=True)
    created_at = Column(
        DateTime, nullable=False, default=datetime.now, server_default=func.now()
    )
    last_seen_at = Column(DateTime, nullable=True)


class AuthAuditLogEntity(Model):
    """An append-only authentication event record without secret material."""

    __tablename__ = "dbgpt_auth_audit_log"
    __table_args__ = (
        Index("idx_dbgpt_auth_audit_user_time", "user_id", "created_at"),
        Index("idx_dbgpt_auth_audit_event_time", "event_type", "created_at"),
    )

    id = Column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    user_id = Column(String(36), nullable=True)
    actor_user_id = Column(String(36), nullable=True)
    event_type = Column(String(64), nullable=False)
    success = Column(Boolean, nullable=False, default=True, server_default="1")
    client_ip = Column(String(64), nullable=True)
    detail_json = Column(JSON, nullable=True)
    created_at = Column(
        DateTime, nullable=False, default=datetime.now, server_default=func.now()
    )
