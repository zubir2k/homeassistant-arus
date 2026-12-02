"""Tests for ARUS setup, unload, diagnostics, and WebSocket card payload."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from arus import ArusError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.arus.const import (
    CONF_BASE_URL,
    CONF_ENABLE_ARUS,
    DEFAULT_BASE_URL,
    DOMAIN,
)
from custom_components.arus.diagnostics import async_get_config_entry_diagnostics


async def test_setup_unload_and_diagnostics_redaction(
    hass, sample_shelters, sample_warnings, sample_context, sample_grid
) -> None:
    """Test entry setup, diagnostics redaction, dynamic shelter distances, and unload."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home ARUS",
        unique_id="2.900_101.900",
        data={
            CONF_NAME: "Home ARUS",
            CONF_LATITUDE: 2.9,
            CONF_LONGITUDE: 101.9,
            CONF_ENABLE_ARUS: True,
            CONF_BASE_URL: "https://private.arus.example",
        },
    )
    entry.add_to_hass(hass)

    with patch("custom_components.arus.coordinator.ArusClient") as mock_client_cls:
        client = mock_client_cls.return_value
        client.get_shelters = AsyncMock(return_value=sample_shelters)
        client.get_weather_warnings = AsyncMock(return_value=sample_warnings)
        client.get_context = AsyncMock(return_value=sample_context)
        client.get_basin_grid = AsyncMock(return_value=sample_grid)

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    coordinator = entry.runtime_data

    # Diagnostics must redact latitude, longitude, and base_url
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"]["data"][CONF_LATITUDE] == "**REDACTED**"
    assert diag["entry"]["data"][CONF_LONGITUDE] == "**REDACTED**"
    assert diag["entry"]["data"][CONF_BASE_URL] == "**REDACTED**"
    assert diag["data"]["basin_id"] == "sg-langat"
    assert diag["data"]["active_flood_pps_count"] == 2

    # Card payload must dynamically recompute shelter distances for Kuantan coordinates
    payload_kuantan = coordinator.get_card_payload(lat=3.807, lon=103.326)
    assert payload_kuantan["ready"] is True
    assert payload_kuantan["shelters"][0]["name"] == "PPS Dewan Kuantan"
    assert payload_kuantan["shelters"][0]["distance_km"] == 0.0
    # Outside sg-langat grid bounds -> point depth & risk should be None, not fake 0.0/low
    assert payload_kuantan["local_depth_m"] is None
    assert payload_kuantan["risk_level"] is None

    # Unload cleanly
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_graceful_degradation_when_arus_fails(
    hass, sample_shelters, sample_warnings
) -> None:
    """Official feeds still succeed even if ARUS outlook API fails."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home ARUS",
        unique_id="3.009_101.787",
        data={
            CONF_NAME: "Home ARUS",
            CONF_LATITUDE: 3.009,
            CONF_LONGITUDE: 101.787,
            CONF_ENABLE_ARUS: True,
            CONF_BASE_URL: DEFAULT_BASE_URL,
        },
    )
    entry.add_to_hass(hass)

    with patch("custom_components.arus.coordinator.ArusClient") as mock_client_cls:
        client = mock_client_cls.return_value
        client.get_shelters = AsyncMock(return_value=sample_shelters)
        client.get_weather_warnings = AsyncMock(return_value=sample_warnings)
        client.get_context = AsyncMock(side_effect=ArusError("ARUS maintenance"))

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.home_arus_active_flood_pps").state == "2"
    assert hass.states.get("sensor.home_arus_weather_warnings").state == "1"
    # ARUS-dependent sensors must be unknown rather than falsely reporting low/0.0
    assert hass.states.get("sensor.home_arus_flood_risk").state == "unknown"
    assert hass.states.get("sensor.home_arus_local_flood_depth").state == "unknown"
    assert hass.states.get("sensor.home_arus_basin_peak_depth").state == "unknown"
    assert hass.states.get("binary_sensor.home_arus_flood_alert").state == "unknown"
    assert hass.states.get("binary_sensor.home_arus_weather_warning_active").state == "on"
