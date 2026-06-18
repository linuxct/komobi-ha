from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricPotential,
    UnitOfLength,
    UnitOfSpeed,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KomobiCoordinator


@dataclass(frozen=True)
class KomobiSensorDescription(SensorEntityDescription):
    data_key: str = ""
    sub_key: str | None = None


SENSORS: tuple[KomobiSensorDescription, ...] = (
    KomobiSensorDescription(
        key="speed",
        name="Speed",
        data_key="speed_kmh",
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        device_class=SensorDeviceClass.SPEED,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    KomobiSensorDescription(
        key="battery_internal",
        name="Battery (internal)",
        data_key="battery_internal_pct",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    KomobiSensorDescription(
        key="battery_external",
        name="Battery (vehicle)",
        data_key="battery_external_v",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    KomobiSensorDescription(
        key="odometer",
        name="Odometer",
        data_key="odometer_km",
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    KomobiSensorDescription(
        key="last_communication",
        name="Last Communication",
        data_key="last_communication",
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    KomobiSensorDescription(
        key="connectivity_expiry",
        name="Connectivity Expiry",
        data_key="connectivity_expiry",
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    KomobiSensorDescription(
        key="latitude",
        name="Latitude",
        data_key="latitude",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:map-marker",
    ),
    KomobiSensorDescription(
        key="longitude",
        name="Longitude",
        data_key="longitude",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:map-marker",
    ),
    KomobiSensorDescription(
        key="gps_accuracy",
        name="GPS Accuracy",
        data_key="gps_accuracy",
        native_unit_of_measurement=UnitOfLength.METERS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:crosshairs-gps",
    ),
    KomobiSensorDescription(
        key="route_distance",
        name="Last Route Distance",
        data_key="route",
        sub_key="distance_km",
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    KomobiSensorDescription(
        key="route_avg_speed",
        name="Last Route Avg Speed",
        data_key="route",
        sub_key="avg_speed_kmh",
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        device_class=SensorDeviceClass.SPEED,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    KomobiSensorDescription(
        key="route_max_speed",
        name="Last Route Max Speed",
        data_key="route",
        sub_key="max_speed_kmh",
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        device_class=SensorDeviceClass.SPEED,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    KomobiSensorDescription(
        key="route_duration",
        name="Last Route Duration",
        data_key="route",
        sub_key="duration_s",
        native_unit_of_measurement=UnitOfTime.SECONDS,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    KomobiSensorDescription(
        key="route_score",
        name="Last Route Driving Score",
        data_key="route",
        sub_key="driving_score",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:star-circle",
    ),
    KomobiSensorDescription(
        key="route_max_lean",
        name="Last Route Max Lean Angle",
        data_key="route",
        sub_key="max_lean_angle",
        native_unit_of_measurement="°",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:rotate-3d-variant",
    ),
    KomobiSensorDescription(
        key="route_name",
        name="Last Route Name",
        data_key="route",
        sub_key="route_name",
        icon="mdi:map-marker-path",
    ),
    KomobiSensorDescription(
        key="route_date_init",
        name="Last Route Start",
        data_key="route",
        sub_key="date_init",
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    KomobiSensorDescription(
        key="route_date_end",
        name="Last Route End",
        data_key="route",
        sub_key="date_end",
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: KomobiCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        KomobiSensor(coordinator, description, entry.entry_id)
        for description in SENSORS
    )


class KomobiSensor(CoordinatorEntity[KomobiCoordinator], SensorEntity):
    entity_description: KomobiSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: KomobiCoordinator,
        description: KomobiSensorDescription,
        entry_id: str,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry_id}_{description.key}"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self) -> Any:
        data = self.coordinator.data
        if data is None:
            return None
        value = data.get(self.entity_description.data_key)
        if self.entity_description.sub_key is not None:
            if isinstance(value, dict):
                value = value.get(self.entity_description.sub_key)
            else:
                return None
        return value


def _device_info(coordinator: KomobiCoordinator) -> DeviceInfo:
    data = coordinator.data or {}
    return DeviceInfo(
        identifiers={(DOMAIN, data.get("vehicle_id", "komobi"))},
        name=f"{data.get('brand', 'Komobi')} {data.get('model', 'Moto')}".strip(),
        manufacturer=data.get("brand", "Komobi"),
        model=data.get("model"),
        serial_number=data.get("plate"),
    )
