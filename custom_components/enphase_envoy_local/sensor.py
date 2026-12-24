"""Dynamic numeric sensors for Enphase Envoy telemetry."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfElectricCurrent, UnitOfElectricFrequency, UnitOfElectricPotential,
    UnitOfEnergy, UnitOfPower,
)
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import EnvoyCoordinator
from .helpers import flatten_numeric, humanize_path


def _metadata(path):
    """Map known Envoy fields to Home Assistant measurement metadata."""
    key = path.rsplit(".", 1)[-1].lower()
    if (
        key in {"activepower", "instantaneousdemand", "agg_p_mw"}
        or key.endswith("_watts")
    ):
        return SensorDeviceClass.POWER, UnitOfPower.WATT, SensorStateClass.MEASUREMENT
    if key in {"actenergydlvd", "actenergyrcvd"}:
        return SensorDeviceClass.ENERGY, UnitOfEnergy.WATT_HOUR, SensorStateClass.TOTAL_INCREASING
    if "voltage" in key:
        return (
            SensorDeviceClass.VOLTAGE,
            UnitOfElectricPotential.VOLT,
            SensorStateClass.MEASUREMENT,
        )
    if "current" in key:
        return (
            SensorDeviceClass.CURRENT,
            UnitOfElectricCurrent.AMPERE,
            SensorStateClass.MEASUREMENT,
        )
    if "freq" in key:
        return (
            SensorDeviceClass.FREQUENCY,
            UnitOfElectricFrequency.HERTZ,
            SensorStateClass.MEASUREMENT,
        )
    return None, None, None


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up telemetry sensors."""
    coordinator: EnvoyCoordinator = hass.data[DOMAIN][entry.entry_id]
    known = {}
    _add_new_entities(coordinator, entry, known, async_add_entities)
    entry.async_on_unload(
        coordinator.async_add_listener(
            lambda: _add_new_entities(coordinator, entry, known, async_add_entities)
        )
    )


@callback
def _add_new_entities(coordinator, entry, known, async_add_entities):
    """Create sensors for newly discovered numeric paths."""
    new_entities = []
    for path in flatten_numeric(coordinator.data or {}):
        if path not in known:
            entity = EnvoyTelemetrySensor(coordinator, entry, path)
            known[path] = entity
            new_entities.append(entity)
    if new_entities:
        async_add_entities(new_entities)


class EnvoyTelemetrySensor(CoordinatorEntity[EnvoyCoordinator], SensorEntity):
    """A sensor representing one numeric JSON leaf."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, path):
        super().__init__(coordinator)
        self.path = path
        serial = entry.data["serial"]
        self._attr_unique_id = f"{serial}_{path}".lower().replace(".", "_")
        self._attr_name = humanize_path(path)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)}, name=f"Enphase Envoy {serial}",
            manufacturer=MANUFACTURER, model=f"Envoy firmware {entry.data['firmware']}",
            serial_number=serial, sw_version=entry.data["software"],
        )
        device_class, unit, state_class = _metadata(path)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class

    @property
    def native_value(self):
        """Return the latest value."""
        value = flatten_numeric(self.coordinator.data or {}).get(self.path)
        if value is not None and self.path.rsplit(".", 1)[-1].lower() == "agg_p_mw":
            return value / 1000
        return value

    @property
    def extra_state_attributes(self):
        """Return the original JSON path."""
        return {"source_path": self.path}
