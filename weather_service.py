"""Fetch METAR reports from aviationweather.gov."""
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import requests

METAR_URL = "https://aviationweather.gov/api/site/metar"
TIMEOUT_SECONDS = 10


class WeatherError(Exception):
    """Base class. The message is safe to show to the user."""
    status = 502


class InvalidCodeError(WeatherError):
    status = 400


class NotFoundError(WeatherError):
    status = 404


class ServiceError(WeatherError):
    status = 502


@dataclass
class Observation:
    code: str
    raw: str
    name: Optional[str] = None
    observed_at: Optional[datetime] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


def normalize_code(text: str) -> str:
    """Return a 4-character ICAO code from what the user typed.

    A 3-letter code is assumed to be a US airport, which takes a "K" prefix
    (MCI -> KMCI).
    """
    code = (text or "").strip().upper()
    if re.match(r"^[A-Z][A-Z0-9]{3}$", code):
        return code
    if re.match(r"^[A-Z]{3}$", code):
        return "K" + code
    raise InvalidCodeError(
        "Please enter an airport code of 3 or 4 characters, such as KMCI or EGLL.")


def fetch_metar(code: str) -> Observation:
    """Get the latest METAR for an ICAO code."""
    unavailable = ServiceError(
        "The weather service is not responding properly. Please try again shortly.")
    try:
        response = requests.get(
            METAR_URL,
            params={"ids": code, "format": "json"},
            headers={"User-Agent": "metar-reader/1.0"},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as error:
        raise unavailable from error

    not_found = NotFoundError(
        "No current weather report was found for {}. Check the code and try "
        "again. Use the 4-letter ICAO code outside the continental US "
        "(for example EGLL for London Heathrow, PHNL for Honolulu).".format(code))

    # The service answers "204 No Content" for codes it has no report for.
    if response.status_code == 204:
        raise not_found
    if response.status_code != 200:
        raise unavailable

    try:
        entries = response.json()
        if not entries:
            raise not_found
        entry = entries[0]
        raw = entry["rawOb"]
        observed = entry.get("obsTime")
        observed_at = (datetime.fromtimestamp(observed, timezone.utc)
                       if observed else None)
        name = entry.get("name")
        latitude, longitude = entry.get("lat"), entry.get("lon")
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError,
            OSError) as error:
        raise unavailable from error

    if not isinstance(raw, str) or not raw.strip():
        raise not_found
    return Observation(code=code, raw=raw, name=name, observed_at=observed_at,
                       latitude=latitude, longitude=longitude)
