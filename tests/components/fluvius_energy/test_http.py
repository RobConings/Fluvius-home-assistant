"""Regression test for the Fluvius B2C cookie configuration."""

from unittest.mock import patch

from custom_components.fluvius.http import async_create_fluvius_session


async def test_fluvius_session_cookie_compatibility(hass):
    """Keep cookies unquoted without accepting cookies from IP addresses."""
    with (
        patch("custom_components.fluvius.http.aiohttp.CookieJar") as jar,
        patch(
            "custom_components.fluvius.http.aiohttp_client.async_create_clientsession"
        ) as create_session,
    ):
        result = async_create_fluvius_session(hass)

    jar.assert_called_once_with(unsafe=False, quote_cookie=False)
    assert create_session.call_args.kwargs["cookie_jar"] is jar.return_value
    assert result is create_session.return_value
