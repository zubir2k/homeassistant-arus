"""Constants for the ARUS Flood Outlook integration."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "arus"
VERSION = "0.1.3"

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

CONF_BASE_URL = "base_url"
CONF_ENABLE_ARUS = "enable_arus"

DEFAULT_BASE_URL = "https://arus.mata.ngo"
DEFAULT_ENABLE_ARUS = True
UPDATE_INTERVAL = timedelta(minutes=30)

ATTR_BASIN_ID = "basin_id"
ATTR_CYCLE_ISO = "cycle_iso"
ATTR_NEAREST_PPS = "nearest_pps"
ATTR_WARNINGS = "warnings"
