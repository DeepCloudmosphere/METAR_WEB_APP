"""Turn a raw METAR string into plain English.

A METAR is a list of space-separated groups, for example:

    METAR KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008 RMK AO2 T10061022

Each ``_parse_*`` function below recognises one kind of group. Anything that is
not recognised is kept in ``Report.undecoded`` so that nothing is silently lost.

All results use metric units: °C, km/h, km or m, and hPa.

Note: wind direction in a METAR is where the wind blows *from*.
"""
import math
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

COMPASS = ["north", "northeast", "east", "southeast",
           "south", "southwest", "west", "northwest"]
COMPASS_SHORT = {"N": "north", "NE": "northeast", "E": "east", "SE": "southeast",
                 "S": "south", "SW": "southwest", "W": "west", "NW": "northwest"}

KMH_PER_UNIT = {"KT": 1.852, "MPS": 3.6, "KMH": 1.0}
METERS_PER_MILE = 1609.344
METERS_PER_FOOT = 0.3048

PRECIPITATION = {
    "DZ": "drizzle", "RA": "rain", "SN": "snow", "SG": "snow grains",
    "IC": "ice crystals", "PL": "ice pellets", "GR": "hail",
    "GS": "small hail", "UP": "unidentified precipitation",
}
OTHER_WEATHER = {
    "BR": "mist", "FG": "fog", "FU": "smoke", "VA": "volcanic ash",
    "DU": "dust", "SA": "blowing sand", "HZ": "haze", "PY": "spray",
    "PO": "dust whirls", "SQ": "squalls", "FC": "funnel cloud",
    "SS": "sandstorm", "DS": "dust storm",
}

# Cloud cover codes, ordered from least to most cloud.
COVER_ORDER = ["FEW", "SCT", "BKN", "OVC"]
COVER_HEADLINE = {"FEW": "mostly clear", "SCT": "partly cloudy",
                  "BKN": "mostly cloudy", "OVC": "overcast"}
COVER_DETAIL = {"FEW": "A few clouds", "SCT": "Scattered clouds",
                "BKN": "Broken clouds (mostly covered)",
                "OVC": "Overcast (fully covered)"}
CLEAR_CODES = {
    "CLR": ("clear skies", "No clouds detected below 3,700 m"),
    "SKC": ("clear skies", "Sky clear"),
    "NCD": ("clear skies", "No clouds detected"),
    "NSC": ("no significant clouds", "No significant clouds"),
}

WIND_RE = re.compile(
    r"^(\d{3}|VRB|///)(P?\d{2,3}|//)(?:G(P?\d{2,3}|//))?(KT|MPS|KMH)$")
WIND_RANGE_RE = re.compile(r"^(\d{3})V(\d{3})$")
VIS_MILES_RE = re.compile(r"^([PM])?(\d+ \d+/\d+|\d+/\d+|\d+)SM$")
VIS_METERS_RE = re.compile(r"^(\d{4})(NDV)?$")
VIS_DIRECTION_RE = re.compile(r"^(\d{4})(N|NE|E|SE|S|SW|W|NW)$")
VIS_KM_RE = re.compile(r"^(\d{1,2})KM$")
RVR_RE = re.compile(
    r"^R(\d{2}[LCR]?)/([PM])?(\d{4})(?:V([PM])?(\d{4}))?(FT)?/?([UDN])?$")
WEATHER_RE = re.compile(
    r"^(\+|-|VC)?(MI|PR|BC|DR|BL|SH|TS|FZ)?"
    r"((?:DZ|RA|SN|SG|IC|PL|GR|GS|UP)*)"
    r"((?:BR|FG|FU|VA|DU|SA|HZ|PY|PO|SQ|FC|SS|DS)*)$")
CLOUD_RE = re.compile(r"^(FEW|SCT|BKN|OVC|///)(\d{3}|///)(CB|TCU|///)?$")
STORM_CLOUD_RE = re.compile(r"^/{3}(CB|TCU)$")
VERTICAL_VIS_RE = re.compile(r"^VV(\d{3}|///)$")
TEMP_RE = re.compile(r"^(M?\d{2}|//|XX)/(M?\d{2}|//|XX)?$")
PRECISE_TEMP_RE = re.compile(r"^T([01])(\d{3})(?:([01])(\d{3}))?$")
PRESSURE_RE = re.compile(r"^([AQ])(\d{4})$")
TREND_TIME_RE = re.compile(r"^(FM|TL|AT)(\d{2})(\d{2})$")

