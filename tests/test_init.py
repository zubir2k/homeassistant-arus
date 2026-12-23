"""Tests for ARUS setup, unload, outages, diagnostics, and WebSocket card payload."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from arus import ArusError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import voluptuous as vol

from custom_components.arus import ws_get_card_data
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
        client.get_water_levels = AsyncMock(return_value=None)
        client.get_alerts = AsyncMock(return_value=None)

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
        client.get_water_levels = AsyncMock(side_effect=ArusError("ARUS maintenance"))
        client.get_alerts = AsyncMock(side_effect=ArusError("ARUS maintenance"))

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


async def test_official_feed_outage_triggers_setup_retry_and_unavailable(
    hass, sample_shelters, sample_warnings, sample_context, sample_grid
) -> None:
    """Official JKM/MET feed failure triggers SETUP_RETRY on setup and unavailable on refresh."""
    entry_retry = MockConfigEntry(
        domain=DOMAIN,
        title="Retry ARUS",
        unique_id="3.100_101.700",
        data={
            CONF_NAME: "Retry ARUS",
            CONF_LATITUDE: 3.1,
            CONF_LONGITUDE: 101.7,
            CONF_ENABLE_ARUS: True,
            CONF_BASE_URL: DEFAULT_BASE_URL,
        },
    )
    entry_retry.add_to_hass(hass)

    with patch("custom_components.arus.coordinator.ArusClient") as mock_client_cls:
        mock_client_cls.return_value.get_shelters = AsyncMock(
            side_effect=ArusError("JKM offline")
        )
        assert not await hass.config_entries.async_setup(entry_retry.entry_id)
        await hass.async_block_till_done()

    assert entry_retry.state is ConfigEntryState.SETUP_RETRY

    # Now verify subsequent refresh failure marks entities unavailable
    entry_ok = MockConfigEntry(
        domain=DOMAIN,
        title="Live ARUS",
        unique_id="2.900_101.900",
        data={
            CONF_NAME: "Live ARUS",
            CONF_LATITUDE: 2.9,
            CONF_LONGITUDE: 101.9,
            CONF_ENABLE_ARUS: True,
            CONF_BASE_URL: DEFAULT_BASE_URL,
        },
    )
    entry_ok.add_to_hass(hass)

    with patch("custom_components.arus.coordinator.ArusClient") as mock_client_cls:
        client = mock_client_cls.return_value
        client.get_shelters = AsyncMock(return_value=sample_shelters)
        client.get_weather_warnings = AsyncMock(return_value=sample_warnings)
        client.get_context = AsyncMock(return_value=sample_context)
        client.get_basin_grid = AsyncMock(return_value=sample_grid)
        client.get_water_levels = AsyncMock(return_value=None)
        client.get_alerts = AsyncMock(return_value=None)

        assert await hass.config_entries.async_setup(entry_ok.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get("sensor.live_arus_active_flood_pps").state == "2"

        client.get_shelters = AsyncMock(side_effect=ArusError("network down"))
        await entry_ok.runtime_data.async_refresh()
        await hass.async_block_till_done()

    assert hass.states.get("sensor.live_arus_active_flood_pps").state == "unavailable"


async def test_ws_get_card_data_handler_and_validation(
    hass, sample_shelters, sample_warnings, sample_context, sample_grid
) -> None:
    """Test WebSocket command error handling, coordinate validation, and payload response."""
    conn = MagicMock()

    # Schema rejects invalid coordinates
    with pytest.raises(vol.Invalid):
        ws_get_card_data._ws_schema(
            {"id": 1, "type": f"{DOMAIN}/get_card_data", "lat": 999.0, "lon": 101.7}
        )

    # No loaded entry returns not_found
    ws_get_card_data(hass, conn, {"id": 1, "type": f"{DOMAIN}/get_card_data"})
    await hass.async_block_till_done()
    conn.send_error.assert_called_once_with(1, "not_found", "No active ARUS entry found")

    # With loaded entry, returns compact card payload
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="WS ARUS",
        unique_id="2.900_101.900",
        data={
            CONF_NAME: "WS ARUS",
            CONF_LATITUDE: 2.9,
            CONF_LONGITUDE: 101.9,
            CONF_ENABLE_ARUS: True,
            CONF_BASE_URL: DEFAULT_BASE_URL,
        },
    )
    entry.add_to_hass(hass)

    with patch("custom_components.arus.coordinator.ArusClient") as mock_client_cls:
        client = mock_client_cls.return_value
        client.get_shelters = AsyncMock(return_value=sample_shelters)
        client.get_weather_warnings = AsyncMock(return_value=sample_warnings)
        client.get_context = AsyncMock(return_value=sample_context)
        client.get_basin_grid = AsyncMock(return_value=sample_grid)
        client.get_water_levels = AsyncMock(return_value=None)
        client.get_alerts = AsyncMock(return_value=None)

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    conn.reset_mock()
    ws_get_card_data(
        hass,
        conn,
        {"id": 2, "type": f"{DOMAIN}/get_card_data", "lat": 2.9, "lon": 101.9},
    )
    await hass.async_block_till_done()
    conn.send_result.assert_called_once()
    msg_id, payload = conn.send_result.call_args.args
    assert msg_id == 2
    assert payload["ready"] is True
    assert payload["risk_level"] == "danger"
    assert payload["basin_id"] == "sg-langat"
