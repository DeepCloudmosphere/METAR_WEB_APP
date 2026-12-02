"""Unit tests for app.py.

The weather service is replaced by a fake that hands back mock METAR readings,
so these tests run offline and never depend on the real weather.

Everything after that point is real: code validation, the METAR decoder, the
templates and the error handling. Each mock reading is therefore checked all
the way from raw METAR text to the words a visitor sees.

The decoder's own rules are tested in test_decoder.py, and the service in
test_weather_service.py.
"""
import runpy
from collections import namedtuple
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from flask import Flask, template_rendered
from markupsafe import escape

import app as app_module
from app import STALE_AFTER_MINUTES, create_app, describe_age
from weather_service import (
    NotFoundError, Observation, ServiceError, WeatherError)

Result = namedtuple("Result", "response page context")


# --- test helpers ----------------------------------------------------------

def minutes_ago(minutes):
    return datetime.now(timezone.utc) - timedelta(minutes=minutes)


def observation(reading, name="Test Airport, US", age_minutes=10,
                lat=40.0, lon=-90.0):
    """Build the Observation the weather service would return."""
    words = reading.split()
    station = words[1] if words[0] in ("METAR", "SPECI") else words[0]
    return Observation(
        code=station, raw=reading, name=name,
        observed_at=None if age_minutes is None else minutes_ago(age_minutes),
        latitude=lat, longitude=lon)


class FakeWeatherService:
    """Stands in for fetch_metar and records the codes it was asked for."""

    def __init__(self):
        self.codes = []
        self.result = None

    def __call__(self, code):
        self.codes.append(code)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture
def weather(monkeypatch):
    fake = FakeWeatherService()
    monkeypatch.setattr(app_module, "fetch_metar", fake)
    return fake


@pytest.fixture
def flask_app():
    application = create_app()
    application.config.update(TESTING=True)
    return application


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


@pytest.fixture
def rendered(flask_app):
    """Collects the values handed to index.html, one entry per page."""
    contexts = []

    def record(sender, template, context, **extra):
        if template.name == "index.html":
            contexts.append(context)

    template_rendered.connect(record, flask_app)
    yield contexts
    template_rendered.disconnect(record, flask_app)


@pytest.fixture
def lookup(client, weather, rendered):
    """Request a page with the weather service faked.

    ``reading`` is a mock METAR string, or an exception for the service to
    raise. Extra keyword arguments describe the observation (see
    ``observation``).
    """
    def run(reading, query=None, **options):
        # "is None", not "or": an empty string is a query a visitor can send.
        if isinstance(reading, Exception):
            weather.result = reading
            query = "KMCI" if query is None else query
        else:
            weather.result = observation(reading, **options)
            query = weather.result.code if query is None else query
        response = client.get("/", query_string={"code": query})
        return Result(response, response.get_data(as_text=True),
                      rendered[-1] if rendered else None)
    return run


# --- mock METAR readings and how they should be interpreted ----------------

