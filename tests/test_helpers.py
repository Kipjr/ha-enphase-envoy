"""Tests for Envoy parsing and telemetry helpers."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

HELPERS_PATH = (
    Path(__file__).parents[1]
    / "custom_components"
    / "enphase_envoy_local"
    / "helpers.py"
)
SPEC = spec_from_file_location("envoy_helpers", HELPERS_PATH)
HELPERS = module_from_spec(SPEC)
SPEC.loader.exec_module(HELPERS)
flatten_numeric = HELPERS.flatten_numeric
parse_info = HELPERS.parse_info


@pytest.mark.parametrize(
    ("software", "firmware"),
    [("R5.0.0", 5), ("D5.0.0", 5), ("D7.3.120", 7), ("D8.2.0", 8)],
)
def test_parse_info_firmware_families(software, firmware):
    """Recognize the supported firmware families."""
    xml = f"<device><sn>123456789012</sn><software>{software}</software></device>"
    assert parse_info(xml) == {
        "serial": "123456789012",
        "software": software,
        "firmware": firmware,
    }


def test_parse_info_rejects_unknown_firmware():
    """Reject firmware families without a supported API."""
    with pytest.raises(ValueError):
        parse_info("<device><sn>123</sn><software>D9.1.0</software></device>")


def test_parse_info_requires_serial_and_software():
    """Reject incomplete /info documents."""
    with pytest.raises(ValueError):
        parse_info("<device><sn>123</sn></device>")


def test_flatten_numeric_handles_nested_data():
    """Flatten dictionaries and arrays and ignore non-numeric leaves."""
    payload = {
        "production": {"wattsNow": 124.5, "enabled": True, "status": "ok"},
        "meters": [{"activePower": -20}, {"activePower": 144}],
    }
    assert flatten_numeric(payload) == {
        "production.wattsNow": 124.5,
        "meters.0.activePower": -20,
        "meters.1.activePower": 144,
    }
