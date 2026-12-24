# Enphase Envoy for Home Assistant

Native Home Assistant integration for local Enphase Envoy telemetry. The integration detects Envoy firmware, authenticates with the supported method and creates sensors from numeric fields returned by the Envoy.

## Supported devices

- Firmware R5 and D5 (family 5): local installer digest authentication and the meter event stream.
- Firmware D7 (family 7): local bearer-token API. An Enphase Enlighten account is used to request the token.
- Firmware D8 (family 8): local bearer-token API. An Enphase Enlighten account is used to request the token.
- Battery live-data endpoint for firmware 7/8 when Battery installed is enabled.

Firmware support depends on the endpoints exposed by the Envoy model and software release. Unsupported firmware families are rejected during setup.

## Installation

### HACS

1. Add this repository as a custom HACS integration repository.
2. Select Enphase Envoy and install it.
3. Restart Home Assistant.
4. Open Settings → Devices & services → Add integration.
5. Search for Enphase Envoy Local.

### Manual

Copy custom_components/enphase_envoy_local into the custom_components directory of your Home Assistant configuration. Restart Home Assistant, then add Enphase Envoy from Devices & services.

## Configuration

| Field | Description |
| --- | --- |
| Host | Envoy hostname or IP address. Do not include a URL path. |
| Enlighten email/password | Required for firmware 7 and 8. Not used for firmware 5. |
| Prefer HTTPS | Select HTTPS as the first protocol. The integration tries the alternate scheme if needed. |
| Verify TLS certificate | Enable certificate verification when the Envoy certificate is trusted. Disabled by default for self-signed Envoy certificates. |
| Battery installed | Uses the Envoy live-data status endpoint for battery telemetry. |
| Polling interval | Update interval in seconds. Allowed range: 5–300. |

The Enlighten credentials are stored in the Home Assistant config entry. They are used to obtain an Envoy bearer token; local telemetry requests are sent directly to the Envoy. Firmware 5 uses the local installer password derived from the Envoy serial number.

## Sensors

The integration creates one sensor for each numeric value found in the selected Envoy JSON response. Nested objects and arrays are represented with dotted source paths. Known power, energy, voltage, current and frequency fields receive Home Assistant device classes and units. Other numeric fields remain unitless sensors.

The sensor set is discovered at runtime. Fields that appear later are added without reloading the integration. The source JSON path is available as an entity attribute.

## Network and security

- Home Assistant must be able to reach the Envoy on the local network.
- Firmware 7/8 token generation requires outbound HTTPS access to Enphase Enlighten and Entrez services.
- TLS verification is disabled by default because Envoy devices commonly use self-signed certificates. Enable Verify TLS certificate only when the certificate chain is trusted.
- Firmware 5 uses the Envoy legacy HTTP Digest authentication.
- Do not expose the Envoy management interface to the Internet.
- Do not share diagnostics without reviewing hostnames, serial numbers and telemetry.

## Troubleshooting

Enable Home Assistant debug logging for custom_components.enphase_envoy_local. Setup errors distinguish connection failures from Enlighten authentication failures. Confirm that the Envoy host is resolvable from Home Assistant and that the configured Enlighten account can access the Envoy.

## Development

The integration source is in custom_components/enphase_envoy_local. Unit tests for parsing and telemetry helpers are in tests.
