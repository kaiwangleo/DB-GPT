"""Tests for the phase 2 authentication metadata model."""

from sqlalchemy import create_engine, inspect

from dbgpt_app.openapi.auth.models import (
    AuthUserEntity,
)


def test_auth_models_create_expected_sqlite_schema():
    engine = create_engine("sqlite:///:memory:")
    AuthUserEntity.metadata.create_all(engine)

    inspector = inspect(engine)
    assert set(inspector.get_table_names()) >= {
        "dbgpt_auth_user",
        "dbgpt_auth_session",
        "dbgpt_auth_audit_log",
    }

    user_columns = {
        column["name"] for column in inspector.get_columns("dbgpt_auth_user")
    }
    assert {
        "email",
        "password_hash",
        "must_change_password",
        "expires_at",
    } <= user_columns

    session_columns = {
        column["name"] for column in inspector.get_columns("dbgpt_auth_session")
    }
    assert {"user_id", "token_hash", "expires_at", "revoked_at"} <= session_columns

    audit_columns = {
        column["name"] for column in inspector.get_columns("dbgpt_auth_audit_log")
    }
    assert {"event_type", "success", "detail_json", "created_at"} <= audit_columns


def test_auth_session_has_user_foreign_key_and_unique_token_index():
    engine = create_engine("sqlite:///:memory:")
    AuthUserEntity.metadata.create_all(engine)

    foreign_keys = inspect(engine).get_foreign_keys("dbgpt_auth_session")
    assert any(
        fk["referred_table"] == "dbgpt_auth_user" and fk["referred_columns"] == ["id"]
        for fk in foreign_keys
    )

    indexes = inspect(engine).get_indexes("dbgpt_auth_session")
    assert any(
        index["name"] == "uk_dbgpt_auth_session_token" and index["unique"] == 1
        for index in indexes
    )
