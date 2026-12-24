"""Config and options flows for Enphase Envoy."""
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EnvoyApi, EnvoyApiError, EnvoyAuthenticationError
from .const import (
    CONF_BATTERY_INSTALLED, CONF_HOST, CONF_PASSWORD, CONF_SCAN_INTERVAL,
    CONF_USERNAME, CONF_USE_HTTPS, CONF_VERIFY_SSL, DEFAULT_HOST,
    DEFAULT_SCAN_INTERVAL, DOMAIN, MAX_SCAN_INTERVAL, MIN_SCAN_INTERVAL,
)


class EnphaseEnvoyConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Enphase Envoy."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Configure an Envoy."""
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                api = EnvoyApi(
                    async_get_clientsession(self.hass), host,
                    user_input.get(CONF_USERNAME, ""), user_input.get(CONF_PASSWORD, ""),
                    user_input[CONF_USE_HTTPS], user_input[CONF_VERIFY_SSL],
                    user_input[CONF_BATTERY_INSTALLED],
                )
                info = await api.async_get_info()
                await api.async_authenticate()
                await self.async_set_unique_id(info["serial"])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Enphase Envoy Local {info['serial']}",
                    data={
                        **user_input, CONF_HOST: host, "serial": info["serial"],
                        "firmware": info["firmware"], "software": info["software"],
                        "scheme": api.scheme,
                    },
                )
            except EnvoyAuthenticationError:
                errors["base"] = "invalid_auth"
            except (EnvoyApiError, ValueError):
                errors["base"] = "cannot_connect"

        schema = vol.Schema({
            vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
            vol.Optional(CONF_USERNAME, default=""): str,
            vol.Optional(CONF_PASSWORD, default=""): str,
            vol.Optional(CONF_USE_HTTPS, default=False): bool,
            vol.Optional(CONF_VERIFY_SSL, default=False): bool,
            vol.Optional(CONF_BATTERY_INSTALLED, default=False): bool,
            vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL):
                vol.All(int, vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Return the options flow."""
        return EnphaseEnvoyOptionsFlow(config_entry)


# pylint: disable=too-few-public-methods
class EnphaseEnvoyOptionsFlow(config_entries.OptionsFlow):
    """Manage polling and battery options."""

    def __init__(self, config_entry):
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        """Update integration options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        current = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema({
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): vol.All(int, vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)),
            vol.Required(
                CONF_BATTERY_INSTALLED,
                default=current.get(CONF_BATTERY_INSTALLED, False),
            ): bool,
        })
        return self.async_show_form(step_id="init", data_schema=schema)
