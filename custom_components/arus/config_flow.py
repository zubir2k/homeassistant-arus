"""Config flow for ARUS Flood Outlook."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlparse

from arus import ArusClient, ArusConnectionError, ArusError
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    LocationSelector,
    TextSelector,
)

from .const import (
    CONF_BASE_URL,
    CONF_ENABLE_ARUS,
    DEFAULT_BASE_URL,
    DEFAULT_ENABLE_ARUS,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


def _is_valid_base_url(url: str) -> bool:
    """Return True if url uses http or https with a valid host."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


class ArusConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ARUS Flood Outlook."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial configuration step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            loc = user_input.get("location") or {}
            lat = float(loc.get(CONF_LATITUDE, self.hass.config.latitude))
            lon = float(loc.get(CONF_LONGITUDE, self.hass.config.longitude))
            enable_arus = bool(user_input.get(CONF_ENABLE_ARUS, DEFAULT_ENABLE_ARUS))
            base_url = str(user_input.get(CONF_BASE_URL, DEFAULT_BASE_URL)).strip().rstrip("/")
            name = str(user_input.get(CONF_NAME) or "ARUS Flood Outlook").strip()

            if not _is_valid_base_url(base_url):
                errors[CONF_BASE_URL] = "invalid_url"
            else:
                session = async_get_clientsession(self.hass)
                client = ArusClient(session=session, base_url=base_url)
                try:
                    await client.get_shelters(lat=lat, lon=lon)
                    if enable_arus:
                        await client.get_context(lat=lat, lon=lon)
                except ArusConnectionError:
                    errors["base"] = "cannot_connect"
                except ArusError:
                    errors["base"] = "unknown"
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Unexpected error during ARUS setup")
                    errors["base"] = "unknown"
                else:
                    await self.async_set_unique_id(f"{lat:.3f}_{lon:.3f}")
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=name,
                        data={
                            CONF_NAME: name,
                            CONF_LATITUDE: lat,
                            CONF_LONGITUDE: lon,
                            CONF_ENABLE_ARUS: enable_arus,
                            CONF_BASE_URL: base_url,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Optional(CONF_NAME, default="ARUS Flood Outlook"): TextSelector(),
                vol.Required(
                    "location",
                    default={
                        CONF_LATITUDE: self.hass.config.latitude,
                        CONF_LONGITUDE: self.hass.config.longitude,
                    },
                ): LocationSelector(),
                vol.Optional(CONF_ENABLE_ARUS, default=DEFAULT_ENABLE_ARUS): BooleanSelector(),
                vol.Optional(CONF_BASE_URL, default=DEFAULT_BASE_URL): TextSelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return ArusOptionsFlow()


class ArusOptionsFlow(OptionsFlow):
    """Handle options for ARUS Flood Outlook."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the integration options."""
        errors: dict[str, str] = {}
        opts = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            enable_arus = bool(user_input.get(CONF_ENABLE_ARUS, DEFAULT_ENABLE_ARUS))
            base_url = str(user_input.get(CONF_BASE_URL, DEFAULT_BASE_URL)).strip().rstrip("/")
            if not _is_valid_base_url(base_url):
                errors[CONF_BASE_URL] = "invalid_url"
            else:
                if enable_arus:
                    lat = float(opts.get(CONF_LATITUDE, self.hass.config.latitude))
                    lon = float(opts.get(CONF_LONGITUDE, self.hass.config.longitude))
                    session = async_get_clientsession(self.hass)
                    client = ArusClient(session=session, base_url=base_url)
                    try:
                        await client.get_context(lat=lat, lon=lon)
                    except ArusConnectionError:
                        errors["base"] = "cannot_connect"
                    except ArusError:
                        errors["base"] = "unknown"
                    except Exception:  # noqa: BLE001
                        _LOGGER.exception("Unexpected error validating ARUS options")
                        errors["base"] = "unknown"

                if not errors:
                    return self.async_create_entry(
                        title="",
                        data={
                            CONF_ENABLE_ARUS: enable_arus,
                            CONF_BASE_URL: base_url,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_ENABLE_ARUS,
                    default=opts.get(CONF_ENABLE_ARUS, DEFAULT_ENABLE_ARUS),
                ): BooleanSelector(),
                vol.Optional(
                    CONF_BASE_URL,
                    default=opts.get(CONF_BASE_URL, DEFAULT_BASE_URL),
                ): TextSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
