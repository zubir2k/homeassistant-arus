"""Sensor platform for ARUS Flood Outlook."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfArea, UnitOfLength, UnitOfPrecipitationDepth
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ATTR_BASIN_ID, ATTR_CYCLE_ISO, ATTR_NEAREST_PPS, ATTR_WARNINGS
from .coordinator import ArusConfigEntry, ArusCoordinator, ArusData
from .entity import ArusEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class ArusSensorDescription(SensorEntityDescription):
    """Describe an ARUS sensor."""

    value_fn: Callable[[ArusData], Any]
    attrs_fn: Callable[[ArusData], dict[str, Any]] | None = None


def _nearest_pps_attrs(data: ArusData) -> dict[str, Any]:
    return {
        ATTR_NEAREST_PPS: [
            {
                "name": s.name,
                "state": s.state,
                "district": s.district,
                "disaster_type": s.disaster_type,
                "victims": s.victims,
                "capacity_pct": s.capacity_pct,
                "distance_km": s.distance_km,
            }
            for s in data.shelters.shelters[:5]
        ]
    }


SENSORS: tuple[ArusSensorDescription, ...] = (
    ArusSensorDescription(
        key="flood_risk",
        translation_key="flood_risk",
        device_class=SensorDeviceClass.ENUM,
        options=["low", "moderate", "high", "danger"],
        value_fn=lambda d: d.point_sample.risk_level if d.point_sample is not None else None,
        attrs_fn=lambda d: {
            ATTR_BASIN_ID: d.context.basin_id if d.context else None,
            ATTR_CYCLE_ISO: d.context.cycle_iso if d.context else None,
        },
    ),
    ArusSensorDescription(
        key="local_flood_depth",
        translation_key="local_flood_depth",
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.point_sample.depth_m if d.point_sample is not None else None,
    ),
    ArusSensorDescription(
        key="basin_peak_depth",
        translation_key="basin_peak_depth",
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.grid_summary.peak_depth_m if d.grid_summary is not None else None,
    ),
    ArusSensorDescription(
        key="antecedent_rain",
        translation_key="antecedent_rain",
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        device_class=SensorDeviceClass.PRECIPITATION,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.context.antecedent_rain_mm if d.context is not None else None,
    ),
    ArusSensorDescription(
        key="flooded_area",
        translation_key="flooded_area",
        native_unit_of_measurement=UnitOfArea.SQUARE_KILOMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.grid_summary.flooded_area_km2 if d.grid_summary is not None else None,
    ),
    ArusSensorDescription(
        key="active_flood_pps",
        translation_key="active_flood_pps",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.shelters.active_flood_pps_count,
        attrs_fn=_nearest_pps_attrs,
    ),
    ArusSensorDescription(
        key="active_flood_victims",
        translation_key="active_flood_victims",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.shelters.total_flood_victims,
    ),
    ArusSensorDescription(
        key="nearest_pps_distance",
        translation_key="nearest_pps_distance",
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: (
            d.shelters.shelters[0].distance_km if d.shelters.shelters else None
        ),
    ),
    ArusSensorDescription(
        key="weather_warnings",
        translation_key="weather_warnings",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: len(d.warnings),
        attrs_fn=lambda d: {
            ATTR_WARNINGS: [
                {"title_en": w.title_en, "valid_to": w.valid_to} for w in d.warnings[:5]
            ]
        },
    ),
    ArusSensorDescription(
        key="nearest_river_level",
        translation_key="nearest_river_level",
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: (
            d.water_levels.stations[0].level_m
            if d.water_levels and d.water_levels.stations
            else None
        ),
        attrs_fn=lambda d: (
            {
                "station_name": d.water_levels.stations[0].name,
                "river": d.water_levels.stations[0].river,
                "status": d.water_levels.stations[0].status,
                "trend": d.water_levels.stations[0].trend,
                "delta_1h_m": d.water_levels.stations[0].delta_1h_m,
                "distance_km": d.water_levels.stations[0].distance_km,
                "normal_m": d.water_levels.stations[0].normal_m,
                "alert_m": d.water_levels.stations[0].alert_m,
                "warning_m": d.water_levels.stations[0].warning_m,
                "danger_m": d.water_levels.stations[0].danger_m,
            }
            if d.water_levels and d.water_levels.stations
            else {}
        ),
    ),
    ArusSensorDescription(
        key="flash_flood_warnings",
        translation_key="flash_flood_warnings",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.alerts.now_warnings if d.alerts else 0,
        attrs_fn=lambda d: (
            {
                "now_watches": d.alerts.now_watches,
                "peak_3h_warnings": d.alerts.peak_3h_warnings,
                "nearest_alert": (
                    {
                        "label": d.alerts.alerts[0].label,
                        "tier": d.alerts.alerts[0].tier,
                        "trigger_label": d.alerts.alerts[0].trigger_label,
                        "peak_mm_hr": d.alerts.alerts[0].peak_mm_hr,
                        "distance_km": d.alerts.alerts[0].distance_km,
                    }
                    if d.alerts.alerts
                    else None
                ),
            }
            if d.alerts
            else {}
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ARUS sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(ArusSensor(coordinator, entry, desc) for desc in SENSORS)


class ArusSensor(ArusEntity, SensorEntity):
    """Representation of an ARUS sensor."""

    entity_description: ArusSensorDescription
    _unrecorded_attributes = frozenset({ATTR_NEAREST_PPS, ATTR_WARNINGS, "nearest_alert"})

    def __init__(
        self,
        coordinator: ArusCoordinator,
        entry: ArusConfigEntry,
        description: ArusSensorDescription,
    ) -> None:
        """Initialize an ARUS sensor."""
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return lean, recorder-safe attributes."""
        if self.coordinator.data is None or self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)
