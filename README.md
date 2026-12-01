# METAR Reader

Type an airport code and get the current weather in plain English.

> Clear skies, -1°C, light wind from the southwest at 11 km/h.

## Run it

First time only:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Then:

```bash
.venv/bin/python app.py
```

Open <http://127.0.0.1:5001>. Stop the app with `Ctrl+C`.
To use another port: `PORT=8000 .venv/bin/python app.py`.

On the macOS built-in Python, a `NotOpenSSLWarning` may appear at startup. It
comes from the `urllib3` library and did not affect the app in testing.

## Airport codes

- Use the 4-character ICAO code: `KMCI`, `EGLL`, `RJTT`.
- A 3-letter code is treated as a continental US airport: `MCI` becomes `KMCI`.
- Alaska, Hawaii and other countries need the 4-letter code: `PANC`, `PHNL`, `CYYZ`.

## Tests

```bash
.venv/bin/python -m pytest
```

The tests run offline.

## Files

| File | Purpose |
|------|---------|
| `app.py` | Flask web app |
| `weather_service.py` | Fetches the METAR from aviationweather.gov |
| `metar_decoder.py` | Translates the METAR into plain English |
| `daylight.py` | Decides between sun and moon icons |
| `templates/` | The web page, report layout and icons |
| `static/` | Styling (light and dark) and the browser tab icon |
| `tests/` | Automated tests |
| `tracker.md` | Progress log |

## How to read the report

- **Units** are metric: °C, km/h, km or m, and hPa. Reports that use miles,
  feet or inches of mercury are converted.
- **Wind direction** is where the wind comes *from*.
- **Times** are in UTC.
- Pilot-only details (most remarks, runway surface condition) are not translated.
  The original METAR is always shown on the page.
- This app is not for flight planning.

Weather data: `https://aviationweather.gov/api/site/metar?ids=KMCI`
