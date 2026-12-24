"""Diagnostics for Enphase Envoy."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.redact import async_redact_data

from .const import CONF_PASSWORD, DOMAIN

TO_REDACT = {CONF_PASSWORD, "username", "token", "authorization"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    """Return diagnostics without credentials."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    return {
        "config_entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "device_info": coordinator.info,
        "telemetry": coordinator.data,
    }
