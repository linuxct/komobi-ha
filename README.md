# Komobi Moto — Home Assistant Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)

Unofficial Home Assistant integration for [Komobi Moto](https://komobi.es) GPS motorcycle trackers. Exposes live telemetry and last-route stats as HA entities.

## Features

- **Live location** — device tracker on the HA map (GPS lat/lon, accuracy)
- **Speed** — current speed in km/h
- **Batteries** — internal device battery (%) and vehicle battery voltage (V)
- **Alarm** — armed state and fired state as binary sensors
- **Parked** — whether the motorcycle is currently parked
- **Connectivity** — SIM service active state and expiry date
- **Odometer** — current km reading
- **Last communication** timestamp
- **Last route stats** — distance, avg/max speed, duration, driving score, start/end time, max lean angle (°)

## Installation

### Via HACS (recommended)

1. Open HACS → Integrations → ⋮ → Custom repositories
2. Add `https://github.com/linuxct/komobi-ha` as an **Integration**
3. Install **Komobi Moto** and restart Home Assistant

### Manual

Copy the `custom_components/komobi` folder into your HA `config/custom_components/` directory and restart.

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Komobi Moto**
3. Enter your Komobi account **email** and **password**

Credentials are stored encrypted by Home Assistant and never hardcoded.

## Notes

- Data is polled every **30 seconds**
- Last-route IMU telemetry (~5 MB) is downloaded once per route and cached until a new ride is detected
- Requires an active Komobi connectivity subscription

## Disclaimer

This is an unofficial, community-built integration. It is not affiliated with or endorsed by Livelink Ventures. Use at your own risk.
