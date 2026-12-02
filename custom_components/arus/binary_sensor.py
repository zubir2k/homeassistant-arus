"""Binary sensor platform for ARUS Flood Outlook."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ArusCoordinator, ArusData


@dataclass(frozen=True, kw_only=True)
class ArusBinarySensorDescription(BinarySensorEntityDescription):
    """Describe an ARUS binary sensor."""

    is_on_fn: Callable[[ArusData], bool]


BINARY_SENSORS: tuple[ArusBinarySensorDescription, ...] = (
    ArusBinarySensorDescription(
        key="flood_alert",
        translation_key="flood_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        is_on_fn=lambda d: (
            d.point_sample is not None
            and d.point_sample.risk_level in ("moderate", "high", "danger")
        ),
    ),
    ArusBinarySensorDescription(
        key="weather_warning_active",
        translation_key="weather_warning_active",
        device_class=BinarySensorDeviceClass.SAFETY,
        is_on_fn=lambda d: len(d.warnings) > 0,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ARUS binary sensors from a config entry."""
    coordinator: ArusCoordinator = entry.runtime_data
    async_add_entities(ArusBinarySensor(coordinator, entry, desc) for desc in BINARY_SENSORS)


class ArusBinarySensor(CoordinatorEntity[ArusCoordinator], BinarySensorEntity):
    """Representation of an ARUS binary sensor."""

    entity_description: ArusBinarySensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ArusCoordinator,
        entry: ConfigEntry,
        description: ArusBinarySensorDescription,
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
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.is_on_fn(self.coordinator.data)
