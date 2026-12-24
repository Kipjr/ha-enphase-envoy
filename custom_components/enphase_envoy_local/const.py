"""Constants for Enphase Envoy."""
from datetime import timedelta

DOMAIN = "enphase_envoy_local"
CONF_HOST = "host"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_USE_HTTPS = "use_https"
CONF_VERIFY_SSL = "verify_ssl"
CONF_BATTERY_INSTALLED = "battery_installed"
CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_HOST = "envoy.local"
DEFAULT_SCAN_INTERVAL = 10
MIN_SCAN_INTERVAL = 5
MAX_SCAN_INTERVAL = 300
DEFAULT_TIMEOUT = 15
UPDATE_TIMEOUT = timedelta(seconds=DEFAULT_SCAN_INTERVAL)
MANUFACTURER = "Enphase Energy"