SCENARIOS = [
    pytest.param(
        "KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008 RMK AO2 SLP192 "
        "T10061022 $",
        dict(headline="Clear skies",
             summary="Clear skies, -1°C, light wind from the southwest "
                     "at 11 km/h.",
             condition="clear", temperature=-1, wind_degrees=220,
             details={"Visibility": "16 km or more",
                      "Air pressure": "1019 hPa"}),
        id="clear-cold-night-in-the-us"),
    pytest.param(
        "CYYZ 300700Z 12005KT 4SM -RA BR SCT005 OVC012 07/07 A2946",
        dict(headline="Light rain and mist",
             summary="Light rain and mist with overcast skies, 7°C, "
                     "light wind from the southeast at 9 km/h.",
             condition="rain", temperature=7, wind_degrees=120,
             details={"Visibility": "6.4 km",
                      "Dew point": "7°C · humidity about 100%"}),
        id="light-rain-and-mist"),
    pytest.param(
        "KDFW 011853Z 18018G32KT 3SM +TSRA BKN025CB OVC040 24/22 A2985",
        dict(headline="Thunderstorm with heavy rain",
             summary="Thunderstorm with heavy rain under overcast skies, "
                     "24°C, moderate wind from the south at 33 km/h, "
                     "gusting to 59 km/h.",
             condition="storm", temperature=24, wind_degrees=180,
             details={"Visibility": "4.8 km",
                      "Air pressure": "1011 hPa",
                      "Sky": "Broken clouds (mostly covered) at 760 m "
                             "(thunderstorm clouds); "
                             "Overcast (fully covered) at 1,220 m"}),
        id="thunderstorm-with-gusts"),
    pytest.param(
        "CYUL 011900Z 31012KT 1/2SM +SN FZFG VV003 M08/M09 A2992",
        dict(headline="Heavy snow and freezing fog",
             summary="Heavy snow and freezing fog, -8°C, moderate wind from "
                     "the northwest at 22 km/h. Visibility is low: 800 m.",
             condition="snow", temperature=-8, wind_degrees=310,
             details={"Visibility": "800 m",
                      "Sky": "Sky hidden from view; you can see about 90 m "
                             "straight up"}),
        id="heavy-snow-and-freezing-fog"),
    pytest.param(
        "EGLL 300720Z AUTO 20009KT 9999 NCD 09/09 Q1023 NOSIG",
        dict(headline="Clear skies",
             summary="Clear skies, 9°C, light wind from the south at 17 km/h.",
             condition="clear", temperature=9, wind_degrees=200,
             details={"Visibility": "10 km or more",
                      "Air pressure": "1023 hPa"},
             notes=["Reported by an automated weather station."],
             outlook=["No significant change expected in the next 2 hours."]),
        id="international-report-in-hpa"),
    pytest.param(
        "UUEE 300700Z 26005MPS 9999 BKN038 M05/M07 Q1037 NOSIG",
        dict(headline="Mostly cloudy",
             summary="Mostly cloudy skies, -5°C, light wind from the west "
                     "at 18 km/h.",
             condition="cloudy", temperature=-5, wind_degrees=260,
             details={"Sky": "Broken clouds (mostly covered) at 1,160 m",
                      "Air pressure": "1037 hPa"},
             outlook=["No significant change expected in the next 2 hours."]),
        id="wind-in-metres-per-second"),
    pytest.param(
        "ENGM 011950Z 28035G55KT 9999 SCT020 05/01 Q0985",
        dict(headline="Partly cloudy",
             summary="Partly cloudy skies, 5°C, very strong wind from the "
                     "west at 65 km/h, gusting to 102 km/h.",
             condition="partly", temperature=5, wind_degrees=280,
             details={"Air pressure": "985 hPa"}),
        id="gale-force-wind"),
    pytest.param(
        "KSEA 020053Z 00000KT 10SM FEW250 12/08 A3010",
        dict(headline="Mostly clear",
             summary="Mostly clear, 12°C, calm winds.",
             condition="partly", temperature=12, wind_degrees=None,
             details={"Wind": "Calm"}),
        id="calm-wind"),
    pytest.param(
        "VIDP 300700Z 24003KT 160V330 1900 R28/P2000 HZ NSC 23/12 Q1022 "
        "NOSIG",
        dict(headline="Haze",
             summary="Haze, 23°C, light wind from the southwest at 6 km/h. "
                     "Visibility is low: 1.9 km.",
             condition="fog", temperature=23, wind_degrees=240,
             details={"Wind": "Light wind from the southwest at 6 km/h, "
                              "direction varying between south and northwest",
                      "Runway visibility": "Runway 28: more than 2,000 m"},
             outlook=["No significant change expected in the next 2 hours."]),
        id="haze-with-low-visibility"),
    pytest.param(
        "KXXX 020000Z AUTO /////KT //// ////// ///// Q////",
        dict(headline="Sky conditions not reported",
             summary="This report has very little weather data.",
             condition="unknown", temperature=None, wind_degrees=None,
             details={},
             notes=["Reported by an automated weather station."]),
        id="station-reporting-no-data"),
]


