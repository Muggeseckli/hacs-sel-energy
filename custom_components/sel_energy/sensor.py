from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SELDataUpdateCoordinator


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: SELDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        SELAutarchySensor(coordinator, entry),
        SELElectricityGridSensor(coordinator, entry),
        SELElectricitySolarSensor(coordinator, entry),
        SELElectricityTotalSensor(coordinator, entry),
        SELHeatSensor(coordinator, entry),
        SELWaterSensor(coordinator, entry),
    ])


class SELBaseSensor(CoordinatorEntity, SensorEntity):
    def __init__(self, coordinator: SELDataUpdateCoordinator, entry, key: str, name: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_name = name
        self._attr_unique_id = f"sel_{entry.entry_id}_{key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "SEL Energy",
            "manufacturer": "Smart Energy Link",
            "model": "Energy Community",
            "entry_type": "service",
        }

    @property
    def native_value(self):
        if self.coordinator.data is None:
            return None
        val = self.coordinator.data.get(self._key)
        if val is None:
            return None
        return round(val, 4)


class SELAutarchySensor(SELBaseSensor):
    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "autarchy", "SEL Autarchy")
        self._attr_native_unit_of_measurement = "%"
        self._attr_device_class = SensorDeviceClass.POWER_FACTOR
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_icon = "mdi:solar-power"

    @property
    def native_value(self):
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get("autarchy")


class SELElectricityGridSensor(SELBaseSensor):
    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "electricity_grid_wh", "SEL Grid Electricity Today")
        self._attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
        self._attr_device_class = SensorDeviceClass.ENERGY
        self._attr_state_class = SensorStateClass.TOTAL
        self._attr_icon = "mdi:transmission-tower"

    @property
    def last_reset(self):
        if self.coordinator.data is None:
            return None
        midnight_str = self.coordinator.data.get("midnight")
        if midnight_str:
            return datetime.fromisoformat(midnight_str)
        return None


class SELElectricitySolarSensor(SELBaseSensor):
    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "electricity_solar_wh", "SEL Solar Electricity Today")
        self._attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
        self._attr_device_class = SensorDeviceClass.ENERGY
        self._attr_state_class = SensorStateClass.TOTAL
        self._attr_icon = "mdi:solar-panel"

    @property
    def last_reset(self):
        if self.coordinator.data is None:
            return None
        midnight_str = self.coordinator.data.get("midnight")
        if midnight_str:
            return datetime.fromisoformat(midnight_str)
        return None


class SELElectricityTotalSensor(SELBaseSensor):
    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "electricity_total_wh", "SEL Total Electricity Today")
        self._attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
        self._attr_device_class = SensorDeviceClass.ENERGY
        self._attr_state_class = SensorStateClass.TOTAL
        self._attr_icon = "mdi:lightning-bolt"

    @property
    def last_reset(self):
        if self.coordinator.data is None:
            return None
        midnight_str = self.coordinator.data.get("midnight")
        if midnight_str:
            return datetime.fromisoformat(midnight_str)
        return None


class SELHeatSensor(SELBaseSensor):
    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "heat_wh", "SEL Heat Today")
        self._attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
        self._attr_device_class = SensorDeviceClass.ENERGY
        self._attr_state_class = SensorStateClass.TOTAL
        self._attr_icon = "mdi:radiator"

    @property
    def last_reset(self):
        if self.coordinator.data is None:
            return None
        midnight_str = self.coordinator.data.get("midnight")
        if midnight_str:
            return datetime.fromisoformat(midnight_str)
        return None


class SELWaterSensor(SELBaseSensor):
    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "water_m3", "SEL Water Today")
        self._attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_state_class = SensorStateClass.TOTAL
        self._attr_icon = "mdi:water"

    @property
    def last_reset(self):
        if self.coordinator.data is None:
            return None
        midnight_str = self.coordinator.data.get("midnight")
        if midnight_str:
            return datetime.fromisoformat(midnight_str)
        return None
