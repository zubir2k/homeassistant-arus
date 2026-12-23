"""Tests for ARUS sensor and binary sensor platforms."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.arus.const import (
    CONF_BASE_URL,
    CONF_ENABLE_ARUS,
    DEFAULT_BASE_URL,
    DOMAIN,
)


async def test_sensors_and_binary_sensors(
    hass, sample_shelters, sample_warnings, sample_context, sample_grid
) -> None:
    """Verify all 9 sensors and 2 binary sensors report expected values."""
    # Point (2.9, 101.9) maps to row=1, col=1 -> depth=1.5m -> risk="danger"
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home ARUS",
        unique_id="2.900_101.900",
        data={
            CONF_NAME: "Home ARUS",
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

    assert hass.states.get("sensor.home_arus_flood_risk").state == "danger"
    assert hass.states.get("sensor.home_arus_local_flood_depth").state == "1.5"
    assert hass.states.get("sensor.home_arus_basin_peak_depth").state == "1.5"
    assert hass.states.get("sensor.home_arus_antecedent_rainfall").state == "42.5"
    assert hass.states.get("sensor.home_arus_basin_flooded_area").state == "0.75"
    assert hass.states.get("sensor.home_arus_active_flood_pps").state == "2"
    assert hass.states.get("sensor.home_arus_active_flood_victims").state == "200"
    assert hass.states.get("sensor.home_arus_nearest_pps_distance").state == "1.2"
    assert hass.states.get("sensor.home_arus_weather_warnings").state == "1"

    assert hass.states.get("binary_sensor.home_arus_flood_alert").state == "on"
    assert hass.states.get("binary_sensor.home_arus_weather_warning_active").state == "on"
