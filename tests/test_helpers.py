"""Tests for Envoy parsing and telemetry helpers."""
import pytest

from custom_components.enphase_envoy.helpers import flatten_numeric, parse_info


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
    xml = "<device><sn>123</sn><software>D9.1.0</software></device>"
    with pytest.raises(ValueError):
        parse_info(xml)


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
