"""Pure helper functions for Envoy data."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any


def parse_info(xml_text: str) -> dict[str, Any]:
    """Parse Envoy /info XML and identify its firmware family."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as err:
        raise ValueError("Invalid Envoy /info XML") from err
    serial = root.findtext(".//sn")
    software = root.findtext(".//software")
    if not serial or not software:
        raise ValueError("Envoy /info did not contain serial number and software version")
    match = re.search(r"(?:D([78])\.|[RD]5\.)", software, re.IGNORECASE)
    if not match:
        raise ValueError(f"Unsupported Envoy firmware: {software}")
    firmware = int(match.group(1)) if match.group(1) else 5
    return {"serial": serial.strip(), "software": software.strip(), "firmware": firmware}


def flatten_numeric(data: Any, prefix: str = "") -> dict[str, int | float]:
    """Flatten numeric JSON leaves into stable dotted paths."""
    result: dict[str, int | float] = {}
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            result.update(flatten_numeric(value, path))
    elif isinstance(data, list):
        for index, value in enumerate(data):
            path = f"{prefix}.{index}" if prefix else str(index)
            result.update(flatten_numeric(value, path))
    elif isinstance(data, (int, float)) and not isinstance(data, bool):
        result[prefix] = data
    return result


def humanize_path(path: str) -> str:
    """Convert a JSON path into a readable entity name."""
    return re.sub(r"[_\-.]+", " ", path).strip().title()
