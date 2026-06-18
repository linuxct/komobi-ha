from __future__ import annotations

import base64
import json
import logging
from datetime import datetime, timedelta, timezone

import requests
from pycognito import Cognito

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    API_KEY,
    BASE_URL,
    CLIENT_ID,
    DOMAIN,
    POOL_ID,
    REGION,
    UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


def _unix_to_dt(ts) -> datetime | None:
    if ts is None:
        return None
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc)
    except (ValueError, OSError):
        return None



class KomobiCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, email: str, password: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=UPDATE_INTERVAL),
        )
        self._email = email
        self._password = password
        self._id_token: str | None = None
        self._user_fleet_id: str | None = None
        self._vehicle_id: str | None = None
        self._cached_route_id: int | str | None = None
        self._cached_lean_angle: float | None = None

    def _authenticate(self) -> None:
        user = Cognito(
            user_pool_id=POOL_ID,
            client_id=CLIENT_ID,
            user_pool_region=REGION,
            username=self._email,
        )
        user.authenticate(password=self._password)
        self._id_token = user.id_token

    def _headers(self) -> dict:
        return {
            "Authorization": self._id_token,
            "x-api-key": API_KEY,
            "Content-Type": "application/json",
        }

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        url = BASE_URL + path
        r = requests.get(url, headers=self._headers(), params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def _decode_jwt_email(self) -> str:
        payload = self._id_token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        return claims.get("email") or claims.get("cognito:username", "")

    def _resolve_fleet_id(self) -> None:
        email = self._decode_jwt_email()
        resp = self._get("v1/users", params={"userId": email})
        user_obj = resp[0] if isinstance(resp, list) else resp
        self._user_fleet_id = (
            user_obj.get("userFleetId")
            or user_obj.get("fleetId")
            or user_obj.get("id")
        )

    @staticmethod
    def _val(x):
        return x.get("value") if isinstance(x, dict) else x

    def _fetch_last_route_stats(self, vehicle_id: str) -> dict:
        try:
            routes_resp = self._get(
                "v2/vehicles/routes",
                params={"vehicleId": vehicle_id, "aggregationLimitTo": "5"},
            )
            items = routes_resp.get("items", []) if isinstance(routes_resp, dict) else []
            if not items:
                return {}

            # Pick the route that ended most recently.
            last_route = max(items, key=lambda r: r.get("dateEnd", 0))
            stats = last_route.get("routeStats", {})
            gps_stats = stats.get("gps", {})
            route_id = last_route.get("routeId")

            result = {
                "route_id": route_id,
                "route_name": last_route.get("routeName"),
                "date_init": _unix_to_dt(last_route.get("dateInit")),
                "date_end": _unix_to_dt(last_route.get("dateEnd")),
                "distance_km": self._val(gps_stats.get("distance")),
                "avg_speed_kmh": self._val(gps_stats.get("speed", {}).get("average")),
                "max_speed_kmh": self._val(gps_stats.get("speed", {}).get("max")),
                "duration_s": self._val(stats.get("useTime")),
                "driving_score": last_route.get("drivingScore"),
                "max_lean_angle": self._cached_lean_angle if route_id == self._cached_route_id else None,
            }

            # Only download the 5MB S3 telemetry when the route ID changes.
            if route_id and route_id != self._cached_route_id:
                try:
                    s3_resp = self._get(
                        f"v2/vehicles/{vehicle_id}/routes/{route_id}/detail/s3"
                    )
                    s3_url = s3_resp.get("urlS3Json") if isinstance(s3_resp, dict) else None
                    if s3_url:
                        r = requests.get(s3_url, timeout=60)
                        if r.status_code == 200:
                            telemetry = r.json()
                            route_data = telemetry.get(
                                "routeData", telemetry if isinstance(telemetry, list) else []
                            )
                            rolls = []
                            for pt in route_data:
                                raw_imu = pt.get("telemetry", {}).get("imu")
                                imu = (
                                    raw_imu[0]
                                    if isinstance(raw_imu, list) and raw_imu
                                    else raw_imu if isinstance(raw_imu, dict)
                                    else {}
                                )
                                roll = self._val(imu.get("roll")) if imu else None
                                if roll is not None:
                                    rolls.append(abs(roll))
                            lean = round(max(rolls), 1) if rolls else None
                            self._cached_route_id = route_id
                            self._cached_lean_angle = lean
                            result["max_lean_angle"] = lean
                            _LOGGER.debug("Fetched telemetry for new route %s, max lean=%.1f°", route_id, lean or 0)
                except Exception as err:
                    _LOGGER.debug("Could not fetch route telemetry: %s", err)

            return result
        except Exception as err:
            _LOGGER.debug("Could not fetch route stats: %s", err)
            return {}

    async def _async_update_data(self) -> dict:
        try:
            return await self.hass.async_add_executor_job(self._fetch_all)
        except Exception as err:
            raise UpdateFailed(f"Komobi update failed: {err}") from err

    def _fetch_all(self) -> dict:
        if not self._id_token:
            self._authenticate()
            self._resolve_fleet_id()

        try:
            vehicles_resp = self._get(
                "v1/vehicles",
                params={"userFleetId": self._user_fleet_id, "expandedInfo": "true"},
            )
        except requests.HTTPError as err:
            if err.response is not None and err.response.status_code in (401, 403):
                _LOGGER.debug("Token expired, re-authenticating")
                self._authenticate()
                vehicles_resp = self._get(
                    "v1/vehicles",
                    params={"userFleetId": self._user_fleet_id, "expandedInfo": "true"},
                )
            else:
                raise

        vehicles = (
            vehicles_resp
            if isinstance(vehicles_resp, list)
            else vehicles_resp.get("items", [])
        )
        if not vehicles:
            raise UpdateFailed("No vehicles returned by API")

        vehicle = vehicles[0]
        vehicle_id = vehicle.get("vehicleId") or vehicle.get("id")
        self._vehicle_id = vehicle_id

        device = vehicle.get("device", {})
        status = device.get("status", {})
        last_loc = status.get("lastLocation", {})
        gps = last_loc.get("gps", {})
        loc = gps.get("location", {})
        battery = status.get("battery", {})

        alarms = device.get("alarms", {})
        alarm_config = alarms.get("config", {})
        alarm_status = alarms.get("status", {})

        services = device.get("services", {})
        connectivity = services.get("connectivity", {})

        route_stats = self._fetch_last_route_stats(vehicle_id) if vehicle_id else {}

        return {
            "vehicle_id": vehicle_id,
            "device_id": device.get("deviceId") or device.get("id"),
            "brand": vehicle.get("brand"),
            "model": vehicle.get("model"),
            "plate": vehicle.get("registrationNumber"),
            "latitude": loc.get("latitude"),
            "longitude": loc.get("longitude"),
            "speed_kmh": self._val(gps.get("speed")),
            "gps_accuracy": self._val(gps.get("accuracy")),
            "battery_internal_pct": self._val(battery.get("internal")),
            "battery_external_v": self._val(battery.get("external")),
            "parked": status.get("parked"),
            "last_communication": _unix_to_dt(status.get("lastComunication", {}).get("timestamp")),
            "odometer_km": vehicle.get("currentKm"),
            "alarm_armed": (
                status.get("operationMode") == "PARKED"
                and alarm_config.get("enabled") is True
            ),
            "alarm_fired": alarm_status.get("isFired"),
            "connectivity_active": connectivity.get("isActive"),
            "connectivity_expiry": _unix_to_dt(connectivity.get("endDateTimestamp")),
            "route": route_stats,
        }
