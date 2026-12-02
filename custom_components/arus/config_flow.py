"""Config flow for ARUS Flood Outlook."""

from __future__ import annotations

from typing import Any

from arus import ArusClient, ArusConnectionError, ArusError
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    LocationSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)

from .const import (
    CONF_BASE_URL,
    CONF_ENABLE_ARUS,
    CONF_SCAN_INTERVAL,
    DEFAULT_BASE_URL,
    DEFAULT_ENABLE_ARUS,
    DEFAULT_SCAN_INTERVAL_MIN,
    DOMAIN,
    MAX_SCAN_INTERVAL_MIN,
    MIN_SCAN_INTERVAL_MIN,
)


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
            scan_interval = int(user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN))
            name = str(user_input.get(CONF_NAME) or "ARUS Flood Outlook").strip()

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
                        CONF_SCAN_INTERVAL: scan_interval,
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
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL_MIN
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL_MIN,
                        max=MAX_SCAN_INTERVAL_MIN,
                        step=5,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="min",
                    )
                ),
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
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        opts = {**self.config_entry.data, **self.config_entry.options}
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
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL_MIN,
                        max=MAX_SCAN_INTERVAL_MIN,
                        step=5,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="min",
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
