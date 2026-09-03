"""Tests for agent context configuration."""

import pytest

from dbgpt.util.configure.manager import ConfigurationManager
from dbgpt_app.config import AgentContextParameters, ApplicationConfig, AuthParameters


def test_max_parallel_subagents_uses_builtin_default(monkeypatch):
    """Use the built-in limit when neither TOML nor the environment sets it."""
    monkeypatch.delenv("DBGPT_MAX_PARALLEL_SUBAGENTS", raising=False)

    config = AgentContextParameters()

    assert config.max_parallel_subagents == 3


def test_max_parallel_subagents_accepts_config_value(monkeypatch):
    """Keep the value parsed from the TOML configuration."""
    monkeypatch.delenv("DBGPT_MAX_PARALLEL_SUBAGENTS", raising=False)

    config = AgentContextParameters(max_parallel_subagents=5)

    assert config.max_parallel_subagents == 5


@pytest.mark.parametrize("configured_value", [0, -1])
def test_non_positive_max_parallel_subagents_config_uses_default(
    monkeypatch, configured_value
):
    """Prevent non-positive TOML values from disabling the dispatch tool."""
    monkeypatch.delenv("DBGPT_MAX_PARALLEL_SUBAGENTS", raising=False)

    config = AgentContextParameters(max_parallel_subagents=configured_value)

    assert config.max_parallel_subagents == 3


def test_configuration_manager_parses_max_parallel_subagents(monkeypatch):
    """Parse the field through the same configuration manager used at startup."""
    monkeypatch.delenv("DBGPT_MAX_PARALLEL_SUBAGENTS", raising=False)
    manager = ConfigurationManager({"agent_context": {"max_parallel_subagents": 5}})

    config = manager.parse_config(AgentContextParameters, "agent_context")

    assert config.max_parallel_subagents == 5


def test_max_parallel_subagents_environment_overrides_config(monkeypatch):
    """Let deployments override the TOML value with a direct environment variable."""
    monkeypatch.setenv("DBGPT_MAX_PARALLEL_SUBAGENTS", "4")

    config = AgentContextParameters(max_parallel_subagents=5)

    assert config.max_parallel_subagents == 4


def test_invalid_max_parallel_subagents_environment_keeps_config(monkeypatch):
    """Ignore invalid environment values instead of discarding valid TOML config."""
    monkeypatch.setenv("DBGPT_MAX_PARALLEL_SUBAGENTS", "invalid")

    config = AgentContextParameters(max_parallel_subagents=5)

    assert config.max_parallel_subagents == 5


def test_auth_defaults_are_safe_for_development():
    config = AuthParameters()

    assert config.enabled is False
    assert config.provider == "local_email"
    assert config.registration_enabled is False
    assert config.cookie_http_only is True
    assert config.cookie_same_site == "lax"


def test_auth_configuration_normalizes_domains_and_same_site():
    config = AuthParameters(
        enabled=True,
        allowed_email_domains=[" @Company.COM ", "", "internal.company.com"],
        cookie_same_site="STRICT",
    )

    assert config.allowed_email_domains == ["company.com", "internal.company.com"]
    assert config.cookie_same_site == "strict"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"provider": "lark"},
        {"password_hash_algorithm": "md5"},
        {"password_min_length": 7},
        {"temporary_password_length": 8, "password_min_length": 12},
        {"session_ttl_seconds": 0},
        {"cookie_same_site": "invalid"},
    ],
)
def test_auth_configuration_rejects_invalid_values(kwargs):
    with pytest.raises(ValueError):
        AuthParameters(**kwargs)


def test_application_config_exposes_auth_section():
    config = ApplicationConfig()

    assert isinstance(config.auth, AuthParameters)


def test_configuration_manager_parses_auth_section_and_resolves_signing_key(
    monkeypatch,
):
    """Resolve secret material from the environment when parsing the auth section."""
    monkeypatch.setenv("DBGPT_SESSION_SIGNING_KEY", "test-signing-key")

    manager = ConfigurationManager(
        {
            "auth": {
                "enabled": True,
                "session_signing_key": "${env:DBGPT_SESSION_SIGNING_KEY}",
                "allowed_email_domains": [" @COMPANY.COM "],
            }
        }
    )

    config = manager.parse_config(ApplicationConfig)

    assert config.auth.enabled is True
    assert config.auth.session_signing_key == "test-signing-key"
    assert config.auth.allowed_email_domains == ["company.com"]


def test_configuration_manager_requires_auth_signing_key_environment_value(
    monkeypatch,
):
    """Fail clearly when a referenced secret is not available at startup."""
    monkeypatch.delenv("DBGPT_SESSION_SIGNING_KEY", raising=False)

    manager = ConfigurationManager(
        {"auth": {"session_signing_key": "${env:DBGPT_SESSION_SIGNING_KEY}"}}
    )

    with pytest.raises(ValueError, match="DBGPT_SESSION_SIGNING_KEY"):
        manager.parse_config(ApplicationConfig)


@pytest.mark.parametrize("env_value", ["0", "-1"])
def test_non_positive_max_parallel_subagents_environment_keeps_config(
    monkeypatch, env_value
):
    """Ignore non-positive environment values instead of disabling dispatch."""
    monkeypatch.setenv("DBGPT_MAX_PARALLEL_SUBAGENTS", env_value)

    config = AgentContextParameters(max_parallel_subagents=5)

    assert config.max_parallel_subagents == 5
