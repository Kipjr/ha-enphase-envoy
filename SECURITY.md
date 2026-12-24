# Security Policy

## Supported Versions

Only the latest release of the current major version is supported with security updates and bug fixes.

| Version | Supported |
| --- | --- |
| Latest version of current major 0.x.y | Yes |
| Older versions and development builds | Testing only |

## Reporting a Vulnerability

Report security vulnerabilities through GitHub's private vulnerability reporting feature, if available. Do not disclose vulnerabilities publicly before the maintainer has had a reasonable opportunity to investigate.

Include a description, reproduction steps, potential impact and relevant logs. Remove credentials, tokens, hostnames and other sensitive information from reports.

## Security scope

The integration stores configuration in Home Assistant config entries. Firmware 7/8 credentials are used to obtain an Envoy bearer token through Enphase services. Firmware 5 uses the Envoy legacy installer digest authentication. Local Envoy TLS certificate verification is configurable and is disabled by default for compatibility with self-signed certificates.

Users must keep Home Assistant and the integration updated, protect the Home Assistant configuration and avoid exposing Envoy management endpoints to untrusted networks.
