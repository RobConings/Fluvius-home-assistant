"""Regression tests for the credential and OAuth trust boundary."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.fluvius.auth import (
    AUTH_HOST,
    DEFAULT_AUTHORITY,
    DEFAULT_REDIRECT_URI,
    AsyncFluviusHttpAuthenticator,
    FluviusAuthError,
    _require_https_host,
)


@pytest.mark.parametrize(
    "url",
    [
        "http://login.fluvius.be/",
        "https://login.fluvius.be.evil.example/",
        "https://login.fluvius.be@evil.example/",
        "https://evil.example@login.fluvius.be/",
        "https://login.fluvius.be:8443/",
        "https://login.fluvius.be\\@evil.example/",
    ],
)
def test_untrusted_auth_url_is_rejected(url):
    with pytest.raises(FluviusAuthError, match="Untrusted"):
        _require_https_host(url, AUTH_HOST)


def test_metadata_cannot_change_credential_or_callback_host():
    auth = AsyncFluviusHttpAuthenticator(MagicMock())
    for metadata in (
        {"clientId": "test", "authority": "https://evil.example/"},
        {"clientId": "test", "redirectUri": "https://evil.example/"},
    ):
        with pytest.raises(FluviusAuthError):
            auth._resolve_msal_settings(metadata)
    assert auth._resolve_msal_settings({"clientId": "test"})[:3] == (
        DEFAULT_AUTHORITY,
        "test",
        DEFAULT_REDIRECT_URI,
    )


def test_tenant_base_rejects_untrusted_host():
    auth = AsyncFluviusHttpAuthenticator(MagicMock())
    with pytest.raises(FluviusAuthError):
        auth._build_tenant_base(DEFAULT_AUTHORITY, "https://evil.example/")


def _redirect_session(location):
    session = MagicMock()
    response = MagicMock(status=302, headers={"Location": location})
    session.get.return_value.__aenter__.return_value = response
    return session


@pytest.mark.parametrize(
    "location",
    [
        "https://mijn.fluvius.be/?code=test",
        "https://mijn.fluvius.be/?code=test&state=wrong",
        "https://mijn.fluvius.be/?code=test&state=expected&state=",
        "https://mijn.fluvius.be/?code=&state=expected",
        "https://evil.example/?code=test&state=expected",
        "https://mijn.fluvius.be/wrong?code=test&state=expected",
        "https://evil.example/next",
    ],
)
async def test_invalid_callback_never_followed(location):
    session = _redirect_session(location)
    auth = AsyncFluviusHttpAuthenticator(session)
    with pytest.raises(FluviusAuthError):
        await auth._follow_redirects_for_code(
            DEFAULT_AUTHORITY, "expected", DEFAULT_REDIRECT_URI
        )
    session.get.assert_called_once()
    assert session.get.call_args.kwargs["allow_redirects"] is False


async def test_valid_callback_not_fetched():
    session = _redirect_session("https://mijn.fluvius.be/?code=test&state=expected")
    auth = AsyncFluviusHttpAuthenticator(session)
    assert await auth._follow_redirects_for_code(
        DEFAULT_AUTHORITY, "expected", DEFAULT_REDIRECT_URI
    ) == ("test", DEFAULT_REDIRECT_URI)
    session.get.assert_called_once()


async def test_refresh_redirect_not_followed_and_body_not_leaked():
    session = MagicMock()
    auth = AsyncFluviusHttpAuthenticator(session)
    auth._fetch_msal_metadata = AsyncMock(return_value={"clientId": "test"})
    response = MagicMock(status=307)
    response.text = AsyncMock(return_value="sensitive-server-response")
    session.post.return_value.__aenter__.return_value = response
    with pytest.raises(FluviusAuthError) as err:
        await auth.refresh("sensitive-refresh-token")
    assert "sensitive" not in str(err.value)
    assert session.post.call_args.kwargs["allow_redirects"] is False
    session.post.assert_called_once()
