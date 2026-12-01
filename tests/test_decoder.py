import pytest

from metar_decoder import decode_metar


def details(raw):
    return dict(decode_metar(raw).details)


def test_us_report():
    report = decode_metar(
        "METAR KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008 "
        "RMK AO2 SLP192 T10061022 $")
    assert report.headline == "Clear skies"
    assert report.summary == (
        "Clear skies, -1°C, light wind from the southwest at 11 km/h.")
    assert report.temperature_c == -1
    rows = dict(report.details)
    assert rows["Visibility"] == "16 km or more"
    assert rows["Air pressure"] == "1019 hPa"
    assert report.undecoded == []


def test_rain_and_mist():
    report = decode_metar(
        "METAR CYYZ 300700Z 12005KT 4SM -RA BR SCT005 OVC012 07/07 A2946")
    assert report.headline == "Light rain and mist"
    assert report.summary == (
        "Light rain and mist with overcast skies, 7°C, "
        "light wind from the southeast at 9 km/h.")
    assert "humidity about 100%" in dict(report.details)["Dew point"]


@pytest.mark.parametrize("group, expected", [
    ("-SHRA", "Light rain showers"),
    ("+TSRA", "Thunderstorm with heavy rain"),
    ("TS", "Thunderstorm"),
    ("VCSH", "Showers nearby"),
    ("FZFG", "Freezing fog"),
    ("-FZDZ", "Light freezing drizzle"),
    ("BCFG", "Patches of fog"),
    ("BLSN", "Blowing snow"),
    ("-RASN", "Light rain and snow"),
    ("+FC", "Tornado or waterspout"),
    ("HZ", "Haze"),
])
def test_weather_groups(group, expected):
    assert details("KXXX 010000Z " + group)["Weather"] == expected


@pytest.mark.parametrize("group, expected", [
    ("00000KT", "Calm"),
    ("VRB03KT", "Light wind from changing directions at 6 km/h"),
    ("36015G25KT", "Moderate wind from the north at 28 km/h, gusting to 46 km/h"),
    ("26005MPS", "Light wind from the west at 18 km/h"),
    ("090P99KT", "Very strong wind from the east at more than 183 km/h"),
])
def test_wind(group, expected):
    assert details("KXXX 010000Z " + group)["Wind"] == expected


def test_variable_wind_direction():
    assert details("EGLL 010000Z 20009KT 170V240")["Wind"].endswith(
        "direction varying between south and southwest")


@pytest.mark.parametrize("groups, expected", [
    ("10SM", "16 km or more"),
    ("4SM", "6.4 km"),
    ("P6SM", "More than 9.7 km"),
    ("1 1/2SM", "2.4 km"),
    ("M1/4SM", "Less than 400 m"),
    ("9999", "10 km or more"),
    ("4000", "4 km"),
    ("1900", "1.9 km"),
    ("0350", "350 m"),
    ("0050", "50 m"),
    ("0000", "Less than 50 m"),
])
def test_visibility(groups, expected):
    assert details("KXXX 010000Z " + groups)["Visibility"] == expected


def test_low_visibility_is_in_summary():
    assert "Visibility is low" in decode_metar("KXXX 010000Z 1/2SM FG").summary


def test_clouds_and_headline_uses_heaviest_cover():
    report = decode_metar("KSFO 010000Z FEW012 BKN023CB SCT039")
    assert report.headline == "Mostly cloudy"
    assert "at 700 m (thunderstorm clouds)" in dict(report.details)["Sky"]


def test_hidden_sky():
    assert decode_metar("KXXX 010000Z 1/4SM FG VV002").headline == "Fog"
    assert "60 m straight up" in details("KXXX 010000Z VV002")["Sky"]


def test_cavok():
    report = decode_metar("OMAA 300730Z 18006KT CAVOK 29/13 Q1019 NOSIG")
    assert report.headline == "No significant clouds"
    assert report.temperature_c == 29
    assert report.outlook == [
        "No significant change expected in the next 2 hours."]


def test_forecast_is_not_reported_as_current_weather():
    report = decode_metar(
        "EDDF 010000Z 24005KT 9999 FEW030 10/05 Q1015 "
        "TEMPO FM0100 TL0200 3000 +TSRA BKN010CB")
    assert report.headline == "Mostly clear"
    assert dict(report.details)["Visibility"] == "10 km or more"
    assert "Weather" not in dict(report.details)
    assert report.outlook[0].startswith(
        "Temporarily from 01:00 UTC until 02:00 UTC:")
    assert "thunderstorm with heavy rain" in report.outlook[0]


def test_remarks_are_not_read_as_weather():
    report = decode_metar("KXXX 010000Z 10SM CLR 20/10 A3000 RMK RAB15 TSNO")
    assert "Weather" not in dict(report.details)
    assert report.undecoded == []


def test_runway_visibility_and_runway_state():
    rows = details("VIDP 010000Z 1900 R28/P2000 R24L/520338 HZ")
    assert rows["Runway visibility"] == "Runway 28: more than 2,000 m"


def test_recent_weather_and_wind_shear():
    notes = decode_metar("EGLL 010000Z 9999 RERA WS ALL RWY").notes
    assert "Recently: rain." in notes
    assert "Wind shear (sudden wind change) reported: all runways." in notes


def test_missing_values_are_left_out():
    report = decode_metar("KXXX 010000Z AUTO /////KT //// ////// ///// Q////")
    assert report.details == []
    assert report.temperature_c is None
    assert report.headline == "Sky conditions not reported"


def test_nil_report():
    assert "did not send" in decode_metar("METAR KXXX 010000Z NIL").summary


def test_unknown_groups_are_kept():
    assert decode_metar("KXXX 010000Z BANANA").undecoded == ["BANANA"]


@pytest.mark.parametrize("raw", ["", "METAR", "garbage in garbage out", "1 1/0SM"])
def test_never_crashes_on_bad_input(raw):
    decode_metar(raw)


def test_trailing_filler_does_not_erase_temperature():
    report = decode_metar("ETGG 300720Z AUTO 3000 // ////// 02/02 Q1026 ///")
    assert report.temperature_c == 2


@pytest.mark.parametrize("group", [
    "M", "MM", "////SM", "///V///", "RE//", "R///////", "W08///"])
def test_missing_value_markers_are_ignored(group):
    assert decode_metar("KXXX 010000Z " + group).undecoded == []


def test_storm_clouds_without_height():
    assert details("FMEE 010000Z ///CB")["Sky"] == "Thunderstorm clouds detected"


def test_several_weather_phrases_read_naturally():
    report = decode_metar("EGLL 010000Z DZRA BR OVC005")
    assert report.headline == "Drizzle and rain with mist"
    assert report.summary == "Drizzle and rain with mist under overcast skies."


def test_feet_are_converted_to_metres():
    rows = details("KXXX 010000Z R27/1200V1800FT FEW120")
    assert rows["Runway visibility"] == "Runway 27: 370 m to 550 m"
    assert rows["Sky"] == "A few clouds at 3,660 m"


def test_no_imperial_units_in_output():
    report = decode_metar(
        "KXXX 010000Z 22015G25KT 1 1/2SM R27/1200FT CLR M01/M02 A3008 "
        "TEMPO 1/2SM VV002")
    text = " ".join([report.summary, str(report.details), str(report.outlook)])
    for unit in ("mph", "mile", " ft", "°F", "inHg"):
        assert unit not in text
