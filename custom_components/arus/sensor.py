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
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTR_BASIN_ID, ATTR_CYCLE_ISO, ATTR_NEAREST_PPS, ATTR_WARNINGS, DOMAIN
from .coordinator import ArusCoordinator, ArusData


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
        icon="mdi:home-flood",
        value_fn=lambda d: d.point_sample.risk_level if d.point_sample else "low",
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
        icon="mdi:waves-arrow-up",
        value_fn=lambda d: d.point_sample.depth_m if d.point_sample else 0.0,
    ),
    ArusSensorDescription(
        key="basin_peak_depth",
        translation_key="basin_peak_depth",
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:wave",
        value_fn=lambda d: d.grid_summary.peak_depth_m if d.grid_summary else 0.0,
    ),
    ArusSensorDescription(
        key="antecedent_rain",
        translation_key="antecedent_rain",
        native_unit_of_measurement="mm",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-pouring",
        value_fn=lambda d: d.context.antecedent_rain_mm if d.context else None,
    ),
    ArusSensorDescription(
        key="flooded_area",
        translation_key="flooded_area",
        native_unit_of_measurement="km²",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:texture-box",
        value_fn=lambda d: d.grid_summary.flooded_area_km2 if d.grid_summary else 0.0,
    ),
    ArusSensorDescription(
        key="active_flood_pps",
        translation_key="active_flood_pps",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:home-group",
        value_fn=lambda d: d.shelters.active_flood_pps_count,
        attrs_fn=_nearest_pps_attrs,
    ),
    ArusSensorDescription(
        key="active_flood_victims",
        translation_key="active_flood_victims",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:account-group",
        value_fn=lambda d: d.shelters.total_flood_victims,
    ),
    ArusSensorDescription(
        key="nearest_pps_distance",
        translation_key="nearest_pps_distance",
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:map-marker-distance",
        value_fn=lambda d: (
            d.shelters.shelters[0].distance_km if d.shelters.shelters else None
        ),
    ),
    ArusSensorDescription(
        key="weather_warnings",
        translation_key="weather_warnings",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-lightning-rainy",
        value_fn=lambda d: len(d.warnings),
        attrs_fn=lambda d: {
            ATTR_WARNINGS: [
                {"title_en": w.title_en, "valid_to": w.valid_to} for w in d.warnings[:5]
            ]
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ARUS sensors from a config entry."""
    coordinator: ArusCoordinator = entry.runtime_data
    async_add_entities(ArusSensor(coordinator, entry, desc) for desc in SENSORS)


class ArusSensor(CoordinatorEntity[ArusCoordinator], SensorEntity):
    """Representation of an ARUS sensor."""

    entity_description: ArusSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ArusCoordinator,
        entry: ConfigEntry,
        description: ArusSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="ARUS · JKM · METMalaysia",
            entry_type=DeviceEntryType.SERVICE,
        )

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
