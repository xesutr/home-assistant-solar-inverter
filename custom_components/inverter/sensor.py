"""Support for Solar Inverter sensors."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import InverterDataUpdateCoordinator
from .const import DOMAIN, SENSOR_TYPES


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Solar Inverter sensors based on a config entry."""
    coordinator: InverterDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities = [
        InverterSensor(
            coordinator=coordinator,
            key=sensor_key,
            name=name,
            unit=unit,
            device_class=device_class,
            state_class=state_class,
            entry_id=entry.entry_id,
        )
        for sensor_key, (name, unit, device_class, state_class) in SENSOR_TYPES.items()
    ]

    async_add_entities(entities)


class InverterSensor(CoordinatorEntity[InverterDataUpdateCoordinator], SensorEntity):
    """Representation of a Solar Inverter Sensor."""

    def __init__(
        self,
        coordinator: InverterDataUpdateCoordinator,
        key: str,
        name: str,
        unit: str | None,
        device_class: str | None,
        state_class: str | None,
        entry_id: str,
    ) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator)
        self._key = key
        self._attr_name = f"Solar Inverter {name}"
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_native_unit_of_measurement = unit

        if device_class:
            self._attr_device_class = SensorDeviceClass(device_class)
        if state_class:
            self._attr_state_class = SensorStateClass(state_class)

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name="Solar Inverter",
            manufacturer="Generic PI30 Inverter",
            model="RS232 Protocol Device",
        )

    @property
    def native_value(self) -> float | int | str | None:
        """Return the state from the coordinator data."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get(self._key)
