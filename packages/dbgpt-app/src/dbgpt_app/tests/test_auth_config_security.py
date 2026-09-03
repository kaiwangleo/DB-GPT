"""Security invariants for authentication cookie configuration."""

import pytest

from dbgpt_app.config import AuthParameters


def test_cross_site_cookie_requires_secure_transport():
    with pytest.raises(ValueError, match="cookie_secure"):
        AuthParameters(cookie_same_site="none", cookie_secure=False)


def test_secure_cross_site_cookie_is_allowed():
    config = AuthParameters(cookie_same_site="none", cookie_secure=True)
    assert config.cookie_same_site == "none"
