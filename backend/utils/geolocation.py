"""Normalize optional browser-reported coordinates for audit metadata."""

import json
import math


def normalize_location(value):
    """Return bounded coordinate metadata, or None for absent/invalid input."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return None
    if not isinstance(value, dict):
        return None

    def number(field):
        candidate = value.get(field)
        if isinstance(candidate, bool) or not isinstance(candidate, (int, float)):
            return None
        candidate = float(candidate)
        return candidate if math.isfinite(candidate) else None

    latitude = number("latitude")
    longitude = number("longitude")
    accuracy = number("accuracy_m")
    if latitude is None or longitude is None or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        return None
    if accuracy is not None and accuracy < 0:
        accuracy = None
    return {
        "latitude": round(latitude, 6),
        "longitude": round(longitude, 6),
        "accuracy_m": round(accuracy, 1) if accuracy is not None else None,
    }


def encode_location(value):
    location = normalize_location(value)
    return json.dumps(location, separators=(",", ":"), allow_nan=False) if location else None


def decode_location(value):
    if not value:
        return None
    try:
        return normalize_location(json.loads(value))
    except (json.JSONDecodeError, TypeError):
        return None