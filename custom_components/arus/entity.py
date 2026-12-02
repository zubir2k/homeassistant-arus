"""Shared base entity for ARUS Flood Outlook."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEFAULT_BASE_URL, DOMAIN
from .coordinator import ArusConfigEntry, ArusCoordinator


class ArusEntity(CoordinatorEntity[ArusCoordinator]):
    """Base entity for ARUS Flood Outlook."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ArusCoordinator,
        entry: ArusConfigEntry,
        key: str,
    ) -> None:
        """Initialize the base ARUS entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="ARUS · JKM · METMalaysia",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=DEFAULT_BASE_URL,
        )
