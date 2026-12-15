"""Binary sensor platform for ARUS Flood Outlook."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ArusConfigEntry, ArusCoordinator, ArusData
from .entity import ArusEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class ArusBinarySensorDescription(BinarySensorEntityDescription):
    """Describe an ARUS binary sensor."""

    is_on_fn: Callable[[ArusData], bool | None]


BINARY_SENSORS: tuple[ArusBinarySensorDescription, ...] = (
    ArusBinarySensorDescription(
        key="flood_alert",
        translation_key="flood_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        is_on_fn=lambda d: (
            None
            if d.point_sample is None
            else d.point_sample.risk_level in ("moderate", "high", "danger")
        ),
    ),
    ArusBinarySensorDescription(
        key="weather_warning_active",
        translation_key="weather_warning_active",
        device_class=BinarySensorDeviceClass.SAFETY,
        is_on_fn=lambda d: len(d.warnings) > 0,
    ),
    ArusBinarySensorDescription(
        key="river_alert",
        translation_key="river_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        is_on_fn=lambda d: (
            d.water_levels.stations[0].status.lower() in ("alert", "warning", "danger")
            if d.water_levels and d.water_levels.stations
            else None
        ),
    ),
    ArusBinarySensorDescription(
        key="flash_flood_warning_active",
        translation_key="flash_flood_warning_active",
        device_class=BinarySensorDeviceClass.PROBLEM,
        is_on_fn=lambda d: (d.alerts.now_warnings > 0) if d.alerts else None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ARUS binary sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(ArusBinarySensor(coordinator, entry, desc) for desc in BINARY_SENSORS)


class ArusBinarySensor(ArusEntity, BinarySensorEntity):
    """Representation of an ARUS binary sensor."""

    entity_description: ArusBinarySensorDescription

    def __init__(
        self,
        coordinator: ArusCoordinator,
        entry: ArusConfigEntry,
        description: ArusBinarySensorDescription,
    ) -> None:
        """Initialize an ARUS binary sensor."""
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.is_on_fn(self.coordinator.data)
