"""Data update coordinator for Enphase Envoy."""
from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EnvoyApi, EnvoyApiError
from .const import (
    CONF_BATTERY_INSTALLED, CONF_HOST, CONF_PASSWORD, CONF_SCAN_INTERVAL,
    CONF_USERNAME, CONF_USE_HTTPS, CONF_VERIFY_SSL, DEFAULT_SCAN_INTERVAL, DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


# pylint: disable=too-few-public-methods
class EnvoyCoordinator(DataUpdateCoordinator[dict]):
    """Coordinate telemetry updates."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        settings = {**entry.data, **entry.options}
        self.api = EnvoyApi(
            async_get_clientsession(hass), settings[CONF_HOST],
            settings.get(CONF_USERNAME, ""), settings.get(CONF_PASSWORD, ""),
            settings.get(CONF_USE_HTTPS, False), settings.get(CONF_VERIFY_SSL, False),
            settings.get(CONF_BATTERY_INSTALLED, False),
        )
        self.api.info = {
            "serial": entry.data["serial"], "firmware": entry.data["firmware"],
            "software": entry.data["software"],
        }
        self.api.scheme = entry.data.get("scheme", self.api.preferred_scheme)
        self.info = dict(self.api.info)
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry,
            update_interval=timedelta(
                seconds=settings.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )

    async def _async_update_data(self) -> dict:
        """Fetch current Envoy telemetry."""
        try:
            return await self.api.async_get_data()
        except EnvoyApiError as err:
            raise UpdateFailed(str(err)) from err
