"""The ARUS Flood Outlook integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .card_registration import async_register_card, async_unregister_card
from .const import DOMAIN, PLATFORMS
from .coordinator import ArusConfigEntry, ArusCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_WS_REGISTERED_KEY = f"{DOMAIN}_ws_registered"


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/get_card_data",
        vol.Optional("entry_id"): str,
        vol.Optional("lat"): cv.latitude,
        vol.Optional("lon"): cv.longitude,
    }
)
@websocket_api.async_response
async def ws_get_card_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return compact flood outlook, shelters, warnings, and grid for the Lovelace card."""
    entries = hass.config_entries.async_entries(DOMAIN)
    entry_id = msg.get("entry_id")
    coordinator: ArusCoordinator | None = None

    for entry in entries:
        if entry_id and entry.entry_id != entry_id:
            continue
        if entry.state is ConfigEntryState.LOADED and getattr(entry, "runtime_data", None) is not None:
            coordinator = entry.runtime_data
            break

    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "No active ARUS entry found")
        return

    payload = coordinator.get_card_payload(lat=msg.get("lat"), lon=msg.get("lon"))
    connection.send_result(msg["id"], payload)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Register WebSocket commands once."""
    if not hass.data.get(_WS_REGISTERED_KEY):
        websocket_api.async_register_command(hass, ws_get_card_data)
        hass.data[_WS_REGISTERED_KEY] = True
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ArusConfigEntry) -> bool:
    """Set up ARUS Flood Outlook from a config entry."""
    if not hass.data.get(_WS_REGISTERED_KEY):
        websocket_api.async_register_command(hass, ws_get_card_data)
        hass.data[_WS_REGISTERED_KEY] = True

    coordinator = ArusCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await async_register_card(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ArusConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ArusConfigEntry) -> None:
    """Remove Lovelace resource if this was the last config entry."""
    if not hass.config_entries.async_entries(DOMAIN):
        await async_unregister_card(hass)


async def _async_reload_entry(hass: HomeAssistant, entry: ArusConfigEntry) -> None:
    """Reload config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
