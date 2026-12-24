#!/usr/bin/with-contenv bashio

# ENVOY_PASSWORD is no longer used: the installer password is derived from the serial number.
if bashio::jq.exists "$(bashio::app.options)" ".ENVOY_PASSWORD"; then
    bashio::log.info "Removing obsolete option ENVOY_PASSWORD"
    bashio::app.option 'ENVOY_PASSWORD'
fi

python3 -u envoy_data.py