# Groups that matter to pilots or military users but not to a general reader.
IGNORED_RE = re.compile(
    r"^(\$|=|/+|[AQ]////|MM?|////SM|///V///|RE//|R/+|"    # missing values
    r"R\d{2}[LCR]?/[\d/A-Z]{4,}|R/SNOCLO|SNOCLO|"      # runway surface state
    r"W(M?\d{2}|//)/([SH][\d/]+|//)|"                  # sea temperature/state
    r"(BLACK)?(BLU|WHT|GRN|YLO[12]?|AMB|RED)\+?)$"     # military colour codes
)


@dataclass
class Report:
    raw: str
    headline: str = "No weather data"
    summary: str = ""
    temperature_c: Optional[int] = None
    condition: str = "unknown"          # picks the icon on the web page
    wind_degrees: Optional[int] = None  # where the wind blows from
    details: List[Tuple[str, str]] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    outlook: List[str] = field(default_factory=list)
    undecoded: List[str] = field(default_factory=list)


@dataclass
class _Conditions:
    """Weather values collected from one section of a METAR."""
    wind: Optional[str] = None          # full sentence fragment
    wind_range: Optional[str] = None
    wind_degrees: Optional[int] = None
    visibility: Optional[str] = None
    visibility_km: Optional[float] = None
    weather: List[str] = field(default_factory=list)
    nearby: List[str] = field(default_factory=list)
    recent: List[str] = field(default_factory=list)
    no_significant_weather: bool = False
    clouds: List[str] = field(default_factory=list)
    cover: Optional[str] = None         # heaviest cloud cover code seen
    sky_phrase: Optional[str] = None    # used when there are no cloud layers
    temp_c: Optional[float] = None
    dew_c: Optional[float] = None
    pressure: Optional[str] = None
    runway: List[str] = field(default_factory=list)
    wind_shear: List[str] = field(default_factory=list)
    undecoded: List[str] = field(default_factory=list)


# --- small helpers ---------------------------------------------------------

def _round(value: float) -> int:
    """Round half up (Python's round() rounds halves to the nearest even)."""
    return int(math.floor(value + 0.5))


def _temperature_text(celsius: float) -> str:
    return "{}°C".format(_round(celsius))


def _distance(meters: float) -> str:
    """Show short distances in metres and longer ones in kilometres."""
    nearest_ten = _round(meters / 10) * 10
    if nearest_ten < 1000:
        return "{} m".format(nearest_ten)
    if meters >= 10000:
        return "{} km".format(_round(meters / 1000))
    return "{} km".format("{:.1f}".format(meters / 1000).rstrip("0").rstrip("."))


def _height(hundreds_of_feet: str) -> str:
    """Convert a METAR height (hundreds of feet) to metres."""
    meters = int(hundreds_of_feet) * 100 * METERS_PER_FOOT
    return "{:,} m".format(_round(meters / 10) * 10)


