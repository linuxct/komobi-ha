from __future__ import annotations

from homeassistant.components.device_tracker import TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KomobiCoordinator
from .sensor import _device_info


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: KomobiCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([KomobiTracker(coordinator, entry.entry_id)])


class KomobiTracker(CoordinatorEntity[KomobiCoordinator], TrackerEntity):
    _attr_has_entity_name = True
    _attr_name = "Location"
    _attr_icon = "mdi:motorbike"

    def __init__(self, coordinator: KomobiCoordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_tracker"
        self._attr_device_info = _device_info(coordinator)

    @property
    def latitude(self) -> float | None:
        data = self.coordinator.data
        return data.get("latitude") if data else None

    @property
    def longitude(self) -> float | None:
        data = self.coordinator.data
        return data.get("longitude") if data else None

    @property
    def source_type(self) -> str:
        return "gps"

    @property
    def extra_state_attributes(self) -> dict:
        data = self.coordinator.data or {}
        return {
            "gps_accuracy": data.get("gps_accuracy"),
            "speed_kmh": data.get("speed_kmh"),
            "vehicle_id": data.get("vehicle_id"),
            "plate": data.get("plate"),
        }
