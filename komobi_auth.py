#!/usr/bin/env python3
"""
Komobi Moto API tester.

Usage:
    python3 komobi_auth.py <email> <password>
"""

import sys
import json
import base64
import requests
from pycognito import Cognito

POOL_ID = "eu-west-1_dr8gful6U"
CLIENT_ID = "48kk70l6todsj5aodtdpm4duqs"
REGION = "eu-west-1"
BASE_URL = "https://cv5wftmvd8.execute-api.eu-west-1.amazonaws.com/dev/"
API_KEY = "iocmD1rasJ7Tzwq3TWcwK4SQLKHcu0Jj54iCf95M"


def authenticate(email: str, password: str) -> str:
    print(f"[*] Authenticating as {email} ...")
    user = Cognito(
        user_pool_id=POOL_ID,
        client_id=CLIENT_ID,
        user_pool_region=REGION,
        username=email,
    )
    user.authenticate(password=password)
    # The app sends the ID token (not access token), with no "Bearer " prefix.
    token = user.id_token
    print(f"[+] Got ID token (first 40 chars): {token[:40]}...")
    print(f"\n--- Export for curl ---")
    print(f'export KOMOBI_TOKEN="{token}"')
    print(f'export KOMOBI_BASE="{BASE_URL}"')
    print(f'export KOMOBI_APIKEY="{API_KEY}"')
    return token


def api_get(token: str, path: str, params: dict = None) -> dict:
    url = BASE_URL + path
    headers = {
        "Authorization": token,  # raw ID token, no "Bearer " prefix
        "x-api-key": API_KEY,
        "Content-Type": "application/json",
    }
    r = requests.get(url, headers=headers, params=params, timeout=30)
    print(f"\n[GET] {r.url}  -> HTTP {r.status_code}")
    try:
        return r.json()
    except Exception:
        print(r.text[:500])
        return {}


