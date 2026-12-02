"""Unit tests for weather_service.py. The network is faked, so they run offline."""
from datetime import datetime, timezone

import pytest
import requests

import weather_service
from weather_service import (
    InvalidCodeError, NotFoundError, ServiceError, fetch_metar, normalize_code)


class FakeResponse:
    """Just enough of requests.Response for fetch_metar."""

    def __init__(self, status_code=200, data=None):
        self.status_code = status_code
        self.data = data

    def json(self):
        if isinstance(self.data, Exception):
            raise self.data
        return self.data


def fake_service(monkeypatch, response):
    """Replace requests.get and return the list of calls made to it."""
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs["params"]))
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(weather_service.requests, "get", fake_get)
    return calls


@pytest.mark.parametrize("typed, code", [
    ("kmci", "KMCI"), ("  EGLL ", "EGLL"), ("MCI", "KMCI"), ("K0A9", "K0A9"),
])
def test_normalize_code(typed, code):
    assert normalize_code(typed) == code


@pytest.mark.parametrize("typed", [
    "", "AB", "KMCI,KSFO", "TOOLONG", "12", "K!CI"])
def test_normalize_code_rejects(typed):
    with pytest.raises(InvalidCodeError):
        normalize_code(typed)


def test_fetch_returns_the_observation(monkeypatch):
    calls = fake_service(monkeypatch, FakeResponse(data=[{
        "rawOb": "METAR KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008",
        "name": "Kansas City Intl, MO, US",
        "obsTime": 1796021580, "lat": 39.2975, "lon": -94.7309}]))

    observation = fetch_metar("KMCI")

    assert calls == [(weather_service.METAR_URL,
                      {"ids": "KMCI", "format": "json"})]
    assert observation.code == "KMCI"
    assert observation.raw.startswith("METAR KMCI")
    assert observation.name == "Kansas City Intl, MO, US"
    assert observation.observed_at == datetime(
        2026, 11, 30, 6, 53, tzinfo=timezone.utc)
    assert (observation.latitude, observation.longitude) == (39.2975, -94.7309)


def test_fetch_copes_with_missing_optional_fields(monkeypatch):
    fake_service(monkeypatch, FakeResponse(data=[{"rawOb": "KMCI 010000Z"}]))
    observation = fetch_metar("KMCI")
    assert observation.name is None
    assert observation.observed_at is None
    assert observation.latitude is None


@pytest.mark.parametrize("response, error, message", [
    (FakeResponse(204), NotFoundError, "No current weather report"),
    (FakeResponse(data=[]), NotFoundError, "No current weather report"),
    (FakeResponse(data=[{"rawOb": "  "}]), NotFoundError, "No current"),
    (FakeResponse(500), ServiceError, "not responding"),
    (FakeResponse(400), ServiceError, "not responding"),
    (FakeResponse(data=ValueError("not json")), ServiceError, "not responding"),
    (FakeResponse(data={"error": "x"}), ServiceError, "not responding"),
    (FakeResponse(data=[{"name": "no report text"}]), ServiceError,
     "not responding"),
    (requests.Timeout(), ServiceError, "not responding"),
    (requests.ConnectionError(), ServiceError, "not responding"),
])
def test_service_problems(monkeypatch, response, error, message):
    fake_service(monkeypatch, response)
    with pytest.raises(error, match=message):
        fetch_metar("KMCI")