@pytest.mark.parametrize("reading, expected", SCENARIOS)
def test_reading_is_interpreted(lookup, reading, expected):
    result = lookup(reading)
    report = result.context["report"]

    assert result.response.status_code == 200
    assert report.headline == expected["headline"]
    assert report.summary == expected["summary"]
    assert report.condition == expected["condition"]
    assert report.temperature_c == expected["temperature"]
    assert report.wind_degrees == expected["wind_degrees"]
    details = dict(report.details)
    for label, value in expected["details"].items():
        assert details[label] == value
    assert report.notes == expected.get("notes", [])
    assert report.outlook == expected.get("outlook", [])
    assert report.undecoded == []


@pytest.mark.parametrize("reading, expected", SCENARIOS)
def test_interpretation_reaches_the_page(lookup, reading, expected):
    page = lookup(reading).page

    assert escape(expected["summary"]) in page
    assert 'class="current {}'.format(expected["condition"]) in page
    for value in expected["details"].values():
        for part in value.split("; "):
            assert escape(part) in page
    if expected["temperature"] is None:
        assert 'class="temp"' not in page
    else:
        assert "{}°C".format(expected["temperature"]) in page
    assert ("Compass showing wind direction" in page) is (
        expected["wind_degrees"] is not None)


@pytest.mark.parametrize("reading, expected", SCENARIOS)
def test_page_uses_only_metric_units(lookup, reading, expected):
    page = lookup(reading).page
    for imperial in ("mph", "°F", "inHg", " mile", " ft"):
        assert imperial not in page


def test_wind_arrow_points_where_the_wind_blows_to(lookup):
    # Wind from 220 degrees blows toward 040 degrees (180 degrees round).
    page = lookup("KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008").page
    assert "rotate(40 32 32)" in page


def test_forecast_is_shown_separately_from_current_weather(lookup):
    result = lookup("EDDF 010000Z 24005KT 9999 FEW030 10/05 Q1015 "
                    "TEMPO FM0100 TL0200 3000 +TSRA BKN010CB")
    report = result.context["report"]

    assert report.headline == "Mostly clear"
    assert "Weather" not in dict(report.details)
    assert "Next couple of hours" in result.page
    assert "Temporarily from 01:00 UTC until 02:00 UTC" in result.page
    assert "thunderstorm with heavy rain" in result.page


def test_corrected_report_is_flagged(lookup):
    result = lookup("METAR KJFK 020051Z COR 18010KT 10SM FEW040 10/02 A3015")
    assert "This is a corrected report." in result.page


def test_untranslated_groups_are_listed_not_hidden(lookup):
    result = lookup("KXXX 020000Z 10SM CLR 20/10 A3000 BANANA")
    assert result.context["report"].undecoded == ["BANANA"]
    assert "Parts we could not translate: BANANA" in result.page


def test_original_metar_is_shown(lookup):
    reading = "KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008"
    result = lookup(reading)
    assert "Show the original METAR" in result.page
    assert "<pre>{}</pre>".format(reading) in result.page


def test_markup_in_weather_data_is_escaped(lookup):
    result = lookup("KXXX 020000Z <script>alert(1)</script> 10SM CLR 20/10",
                    name="<b>Evil Airport</b>")
    assert "<script>" not in result.page
    assert "&lt;script&gt;" in result.page
    assert "<b>Evil" not in result.page
    assert "&lt;b&gt;Evil Airport" in result.page


# --- the page around the report --------------------------------------------

def test_report_shows_airport_and_age(lookup):
    result = lookup("KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008",
                    name="Kansas City Intl, MO, US", age_minutes=10)
    assert "Kansas City Intl, MO, US" in result.page
    assert "Observed 10 minutes ago" in result.page
    assert "Latest report" in result.page
    assert "This report is old" not in result.page
    assert result.context["age"]["stale"] is False