def decode_jwt_payload(token: str) -> dict:
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <email> <password>")
        sys.exit(1)

    email, password = sys.argv[1], sys.argv[2]
    token = authenticate(email, password)

    claims = decode_jwt_payload(token)
    cognito_sub = claims.get("sub")
    email = claims.get("email") or claims.get("cognito:username")
    print(f"[*] Cognito sub: {cognito_sub}")
    print(f"[*] Email: {email}")
    print(f"[*] All ID token claims: {json.dumps(claims, indent=2)}")

    # Try user lookup by email first, then by sub
    user_info = None
    for user_id_candidate in [email, cognito_sub]:
        if not user_id_candidate:
            continue
        print(f"\n=== Step 1: Get user info (userId={user_id_candidate}) ===")
        # Try query param form: GET /v1/users?userId=X
        resp = api_get(token, "v1/users", params={"userId": user_id_candidate})
        print(json.dumps(resp, indent=2))
        is_error = isinstance(resp, dict) and (resp.get("errorCode") or resp.get("errorMessage"))
        if resp and not is_error:
            user_info = resp
            break
        # Try path param form: GET /v1/users/{userId}
        resp2 = api_get(token, f"v1/users/{user_id_candidate}")
        print(json.dumps(resp2, indent=2))
        is_error2 = isinstance(resp2, dict) and (resp2.get("errorCode") or resp2.get("errorMessage"))
        if resp2 and not is_error2:
            user_info = resp2
            break

    if not user_info:
        # Last resort: pollingUser with API key
        print("\n=== Step 1b: pollingUser (API key, id={email}&pool=KOMOBI) ===")
        resp3 = api_get(token, "v1/users", params={"id": email, "pool": "KOMOBI"})
        print(json.dumps(resp3, indent=2))
        user_info = resp3

    # Normalize: user endpoint returns a list
    user_obj = user_info[0] if isinstance(user_info, list) else user_info
    fleet_id = user_obj.get("userFleetId") or user_obj.get("fleetId") or user_obj.get("id")

    print(f"\n[*] fleetId={fleet_id}")

    print(f"\n=== Step 2: List vehicles (userFleetId={fleet_id}) ===")
    vehicles_resp = api_get(token, "v1/vehicles", params={"userFleetId": fleet_id, "expandedInfo": "true"})
    print(json.dumps(vehicles_resp, indent=2))

    vehicles = []
    if isinstance(vehicles_resp, list):
        vehicles = vehicles_resp
    elif isinstance(vehicles_resp, dict):
        vehicles = vehicles_resp.get("items", vehicles_resp.get("vehicles", vehicles_resp.get("data", [])))

    if not vehicles:
        print("[!] No vehicles found. Full response above.")
        return

    vehicle = vehicles[0]
    vehicle_id = vehicle.get("vehicleId") or vehicle.get("id")
    device_id = vehicle.get("deviceId")
    device = vehicle.get("device", {})
    if not device_id and isinstance(device, dict):
        device_id = device.get("deviceId") or device.get("id")

    print(f"\n[*] vehicleId={vehicle_id}  deviceId={device_id}")
    print(f"[*] Brand/Model: {vehicle.get('brand')} {vehicle.get('model')}  plate={vehicle.get('registrationNumber')}")

    # GPS is already present in expandedInfo response
    last_loc = device.get("status", {}).get("lastLocation", {})
    gps = last_loc.get("gps", {})
    loc = gps.get("location", {})
    if loc:
        print(f"\n*** GPS LOCATION ***")
        print(f"  latitude  : {loc.get('latitude')}")
        print(f"  longitude : {loc.get('longitude')}")
        print(f"  speed     : {gps.get('speed', {}).get('value')} {gps.get('speed', {}).get('unit')}")
        print(f"  accuracy  : {gps.get('accuracy', {}).get('value')} {gps.get('accuracy', {}).get('unit')}")
        batt = device.get("status", {}).get("battery", {})
        print(f"  battery (ext): {batt.get('external', {}).get('value')} {batt.get('external', {}).get('unit')}")
        print(f"  battery (int): {batt.get('internal', {}).get('value')} {batt.get('internal', {}).get('unit')}")
        print(f"  parked    : {device.get('status', {}).get('parked')}")
        print(f"  lastComm  : {device.get('status', {}).get('lastComunication', {}).get('timestamp')}")

    print(f"\n=== Step 3: Device detail (deviceId={device_id}) ===")
    device_detail = api_get(token, f"v2/devices/{device_id}")
    print(json.dumps(device_detail, indent=2))

    print(f"\n=== Step 4: Last route list (vehicleId={vehicle_id}) ===")
    routes_resp = api_get(token, "v2/vehicles/routes", params={
        "vehicleId": vehicle_id,
        "aggregationLimitTo": "1",
    })
    print(json.dumps(routes_resp, indent=2))

    # Structure: {items: [RouteDto, ...], lastItem: ...}  (flat list, newest first)
    route_id = None
    route_date_init = None
    route_date_end = None
    items = routes_resp.get("items", []) if isinstance(routes_resp, dict) else []
    if items:
        # Pick the route with the longest distance (most interesting travel)
        def route_distance(r):
            return r.get("routeStats", {}).get("gps", {}).get("distance", {}).get("value", 0)
        last_route = max(items, key=route_distance)
        route_id = last_route.get("routeId")
        route_date_init = last_route.get("dateInit")
        route_date_end = last_route.get("dateEnd")
        dist = route_distance(last_route)
        dur = last_route.get("routeStats", {}).get("useTime", {}).get("value", 0)
        max_spd = last_route.get("routeStats", {}).get("gps", {}).get("speed", {}).get("max", {}).get("value")
        print(f"\n[*] Chosen route: routeId={route_id}  name={last_route.get('routeName')}")
        print(f"    start={route_date_init}  end={route_date_end}")
        print(f"    distance={dist} km  duration={dur} s  max_speed={max_spd} km/h")

    if route_id and vehicle_id:
        print(f"\n=== Step 5: Route GPS-only telemetry S3 URL (routeId={route_id}) ===")
        s3_resp = api_get(token, f"v2/vehicles/{vehicle_id}/routes/{route_id}/detail/gps/s3")
        print(json.dumps(s3_resp, indent=2))
        s3_url = s3_resp.get("urlS3Json") if isinstance(s3_resp, dict) else None

        print(f"\n=== Step 5b: Route full telemetry S3 URL (GPS + IMU, routeId={route_id}) ===")
        s3_pro_resp = api_get(token, f"v2/vehicles/{vehicle_id}/routes/{route_id}/detail/s3")
        print(json.dumps(s3_pro_resp, indent=2))
        s3_pro_url = s3_pro_resp.get("urlS3Json") if isinstance(s3_pro_resp, dict) else None

        # Prefer full telemetry (IMU included), fall back to GPS-only
        fetch_url = s3_pro_url or s3_url
        fetch_label = "full (GPS+IMU)" if s3_pro_url else "GPS-only"

        if fetch_url:
            print(f"\n=== Step 6: Fetching {fetch_label} telemetry from S3 ===")
            r = requests.get(fetch_url, timeout=60)
            print(f"[GET] S3  -> HTTP {r.status_code}  size={len(r.content)} bytes")
            if r.status_code == 200:
                telemetry = r.json()
                route_data = telemetry.get("routeData", telemetry if isinstance(telemetry, list) else [])
                print(f"[*] Total telemetry points: {len(route_data)}")
                if route_data:
                    print(f"[*] First point: {json.dumps(route_data[0], indent=4)}")
                    print(f"[*] Last  point: {json.dumps(route_data[-1], indent=4)}")
                    gps_track = []
                    for pt in route_data:
                        telem = pt.get("telemetry", {})
                        gps_pt = telem.get("gps", {})
                        loc_pt = gps_pt.get("location", {})
                        raw_imu = telem.get("imu")
                        # imu can be a list of readings or a single dict
                        if isinstance(raw_imu, list):
                            imu = raw_imu[0] if raw_imu else {}
                        elif isinstance(raw_imu, dict):
                            imu = raw_imu
                        else:
                            imu = {}
                        if loc_pt.get("latitude") is not None:
                            def val(x):
                                return x.get("value") if isinstance(x, dict) else x
                            gps_track.append({
                                "t": pt.get("elapsedSeconds"),
                                "lat": loc_pt["latitude"],
                                "lon": loc_pt["longitude"],
                                "speed": val(gps_pt.get("speed")),
                                "pitch": val(imu.get("pitch")),
                                "roll": val(imu.get("roll")),
                                "yaw": val(imu.get("yaw")),
                            })
                    print(f"\n[*] GPS track points: {len(gps_track)}")
                    has_imu = any(p["pitch"] is not None for p in gps_track)
                    print(f"[*] IMU data present: {has_imu}")
                    if gps_track:
                        print(f"    Start : {gps_track[0]}")
                        print(f"    End   : {gps_track[-1]}")
                        if has_imu:
                            imu_pts = [p for p in gps_track if p["pitch"] is not None]
                            max_roll = max(imu_pts, key=lambda p: abs(p["roll"] or 0))
                            print(f"    Max lean: {max_roll}")
            else:
                print(r.text[:500])

    print("\n\n--- curl commands (ID token, no Bearer prefix) ---")
    print(f'export KOMOBI_TOKEN="{token}"')
    print(f"""
curl -s -H "Authorization: $KOMOBI_TOKEN" \\
     -H "x-api-key: {API_KEY}" \\
     "{BASE_URL}v1/users/{cognito_sub}" | python3 -m json.tool

curl -s -H "Authorization: $KOMOBI_TOKEN" \\
     -H "x-api-key: {API_KEY}" \\
     "{BASE_URL}v1/vehicles?userFleetId={fleet_id}&expandedInfo=true" | python3 -m json.tool""")

    if vehicle_id:
        print(f"""
curl -s -H "Authorization: $KOMOBI_TOKEN" \\
     -H "x-api-key: {API_KEY}" \\
     "{BASE_URL}v1/vehicles/{vehicle_id}?expandedInfo=true" | python3 -m json.tool""")

    if device_id:
        print(f"""
curl -s -H "Authorization: $KOMOBI_TOKEN" \\
     -H "x-api-key: {API_KEY}" \\
     "{BASE_URL}v2/devices/{device_id}" | python3 -m json.tool""")


if __name__ == "__main__":
    main()
