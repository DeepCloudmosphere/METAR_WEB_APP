"""Tests for the icon choice, day/night and the report layout."""
from datetime import datetime, timezone

import pytest

from daylight import is_night
from metar_decoder import decode_metar


@pytest.mark.parametrize("groups, condition", [
    ("CLR", "clear"), ("CAVOK", "clear"), ("FEW030", "partly"),
    ("BKN030", "cloudy"), ("OVC005", "cloudy"), ("-RA OVC005", "rain"),
    ("-SHSN", "snow"), ("PL", "snow"), ("+TSRA", "storm"), ("FG VV001", "fog"),
    ("HZ", "fog"), ("VCSH FEW030", "partly"), ("20/10", "unknown"),
])
def test_condition(groups, condition):
    assert decode_metar("KXXX 010000Z " + groups).condition == condition


@pytest.mark.parametrize("wind, degrees", [
    ("22006KT", 220), ("00000KT", None), ("VRB03KT", None), ("/////KT", None),
])
def test_wind_degrees(wind, degrees):
    assert decode_metar("KXXX 010000Z " + wind).wind_degrees == degrees


def utc(month, day, hour, minute=0):
    return datetime(2026, month, day, hour, minute, tzinfo=timezone.utc)


@pytest.mark.parametrize("lat, lon, when, night", [
    (39.3, -94.7, utc(11, 30, 6, 53), True),    # Kansas City, 1 am
    (39.3, -94.7, utc(11, 30, 18), False),      # Kansas City, noon
    (35.6, 139.8, utc(11, 30, 5), False),       # Tokyo, 2 pm
    (35.6, 139.8, utc(11, 30, 12), True),       # Tokyo, 9 pm
    (-33.9, 151.2, utc(11, 30, 2), False),      # Sydney, 1 pm
    (78.2, 15.5, utc(6, 21, 0), False),         # Svalbard, midnight sun
    (78.2, 15.5, utc(12, 21, 11), True),        # Svalbard, polar night
    (None, None, utc(1, 1, 0), False),
])
def test_is_night(lat, lon, when, night):
    assert is_night(lat, lon, when) is night
