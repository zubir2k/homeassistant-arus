"""Test fixtures for ARUS Flood Outlook."""

from __future__ import annotations

try:
    import pycares

    if hasattr(pycares, "_shutdown_manager"):
        pycares._shutdown_manager.start()
    else:
        pycares.Channel()
except Exception:  # noqa: BLE001
    pass

try:
    import habluetooth.util as _hbt_util

    if not hasattr(_hbt_util, "recover_adapter"):
        _hbt_util.recover_adapter = lambda *_args, **_kwargs: None
except Exception:  # noqa: BLE001
    pass

from unittest.mock import AsyncMock, patch

from arus import (
    BasinContext,
    BasinGrid,
    Shelter,
    ShelterSummary,
    WeatherWarning,
)
import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations in Home Assistant test harness."""
    yield


@pytest.fixture(autouse=True)
def skip_frontend(hass):
    """Stub card registration so integration tests do not require frontend/http."""
    hass.config.components.update({"frontend", "http", "person", "zone", "lovelace"})
    with (
        patch("custom_components.arus.async_register_card", AsyncMock()),
        patch("custom_components.arus.async_unregister_card", AsyncMock()),
    ):
        yield


@pytest.fixture
def sample_shelters() -> ShelterSummary:
    """Return a realistic JKM InfoBencana shelter summary."""
    s1 = Shelter(
        id=101,
        name="PPS SK Kajang",
        latitude=3.001,
        longitude=101.790,
        state="Selangor",
        district="Hulu Langat",
        mukim="Kajang",
        disaster_type="Banjir",
        victims=120,
        families=35,
        capacity_pct=60.0,
        distance_km=1.2,
    )
    s2 = Shelter(
        id=202,
        name="PPS Dewan Kuantan",
        latitude=3.807,
        longitude=103.326,
        state="Pahang",
        district="Kuantan",
        mukim="Kuala Kuantan",
        disaster_type="Banjir",
        victims=80,
        families=22,
        capacity_pct=40.0,
        distance_km=192.5,
    )
    return ShelterSummary(
        total_points=2,
        active_flood_pps_count=2,
        total_flood_victims=200,
        affected_states=["Pahang", "Selangor"],
        shelters=[s1, s2],
    )


@pytest.fixture
def sample_warnings() -> list[WeatherWarning]:
    """Return sample METMalaysia weather warnings."""
    return [
        WeatherWarning(
            issued="2026-12-02T08:00:00+08:00",
            title_en="Thunderstorm Warning",
            title_bm="Amaran Ribut Petir",
            heading_en="Heavy rain expected",
            heading_bm="Hujan lebat dijangka",
            text_en="Heavy rain over Selangor.",
            text_bm="Hujan lebat di Selangor.",
            valid_from="2026-12-02T08:00:00+08:00",
            valid_to="2026-12-02T12:00:00+08:00",
        )
    ]


@pytest.fixture
def sample_context() -> BasinContext:
    """Return a sample ARUS basin context."""
    return BasinContext(
        basin_id="sg-langat",
        wgs84_bounds=(101.5, 2.8, 102.0, 3.2),
        cycle_iso="2026-12-02T06:00:00Z",
        valid_until_iso="2026-12-02T12:00:00Z",
        antecedent_rain_mm=42.5,
        observed_gauges=[],
        active_incidents=[],
        warnings=[],
        hourly_tide_m=[],
    )


@pytest.fixture
def sample_grid() -> BasinGrid:
    """Return a compact 2x2 ARUS basin grid covering (101.5..102.0, 2.8..3.2)."""
    return BasinGrid(
        basin_id="sg-langat",
        run_id="run-001",
        cycle_iso="2026-12-02T06:00:00Z",
        cols=2,
        rows=2,
        dx_m=500.0,
        dy_m=500.0,
        wgs84_bounds=(101.5, 2.8, 102.0, 3.2),
        threshold_m=0.15,
        max_depth_m=[0.0, 0.65, 0.2, 1.5],
        max_speed_m_s=[0.0, 0.5, 0.2, 1.1],
        max_hazard_m2_s=[0.0, 0.3, 0.1, 1.6],
        onset_time_s=[None, 3600.0, 7200.0, 1800.0],
    )
