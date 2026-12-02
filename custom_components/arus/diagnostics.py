"""Diagnostics support for ARUS Flood Outlook."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant

from .const import CONF_BASE_URL
from .coordinator import ArusConfigEntry

TO_REDACT: set[str] = {CONF_LATITUDE, CONF_LONGITUDE, CONF_BASE_URL}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ArusConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry with sensitive location/URL redacted."""
    coordinator = entry.runtime_data
    data = coordinator.data

    snapshot: dict[str, Any] | None = None
    if data is not None:
        snapshot = {
            "basin_id": data.context.basin_id if data.context else None,
            "cycle_iso": data.context.cycle_iso if data.context else None,
            "antecedent_rain_mm": data.context.antecedent_rain_mm if data.context else None,
            "point_sample": asdict(data.point_sample) if data.point_sample else None,
            "grid_summary": asdict(data.grid_summary) if data.grid_summary else None,
            "active_flood_pps_count": data.shelters.active_flood_pps_count,
            "total_flood_victims": data.shelters.total_flood_victims,
            "affected_states": data.shelters.affected_states,
            "weather_warnings_count": len(data.warnings),
        }

    return {
        "entry": async_redact_data(
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "data": dict(entry.data),
                "options": dict(entry.options),
            },
            TO_REDACT,
        ),
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "enable_arus": coordinator.enable_arus,
        },
        "data": snapshot,
    }
