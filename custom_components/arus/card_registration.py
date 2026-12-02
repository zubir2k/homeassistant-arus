"""Serve and register the bundled ARUS Flood Outlook Lovelace card."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CARD_FILENAME = "arus-card.js"
CARD_URL_BASE = "/arus"
CARD_URL = f"{CARD_URL_BASE}/{CARD_FILENAME}"
CACHE_HEADERS = True

_REGISTERED_KEY = f"{DOMAIN}_card_registered"
_LOVELACE_KEY = "lovelace"


def _lovelace_resources(hass: HomeAssistant) -> tuple[str | None, Any]:
    """Return (resource_mode, resource_collection), or (None, None) if unavailable."""
    data = hass.data.get(_LOVELACE_KEY)
    if data is None:
        return None, None
    if isinstance(data, dict):
        return data.get("mode"), data.get("resources")
    mode = getattr(data, "resource_mode", None) or getattr(data, "mode", None)
    return mode, getattr(data, "resources", None)


async def _async_ensure_loaded(resources: Any) -> bool:
    if getattr(resources, "loaded", True):
        return True
    try:
        await resources.async_get_info()
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Could not load Lovelace resources", exc_info=True)
    return bool(getattr(resources, "loaded", False))


def _our_resources(resources: Any) -> list[dict[str, Any]]:
    return [
        item
        for item in (resources.async_items() or [])
        if str(item.get("url", "")).split("?", 1)[0] == CARD_URL
    ]


def _file_digest(path: Path) -> str | None:
    """Return short SHA-256 digest of file if it exists, otherwise None."""
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()[:8]


async def async_register_card(hass: HomeAssistant) -> None:
    """Serve the card and register it with Lovelace once per Home Assistant start."""
    if hass.data.get(_REGISTERED_KEY):
        return
    if getattr(hass, "http", None) is None:
        return
    hass.data[_REGISTERED_KEY] = True

    card_path = Path(__file__).parent / "frontend" / CARD_FILENAME
    digest = await hass.async_add_executor_job(_file_digest, card_path)
    if digest is None:
        _LOGGER.warning("%s not found at %s", CARD_FILENAME, card_path)
        return

    await _async_register_static_path(hass, card_path.parent)

    integration = await async_get_integration(hass, DOMAIN)
    version = f"{integration.version or '0'}-{digest}"
    url = f"{CARD_URL}?v={version}"

    mode, resources = _lovelace_resources(hass)
    if mode == "storage" and resources is not None:
        try:
            if await _async_ensure_loaded(resources):
                await _async_sync_resource(resources, url)
                return
        except Exception:  # noqa: BLE001
            _LOGGER.warning(
                "Could not register %s as a Lovelace resource; injecting instead",
                CARD_FILENAME,
                exc_info=True,
            )

    try:
        from homeassistant.components.frontend import add_extra_js_url

        add_extra_js_url(hass, url)
    except (ImportError, KeyError):
        _LOGGER.debug("Frontend not loaded; %s not injected", CARD_FILENAME)


async def async_unregister_card(hass: HomeAssistant) -> None:
    """Remove our Lovelace resource when the integration is removed."""
    mode, resources = _lovelace_resources(hass)
    if mode != "storage" or resources is None:
        return
    try:
        if not await _async_ensure_loaded(resources):
            return
        for item in _our_resources(resources):
            await resources.async_delete_item(item["id"])
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Could not remove the %s Lovelace resource", CARD_FILENAME, exc_info=True)


async def _async_register_static_path(hass: HomeAssistant, folder: Path) -> None:
    from homeassistant.components.http import StaticPathConfig

    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL_BASE, str(folder), CACHE_HEADERS)]
        )
    except RuntimeError:
        _LOGGER.debug("%s static path already registered", CARD_URL_BASE)


async def _async_sync_resource(resources: Any, url: str) -> None:
    existing = _our_resources(resources)
    if not existing:
        await resources.async_create_item({"res_type": "module", "url": url})
        return
    keep, duplicates = existing[0], existing[1:]
    if keep.get("url") != url or keep.get("type") != "module":
        await resources.async_update_item(keep["id"], {"res_type": "module", "url": url})
    for extra in duplicates:
        await resources.async_delete_item(extra["id"])