def test_old_report_is_flagged(lookup):
    result = lookup("KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008",
                    age_minutes=3 * 60)
    assert "Observed 3 hours ago" in result.page
    assert "Outdated" in result.page
    assert "This report is old" in result.page


def test_report_without_a_time_omits_the_age(lookup):
    result = lookup("KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008",
                    age_minutes=None)
    assert result.response.status_code == 200
    assert result.context["age"] is None
    assert "Observed" not in result.page


def test_airport_code_is_the_title_when_the_name_is_unknown(lookup):
    result = lookup("KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008", name=None)
    assert "<h1>KMCI</h1>" in result.page


@pytest.mark.parametrize("is_dark", [True, False])
def test_night_styling_follows_the_daylight_check(
        lookup, monkeypatch, is_dark):
    calls = []

    def fake_is_night(latitude, longitude, observed_at):
        calls.append((latitude, longitude, observed_at))
        return is_dark

    monkeypatch.setattr(app_module, "is_night", fake_is_night)
    result = lookup("KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008",
                    lat=39.3, lon=-94.7)

    # The airport's position and observation time are what get passed on.
    assert calls == [(39.3, -94.7, result.context["observation"].observed_at)]
    assert result.context["night"] is is_dark
    assert ("current clear night" in result.page) is is_dark


# --- what the visitor typed ------------------------------------------------

READING = "KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008"


@pytest.mark.parametrize("typed", ["KMCI", "kmci", "  kMci  "])
def test_code_is_normalised_before_lookup(lookup, weather, typed):
    lookup(READING, query=typed)
    assert weather.codes == ["KMCI"]


def test_three_letter_code_is_read_as_a_us_airport(lookup, weather):
    result = lookup(READING, query="mci")
    assert weather.codes == ["KMCI"]
    assert result.context["assumed_us"] is True
    assert "We read “MCI” as the US airport KMCI." in result.page


def test_spaces_around_the_code_are_ignored(lookup, weather):
    # The code is still found if it is padded, and the page treats it as the
    # 3-letter entry it is, rather than counting the spaces.
    result = lookup(READING, query="  mci  ")
    assert weather.codes == ["KMCI"]
    assert result.context["query"] == "mci"
    assert result.context["assumed_us"] is True
    assert 'value="mci"' in result.page


def test_four_letter_code_is_not_second_guessed(lookup):
    result = lookup(READING, query="KMCI")
    assert result.context["assumed_us"] is False
    assert "We read" not in result.page


def test_search_box_keeps_what_was_typed(lookup):
    assert 'value="mci"' in lookup(READING, query="mci").page


@pytest.mark.parametrize("typed", [
    "", "   ", "AB", "KMCI,KSFO", "K!CI", "TOOLONG", "A" * 10000,
    "<script>alert(1)</script>"])
def test_invalid_codes_are_rejected_without_a_lookup(lookup, weather, typed):
    result = lookup(READING, query=typed)

    assert result.response.status_code == 400
    assert "Please enter an airport code" in result.page
    assert "report" not in result.context
    assert weather.codes == []
    assert "<script>" not in result.page


def test_invalid_code_is_echoed_safely(lookup):
    page = lookup(READING, query="<script>").page
    assert 'value="&lt;script&gt;"' in page


# --- the weather service failing -------------------------------------------

class RateLimited(WeatherError):
    """A made-up failure, to show that app.py honours any error's status."""
    status = 429


@pytest.mark.parametrize("error, status, message", [
    (NotFoundError("No current weather report was found for ZZZZ."), 404,
     "No current weather report was found for ZZZZ."),
    (ServiceError("The weather service is not responding properly."), 502,
     "The weather service is not responding properly."),
    (RateLimited("Too many requests. Please wait."), 429,
     "Too many requests. Please wait."),
])
def test_service_errors_become_friendly_pages(
        lookup, error, status, message):
    result = lookup(error)

    assert result.response.status_code == status
    assert message in result.page
    assert result.context["error"] == message
    assert "report" not in result.context
    assert "Show the original METAR" not in result.page


