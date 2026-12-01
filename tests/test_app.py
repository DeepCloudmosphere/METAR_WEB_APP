"""Web and service tests. The network is faked so they run offline."""
from datetime import datetime, timedelta, timezone

import pytest
import requests

import weather_service
from app import app, describe_age
from weather_service import InvalidCodeError, normalize_code

RAW = "METAR KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008"


class FakeResponse:
    def __init__(self, status_code=200, data=None):
        self.status_code = status_code
        self.data = data

    def json(self):
        if isinstance(self.data, Exception):
            raise self.data
        return self.data


@pytest.fixture
def client():
    return app.test_client()


def fake_service(monkeypatch, response):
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


@pytest.mark.parametrize("typed", ["", "AB", "KMCI,KSFO", "TOOLONG", "12", "K!CI"])
def test_normalize_code_rejects(typed):
    with pytest.raises(InvalidCodeError):
        normalize_code(typed)


def test_home_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Airport code" in response.data


def test_report_page(client, monkeypatch):
    calls = fake_service(monkeypatch, FakeResponse(data=[{
        "rawOb": RAW, "name": "Kansas City Intl, MO, US",
        "obsTime": 1796021580}]))
    page = client.get("/?code=mci").get_data(as_text=True)
    assert calls == [(weather_service.METAR_URL,
                      {"ids": "KMCI", "format": "json"})]
    assert "Kansas City Intl" in page
    assert "Clear skies" in page
    assert "-1°C" in page
    assert "°F" not in page
    assert "as the US airport KMCI" in page


@pytest.mark.parametrize("response, status, message", [
    (FakeResponse(204), 404, "No current weather report"),
    (FakeResponse(data=[]), 404, "No current weather report"),
    (FakeResponse(500), 502, "not responding"),
    (FakeResponse(data=ValueError("not json")), 502, "not responding"),
    (FakeResponse(data={"error": "x"}), 502, "not responding"),
    (requests.Timeout(), 502, "not responding"),
])
def test_service_problems(client, monkeypatch, response, status, message):
    fake_service(monkeypatch, response)
    result = client.get("/?code=KMCI")
    assert result.status_code == status
    assert message in result.get_data(as_text=True)


def test_invalid_code_is_escaped_and_not_sent(client, monkeypatch):
    calls = fake_service(monkeypatch, FakeResponse(204))
    result = client.get("/", query_string={"code": "<script>"})
    assert result.status_code == 400
    assert b"<script>" not in result.data
    assert calls == []


def test_describe_age():
    now = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
    recent = describe_age(now - timedelta(minutes=1), now)
    assert recent["ago"] == "1 minute ago" and not recent["stale"]
    old = describe_age(now - timedelta(hours=5), now)
    assert old["ago"] == "5 hours ago" and old["stale"]
    assert describe_age(None) is None
