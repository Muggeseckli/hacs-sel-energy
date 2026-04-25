from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN, TARIFF_GRID_CHF_KWH, TARIFF_SOLAR_CHF_KWH
from .coordinator import SELDataUpdateCoordinator


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: SELDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        SELTariffNumber(coordinator, entry, "grid", "SEL Stromtarif Netz", TARIFF_GRID_CHF_KWH),
        SELTariffNumber(coordinator, entry, "solar", "SEL Stromtarif Solar", TARIFF_SOLAR_CHF_KWH),
    ])


class SELTariffNumber(NumberEntity, RestoreEntity):
    def __init__(self, coordinator: SELDataUpdateCoordinator, entry, key: str, name: str, default: float) -> None:
        self._coordinator = coordinator
        self._key = key
        self._attr_name = name
        self._attr_unique_id = f"sel_{entry.entry_id}_tariff_{key}"
        self._attr_native_min_value = 0.0
        self._attr_native_max_value = 2.0
        self._attr_native_step = 0.001
        self._attr_native_unit_of_measurement = "CHF/kWh"
        self._attr_mode = NumberMode.BOX
        self._attr_native_value = default
        self._attr_icon = "mdi:currency-chf"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "SEL Energy",
            "manufacturer": "Smart Energy Link",
            "model": "Eigenverbrauchsgemeinschaft",
            "entry_type": "service",
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        state = await self.async_get_last_state()
        if state and state.state not in ("unknown", "unavailable"):
            try:
                self._attr_native_value = float(state.state)
                self._push_to_coordinator()
            except ValueError:
                pass

    def _push_to_coordinator(self) -> None:
        if self._key == "grid":
            self._coordinator.tariff_grid = self._attr_native_value
        else:
            self._coordinator.tariff_solar = self._attr_native_value

    async def async_set_native_value(self, value: float) -> None:
        self._attr_native_value = value
        self._push_to_coordinator()
        self.async_write_ha_state()
