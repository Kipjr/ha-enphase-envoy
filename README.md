# Enphase Envoy data collector

This repository contains the legacy Enphase Envoy data collector. It supports Envoy firmware 5, 7 and 8, including battery live data where configured.

## Configuration

Configure the collector with `data/options.json` or environment variables.

| Variable | Default | Description |
| --- | --- | --- |
| `ENVOY_HOST` | `envoy.local` | Envoy IP address or hostname |
| `ENVOY_USE_HTTPS` | `false` | Preferred protocol. The other protocol is tried if needed. |
| `ENVOY_USER` | unset | Enphase Enlighten account email for firmware 7 and 8 |
| `ENVOY_USER_PASS` | unset | Enphase Enlighten account password for firmware 7 and 8 |
| `BATTERY_INSTALLED` | `false` | Use the battery live-data endpoint |
| `DEBUG` | `false` | Enable verbose logging |
| `POLL_INTERVAL` | firmware-dependent | Delay between successful polls |
| `RETRY_DELAY` | `0` | Retry delay after failed requests; minimum one second |

Firmware 5 derives its local installer password from the Envoy serial number. Firmware 7 and 8 require Enlighten credentials to generate an access token.

## Running

Install dependencies with `pip install -r requirements.txt`, then run:

```sh
python3 envoy_data.py
```

Telemetry JSON records are written to standard output. Operational messages are also written to standard output.

## Home Assistant integration

The native Home Assistant integration is being developed in this repository. This standalone collector is retained temporarily as a reference for Envoy firmware handling and authentication.
