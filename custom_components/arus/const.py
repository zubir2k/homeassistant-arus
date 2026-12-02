"""Constants for the ARUS Flood Outlook integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "arus"
VERSION = "0.1.1"

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

CONF_BASE_URL = "base_url"
CONF_ENABLE_ARUS = "enable_arus"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_BASE_URL = "https://arus.mata.ngo"
DEFAULT_ENABLE_ARUS = True
DEFAULT_SCAN_INTERVAL_MIN = 30
MIN_SCAN_INTERVAL_MIN = 15
MAX_SCAN_INTERVAL_MIN = 180

ATTR_BASIN_ID = "basin_id"
ATTR_CYCLE_ISO = "cycle_iso"
ATTR_NEAREST_PPS = "nearest_pps"
ATTR_WARNINGS = "warnings"
