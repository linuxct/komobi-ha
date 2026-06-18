from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KomobiCoordinator
from .sensor import _device_info


@dataclass(frozen=True)
class KomobiBinarySensorDescription(BinarySensorEntityDescription):
    data_key: str = ""


BINARY_SENSORS: tuple[KomobiBinarySensorDescription, ...] = (
    KomobiBinarySensorDescription(
        key="parked",
        name="Parked",
        data_key="parked",
        icon="mdi:motorbike",
    ),
    KomobiBinarySensorDescription(
        key="alarm_armed",
        name="Alarm Armed",
        data_key="alarm_armed",
        icon="mdi:shield-lock",
    ),
    KomobiBinarySensorDescription(
        key="alarm_fired",
        name="Alarm Fired",
        data_key="alarm_fired",
        device_class=BinarySensorDeviceClass.TAMPER,
        icon="mdi:alarm-light",
    ),
    KomobiBinarySensorDescription(
        key="connectivity_active",
        name="Connectivity Active",
        data_key="connectivity_active",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        icon="mdi:sim",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: KomobiCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        KomobiBinarySensor(coordinator, description, entry.entry_id)
        for description in BINARY_SENSORS
    )


class KomobiBinarySensor(CoordinatorEntity[KomobiCoordinator], BinarySensorEntity):
    entity_description: KomobiBinarySensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: KomobiCoordinator,
        description: KomobiBinarySensorDescription,
        entry_id: str,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry_id}_{description.key}"
        self._attr_device_info = _device_info(coordinator)

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data
        if data is None:
            return None
        value = data.get(self.entity_description.data_key)
        if value is None:
            return None
        return bool(value)