def _compass(degrees: int) -> str:
    return COMPASS[int((degrees + 22.5) // 45) % 8]


def _join(words: List[str]) -> str:
    if len(words) < 2:
        return "".join(words)
    return ", ".join(words[:-1]) + " and " + words[-1]


def _join_weather(phrases: List[str]) -> str:
    """Join weather phrases, avoiding "drizzle and rain and mist"."""
    if any(" and " in phrase for phrase in phrases):
        return " with ".join(phrases)
    return _join(phrases)


def _capitalise(text: str) -> str:
    return text[:1].upper() + text[1:]


# --- group parsers ---------------------------------------------------------

def _parse_wind(match: "re.Match") -> Optional[str]:
    direction, speed, gust, unit = match.groups()
    if speed == "//":
        return None

    over = speed.startswith("P")
    kmh = _round(int(speed.lstrip("P")) * KMH_PER_UNIT[unit])
    if kmh == 0:
        return "calm"

    if kmh <= 19:
        strength = "light wind"
    elif kmh <= 39:
        strength = "moderate wind"
    elif kmh <= 61:
        strength = "strong wind"
    else:
        strength = "very strong wind"

    if direction == "VRB":
        source = " from changing directions"
    elif direction == "///":
        source = ""
    else:
        source = " from the " + _compass(int(direction))

    text = "{}{} at {}{} km/h".format(
        strength, source, "more than " if over else "", kmh)
    if gust and gust != "//":
        gust_kmh = _round(int(gust.lstrip("P")) * KMH_PER_UNIT[unit])
        text += ", gusting to {} km/h".format(gust_kmh)
    return text


def _miles_value(text: str) -> float:
    total = 0.0
    for part in text.split():
        if "/" in part:
            top, bottom = part.split("/")
            total += int(top) / int(bottom) if int(bottom) else 0
        else:
            total += int(part)
    return total


def _parse_visibility_miles(match: "re.Match") -> Tuple[str, float]:
    """US stations report statute miles, so convert them."""
    qualifier, amount = match.groups()
    meters = _miles_value(amount) * METERS_PER_MILE
    text = _distance(meters)
    if qualifier == "M":
        text = "less than " + text
    elif qualifier == "P":
        text = "more than " + text
    elif amount.isdigit() and int(amount) >= 10:
        text += " or more"
    return text, meters / 1000


def _parse_visibility_meters(meters: int) -> Tuple[str, float]:
    if meters == 9999:
        return "10 km or more", 10.0
    if meters == 0:
        return "less than 50 m", 0.0
    return _distance(meters), meters / 1000


def _parse_rvr(match: "re.Match") -> str:
    runway, low_q, low, high_q, high, feet, trend = match.groups()
    def value(qualifier, number):
        prefix = {"P": "more than ", "M": "less than "}.get(qualifier, "")
        meters = int(number)
        if feet:
            meters = _round(meters * METERS_PER_FOOT / 10) * 10
        return "{}{:,} m".format(prefix, meters)

    text = "Runway {}: {}".format(runway, value(low_q, low))
    if high:
        text += " to " + value(high_q, high)
    text += {"U": ", improving", "D": ", worsening", "N": ", steady"}.get(trend, "")
    return text


def _parse_weather(match: "re.Match") -> Optional[str]:
    """Describe a present-weather group such as -SHRA, +TSRA or FZFG."""
    intensity, descriptor, precip_codes, other_codes = match.groups()
    if not (descriptor or precip_codes or other_codes):
        return None

    precip = _join([PRECIPITATION[c] for c in re.findall("..", precip_codes)])
    others = [OTHER_WEATHER[c] for c in re.findall("..", other_codes)]
    strength = {"-": "light ", "+": "heavy "}.get(intensity, "")

    if intensity == "+" and "FC" in other_codes:
        return "tornado or waterspout"

    # The subject is whatever the descriptor and intensity apply to.
    subject = precip or (others.pop(0) if others else "")

    if descriptor == "TS":
        phrase = "thunderstorm"
        if subject:
            phrase += " with " + strength + subject
        elif strength:
            phrase = strength + phrase
    elif descriptor == "SH":
        phrase = strength + (subject + " showers" if subject else "showers")
    else:
        prefix = {"MI": "shallow ", "PR": "partial ", "BC": "patches of ",
                  "DR": "low drifting ", "BL": "blowing ",
                  "FZ": "freezing "}.get(descriptor, "")
        if descriptor in ("BL", "DR") and subject.startswith("blowing "):
            subject = subject[len("blowing "):]
        phrase = strength + prefix + subject

    phrase = _join([phrase.strip()] + others)
    if intensity == "VC":
        phrase += " nearby"
    return phrase or None


def _parse_cloud(match: "re.Match", conditions: _Conditions) -> None:
    cover, height, kind = match.groups()
    kind_text = {"CB": " (thunderstorm clouds)",
                 "TCU": " (towering clouds)"}.get(kind, "")
    if cover == "///":
        if not kind_text:
            return
        label = "Clouds"
    else:
        label = COVER_DETAIL[cover]
        current = conditions.cover
        if current is None or COVER_ORDER.index(cover) > COVER_ORDER.index(current):
            conditions.cover = cover

    if height == "///":
        where = " at an unknown height"
    elif int(height) == 0:
        where = " near ground level"
    else:
        where = " at " + _height(height)
    conditions.clouds.append(label + where + kind_text)


def _temp_value(text: Optional[str]) -> Optional[float]:
    if not text or text in ("//", "XX"):
        return None
    return float(-int(text[1:]) if text.startswith("M") else int(text))


def _parse_conditions(tokens: List[str]) -> _Conditions:
    """Decode a run of weather groups (the main body or one forecast trend)."""
    c = _Conditions()
    i = 0
    while i < len(tokens):
        token = tokens[i]
        following = tokens[i + 1] if i + 1 < len(tokens) else ""
        i += 1

        # US visibility such as "1 1/2SM" is split across two tokens.
        if token.isdigit() and len(token) < 3 and re.match(r"^\d+/\d+SM$", following):
            token = token + " " + following
            i += 1

        # Wind shear: "WS R27", "WS RWY27" or "WS ALL RWY".
        if token == "WS":
            if following == "ALL":
                c.wind_shear.append("all runways")
                i += 2
            elif re.match(r"^(R|RWY)\d{2}[LCR]?$", following):
                c.wind_shear.append("runway " + re.sub(r"^(RWY|R)", "", following))
                i += 1
            else:
                c.wind_shear.append("near the airport")
            continue

        if WIND_RE.match(token):
            match = WIND_RE.match(token)
            c.wind = _parse_wind(match)
            if match.group(1).isdigit() and c.wind not in (None, "calm"):
                c.wind_degrees = int(match.group(1))
        elif WIND_RANGE_RE.match(token):
            start, end = WIND_RANGE_RE.match(token).groups()
            first, last = _compass(int(start)), _compass(int(end))
            if first != last:
                c.wind_range = "direction varying between {} and {}".format(first, last)
        elif token == "CAVOK":
            c.visibility, c.visibility_km = _parse_visibility_meters(9999)
            c.sky_phrase = "no significant clouds"
            c.clouds.append("No clouds below 1,500 m and no storm clouds")
        elif VIS_MILES_RE.match(token):
            c.visibility, c.visibility_km = _parse_visibility_miles(
                VIS_MILES_RE.match(token))
        elif VIS_METERS_RE.match(token):
            meters = int(VIS_METERS_RE.match(token).group(1))
            c.visibility, c.visibility_km = _parse_visibility_meters(meters)
        elif VIS_DIRECTION_RE.match(token):
            meters, direction = VIS_DIRECTION_RE.match(token).groups()
            low = "{} toward the {}".format(
                _distance(int(meters)), COMPASS_SHORT[direction])
            if c.visibility:
                c.visibility += ", but only " + low
            else:
                c.visibility = low
                c.visibility_km = int(meters) / 1000
        elif VIS_KM_RE.match(token):
            meters = int(VIS_KM_RE.match(token).group(1)) * 1000
            c.visibility = _distance(meters)
            c.visibility_km = meters / 1000
        elif RVR_RE.match(token):
            c.runway.append(_parse_rvr(RVR_RE.match(token)))
        elif token == "NSW":
            c.no_significant_weather = True
        elif token in CLEAR_CODES:
            c.sky_phrase, detail = CLEAR_CODES[token]
            c.clouds.append(detail)
        elif STORM_CLOUD_RE.match(token):
            c.clouds.append({"CB": "Thunderstorm clouds detected",
                             "TCU": "Towering clouds detected"}[token.lstrip("/")])
        elif CLOUD_RE.match(token):
            _parse_cloud(CLOUD_RE.match(token), c)
        elif VERTICAL_VIS_RE.match(token):
            height = VERTICAL_VIS_RE.match(token).group(1)
            c.sky_phrase = "sky hidden from view"
            detail = "Sky hidden from view"
            if height != "///":
                detail += "; you can see about {} straight up".format(
                    _height(height))
            c.clouds.append(detail)
        elif TEMP_RE.match(token):
            temp, dew = TEMP_RE.match(token).groups()
            # Keep the first real reading; later "///" fillers must not erase it.
            if c.temp_c is None and c.dew_c is None:
                c.temp_c, c.dew_c = _temp_value(temp), _temp_value(dew)
        elif PRESSURE_RE.match(token):
            unit, digits = PRESSURE_RE.match(token).groups()
            # "A" is hundredths of inches of mercury; "Q" is already hPa.
            hpa = int(digits) / 100 * 33.8639 if unit == "A" else int(digits)
            # Some stations send both; keep the first one.
            c.pressure = c.pressure or "{} hPa".format(_round(hpa))
        elif token.startswith("RE") and WEATHER_RE.match(token[2:]) and token[2:]:
            phrase = _parse_weather(WEATHER_RE.match(token[2:]))
            if phrase:
                c.recent.append(phrase)
        elif IGNORED_RE.match(token):
            continue
        elif WEATHER_RE.match(token) and _parse_weather(WEATHER_RE.match(token)):
            phrase = _parse_weather(WEATHER_RE.match(token))
            target = c.nearby if token.startswith("VC") else c.weather
            target.append(phrase)
        else:
            c.undecoded.append(token)
    return c


# --- assembling the report -------------------------------------------------

def _sky_phrase(c: _Conditions) -> Optional[str]:
    if c.cover:
        return COVER_HEADLINE[c.cover]
    return c.sky_phrase


def _headline(c: _Conditions) -> str:
    sky = _sky_phrase(c)
    parts = []
    if c.weather:
        parts.append(_join_weather(c.weather))
    elif sky:
        parts.append(sky)
    parts.extend(c.nearby)
    if parts:
        return _capitalise(", ".join(parts))
    return "Sky conditions not reported"


def _condition(c: _Conditions) -> str:
    """One word for the overall look of the weather."""
    weather = " ".join(c.weather)
    for condition, words in (
            ("storm", ("thunderstorm", "tornado", "funnel")),
            ("snow", ("snow", "ice ")),
            ("rain", ("rain", "drizzle", "shower", "hail", "precipitation")),
            ("fog", ("fog", "mist", "haze", "smoke", "dust", "sand", "ash"))):
        if any(word in weather for word in words):
            return condition
    if c.cover:
        return {"FEW": "partly", "SCT": "partly",
                "BKN": "cloudy", "OVC": "cloudy"}[c.cover]
    if c.sky_phrase == "sky hidden from view":
        return "fog"
    return "clear" if c.sky_phrase else "unknown"


def _summary(c: _Conditions) -> str:
    """One or two friendly sentences covering the most useful facts."""
    sky = _sky_phrase(c)
    parts = []
    if c.weather:
        text = _join_weather(c.weather)
        if sky in COVER_HEADLINE.values():
            joiner = " under " if " with " in text else " with "
            text += "{}{} skies".format(joiner, sky)
        parts.append(text)
    elif sky:
        parts.append(sky + " skies" if sky in COVER_HEADLINE.values()
                     and sky != "mostly clear" else sky)
    parts.extend(c.nearby)
    if c.temp_c is not None:
        parts.append(_temperature_text(c.temp_c))
    if c.wind == "calm":
        parts.append("calm winds")
    elif c.wind:
        parts.append(c.wind)

    sentences = []
    if parts:
        sentences.append(_capitalise(", ".join(parts)) + ".")
    if c.visibility and c.visibility_km is not None and c.visibility_km < 4.8:
        sentences.append("Visibility is low: {}.".format(c.visibility))
    return " ".join(sentences)


def _humidity(temp_c: float, dew_c: float) -> int:
    def saturation(t):
        return math.exp(17.625 * t / (243.04 + t))
    return min(100, _round(100 * saturation(dew_c) / saturation(temp_c)))


def _details(c: _Conditions) -> List[Tuple[str, str]]:
    rows = []
    if c.temp_c is not None:
        rows.append(("Temperature", _temperature_text(c.temp_c)))
    if c.dew_c is not None:
        text = _temperature_text(c.dew_c)
        if c.temp_c is not None:
            text += " · humidity about {}%".format(_humidity(c.temp_c, c.dew_c))
        rows.append(("Dew point", text))
    wind = [w for w in (c.wind, c.wind_range) if w]
    if wind:
        rows.append(("Wind", _capitalise(", ".join(wind))))
    if c.visibility:
        rows.append(("Visibility", _capitalise(c.visibility)))
    weather = c.weather + c.nearby
    if weather:
        rows.append(("Weather", _capitalise(", ".join(weather))))
    if c.clouds:
        rows.append(("Sky", "; ".join(c.clouds)))
    if c.pressure:
        rows.append(("Air pressure", c.pressure))
    if c.runway:
        rows.append(("Runway visibility", "; ".join(c.runway)))
    return rows


def _outlook(sections: List[List[str]]) -> Tuple[List[str], List[str]]:
    """Describe the short-term forecast groups (NOSIG, BECMG, TEMPO)."""
    lines, undecoded = [], []
    for section in sections:
        keyword, rest = section[0], section[1:]
        if keyword == "NOSIG":
            lines.append("No significant change expected in the next 2 hours.")
            undecoded.extend(rest)
            continue

        times, groups = [], []
        for token in rest:
            match = TREND_TIME_RE.match(token)
            if match:
                word = {"FM": "from", "TL": "until", "AT": "at"}[match.group(1)]
                times.append("{} {}:{} UTC".format(word, match.group(2), match.group(3)))
            else:
                groups.append(token)

        c = _parse_conditions(groups)
        changes = []
        if c.wind:
            changes.append("calm winds" if c.wind == "calm" else c.wind)
        if c.visibility:
            changes.append("visibility " + c.visibility)
        changes.extend(c.weather + c.nearby)
        if c.no_significant_weather:
            changes.append("no significant weather")
        if c.clouds:
            changes.extend(cloud[0].lower() + cloud[1:] for cloud in c.clouds)
        undecoded.extend(c.undecoded)
        if not changes:
            continue

        intro = "Temporarily" if keyword == "TEMPO" else "Changing"
        if times:
            intro += " " + " ".join(times)
        lines.append("{}: {}.".format(intro, "; ".join(changes)))
    return lines, undecoded


def decode_metar(raw: str) -> Report:
    """Decode one raw METAR (or SPECI) report."""
    report = Report(raw=raw.strip())
    tokens = report.raw.rstrip("=").split()

    # Header: report type, station, time and modifiers.
    if tokens and tokens[0] in ("METAR", "SPECI"):
        tokens.pop(0)
    if tokens and tokens[0] == "COR":
        report.notes.append("This is a corrected report.")
        tokens.pop(0)
    if tokens and re.match(r"^[A-Z][A-Z0-9]{3}$", tokens[0]):
        tokens.pop(0)
    if tokens and re.match(r"^\d{6}Z$", tokens[0]):
        tokens.pop(0)
    while tokens and re.match(r"^(AUTO|COR|CC[A-Z]|RTD|NIL)$", tokens[0]):
        modifier = tokens.pop(0)
        if modifier == "AUTO":
            report.notes.append("Reported by an automated weather station.")
        elif modifier == "NIL":
            report.summary = "The station did not send any weather data."
            return report
        elif modifier != "RTD":
            report.notes.append("This is a corrected report.")

    # Remarks follow RMK. Only the precise temperature is used from them.
    remarks = []
    if "RMK" in tokens:
        split = tokens.index("RMK")
        tokens, remarks = tokens[:split], tokens[split + 1:]

    # Forecast groups must not be mistaken for current conditions.
    trend_starts = [i for i, t in enumerate(tokens)
                    if t in ("NOSIG", "BECMG", "TEMPO")]
    body_end = trend_starts[0] if trend_starts else len(tokens)
    sections = [tokens[start:end] for start, end in
                zip(trend_starts, trend_starts[1:] + [len(tokens)])]

    c = _parse_conditions(tokens[:body_end])

    for remark in remarks:
        match = PRECISE_TEMP_RE.match(remark)
        if match:
            sign, value, dew_sign, dew_value = match.groups()
            c.temp_c = int(value) / 10 * (-1 if sign == "1" else 1)
            if dew_value:
                c.dew_c = int(dew_value) / 10 * (-1 if dew_sign == "1" else 1)

    report.headline = _headline(c)
    report.condition = _condition(c)
    report.wind_degrees = c.wind_degrees
    report.summary = _summary(c) or "This report has very little weather data."
    report.details = _details(c)
    if c.temp_c is not None:
        report.temperature_c = _round(c.temp_c)
    if c.recent:
        report.notes.append("Recently: {}.".format(", ".join(c.recent)))
    if c.wind_shear:
        report.notes.append("Wind shear (sudden wind change) reported: {}.".format(
            ", ".join(c.wind_shear)))
    report.outlook, trend_undecoded = _outlook(sections)
    report.undecoded = c.undecoded + trend_undecoded
    return report
