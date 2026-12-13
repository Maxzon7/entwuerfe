"""
Standard GPS site presets for Solar PV simulations.
"""

from typing import Any, Dict

SOLAR_SITE_PRESETS: Dict[str, Dict[str, Any]] = {
    "Amsterdam (Default GPS)": {
        "name": "Amsterdam, Netherlands",
        "latitude": 52.3676,
        "longitude": 4.9041,
        "elevation_m": 2.0,
        "tilt_deg": 30.0,
        "azimuth_deg": 180.0,
    },
    "Netherlands / Rotterdam": {
        "name": "Netherlands / Rotterdam",
        "latitude": 51.9244,
        "longitude": 4.4777,
        "elevation_m": 5.0,
        "tilt_deg": 30.0,
        "azimuth_deg": 180.0,
    },
    "Argentina / Mendoza": {
        "name": "Argentina / Mendoza",
        "latitude": -33.5133,
        "longitude": -69.2561,
        "elevation_m": 1100.0,
        "tilt_deg": 30.0,
        "azimuth_deg": 0.0,
    },
    "Germany / Munich": {
        "name": "Germany / Munich",
        "latitude": 48.1351,
        "longitude": 11.5820,
        "elevation_m": 519.0,
        "tilt_deg": 30.0,
        "azimuth_deg": 180.0,
    },
    "Germany / Berlin": {
        "name": "Germany / Berlin",
        "latitude": 52.5200,
        "longitude": 13.4050,
        "elevation_m": 34.0,
        "tilt_deg": 30.0,
        "azimuth_deg": 180.0,
    },
    "Spain / Madrid": {
        "name": "Spain / Madrid",
        "latitude": 40.4168,
        "longitude": -3.7038,
        "elevation_m": 667.0,
        "tilt_deg": 30.0,
        "azimuth_deg": 180.0,
    },
}

__all__ = ["SOLAR_SITE_PRESETS"]