# --- other behaviour of the app --------------------------------------------

def test_home_page_makes_no_lookup(client, weather, rendered):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Airport code" in response.data
    assert weather.codes == []
    assert rendered[-1]["query"] == ""
    assert "report" not in rendered[-1]


def test_empty_code_is_not_the_same_as_no_code(client, weather):
    # "?code=" means the visitor pressed search with nothing typed.
    assert client.get("/?code=").status_code == 400
    assert client.get("/").status_code == 200


def test_only_get_is_allowed(client):
    assert client.post("/", data={"code": "KMCI"}).status_code == 405


def test_unknown_pages_are_not_found(client):
    assert client.get("/nothing-here").status_code == 404


def test_stylesheet_is_served(client):
    response = client.get("/static/style.css")
    assert response.status_code == 200
    assert response.mimetype == "text/css"


# --- describe_age ----------------------------------------------------------

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("minutes_old, ago, stale", [
    (0, "just now", False),
    (1, "1 minute ago", False),
    (2, "2 minutes ago", False),
    (59, "59 minutes ago", False),
    (60, "1 hour ago", False),
    (119, "1 hour ago", False),
    (STALE_AFTER_MINUTES, "2 hours ago", False),
    (STALE_AFTER_MINUTES + 1, "2 hours ago", True),
    (5 * 60, "5 hours ago", True),
    (-5, "just now", False),  # a clock slightly behind the station's
])
def test_describe_age(minutes_old, ago, stale):
    age = describe_age(NOW - timedelta(minutes=minutes_old), NOW)
    assert age["ago"] == ago
    assert age["stale"] is stale


def test_describe_age_under_a_minute_is_just_now():
    assert describe_age(NOW - timedelta(seconds=45), NOW)["ago"] == "just now"


def test_describe_age_formats_the_observation_time():
    observed = datetime(2026, 11, 30, 6, 53, tzinfo=timezone.utc)
    assert describe_age(observed, NOW)["utc"] == "30 Nov 2026, 06:53 UTC"


def test_describe_age_without_a_time():
    assert describe_age(None) is None


def test_describe_age_uses_the_current_time_by_default():
    assert describe_age(minutes_ago(5))["ago"] == "5 minutes ago"


# --- setting up the app ----------------------------------------------------

def test_create_app_builds_independent_apps():
    first, second = create_app(), create_app()
    assert isinstance(first, Flask)
    assert first is not second


def test_the_importable_app_has_only_the_expected_routes():
    routes = {rule.rule for rule in app_module.app.url_map.iter_rules()}
    assert routes == {"/", "/static/<path:filename>"}


def test_debug_mode_is_off_by_default():
    assert app_module.app.debug is False


def run_as_script(monkeypatch, port=None):
    """Run app.py as "python app.py" would, and return how it started Flask."""
    started = []
    monkeypatch.setattr(Flask, "run",
                        lambda self, **options: started.append(options))
    if port is None:
        monkeypatch.delenv("PORT", raising=False)
    else:
        monkeypatch.setenv("PORT", port)
    runpy.run_path(str(Path(app_module.__file__)), run_name="__main__")
    return started


def test_running_the_script_uses_port_5001_by_default(monkeypatch):
    assert run_as_script(monkeypatch) == [{"port": 5001}]


def test_running_the_script_honours_the_port_variable(monkeypatch):
    assert run_as_script(monkeypatch, port="8000") == [{"port": 8000}]


def test_importing_the_module_does_not_start_a_server(monkeypatch):
    started = []
    monkeypatch.setattr(Flask, "run",
                        lambda self, **options: started.append(options))
    runpy.run_path(str(Path(app_module.__file__)), run_name="not_main")
    assert started == []
