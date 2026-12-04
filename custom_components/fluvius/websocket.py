"""Read-only authenticated access to original Fluvius history."""

from __future__ import annotations

from datetime import datetime

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant

from .const import DOMAIN


def async_register_history_api(hass: HomeAssistant) -> None:
    """Register the history command once during integration setup."""
    websocket_api.async_register_command(hass, websocket_history)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "fluvius/history",
        vol.Required("entry_id"): str,
        vol.Required("start"): str,
        vol.Required("end"): str,
        vol.Optional("kind", default="intervals"): vol.In(("intervals", "days")),
    }
)
@websocket_api.async_response
async def websocket_history(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Expose source records only to authenticated Home Assistant administrators."""
    if not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "Administrator access required")
        return
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], "not_found", "Fluvius entry not found")
        return
    runtime = getattr(entry, "runtime_data", None)
    if runtime is None or runtime.statistics is None:
        connection.send_error(msg["id"], "not_ready", "Fluvius history is not loaded")
        return
    try:
        records = runtime.statistics.get_history(
            datetime.fromisoformat(msg["start"]),
            datetime.fromisoformat(msg["end"]),
            msg["kind"],
        )
    except (ValueError, OverflowError):
        connection.send_error(msg["id"], "invalid_format", "Invalid history date range")
        return
    connection.send_result(
        msg["id"],
        {
            "entry_id": entry.entry_id,
            "kind": msg["kind"],
            "unit": str(runtime.statistics.unit),
            "records": records,
        },
    )
