# METAR Reader — Tracker

## Goal
Type an airport code, receive a friendly, readable weather report.

## Status
First version complete (redesigned interface, metric units) and published to
<https://github.com/DeepCloudmosphere/METAR_WEB_APP>.

| # | Task | Status |
|---|------|--------|
| 1 | Check environment and the weather service | Done |
| 2 | Project setup (virtual environment, dependencies) | Done |
| 3 | Fetch METAR data from the service | Done |
| 4 | Decode METAR into plain English | Done |
| 5 | Web page (search box and report) | Done |
| 6 | Tests (examples and live data) | Done |
| 7 | Run the app end to end | Done |
| 8 | README | Done |
| 9 | Professional UI redesign | Done |
| 10 | Switch to metric units | Done |
| 11 | Git repository and initial commit | Done |
| 12 | Comments in `app.py` and README for GitHub | Done |
| 13 | Publish to GitHub (`METAR_WEB_APP`) | Done |
| 14 | Unit tests for `app.py` using mock METAR readings | Done |

## Log

### 2026-11-30
- Project folder was empty. Python 3.9.6 is installed; Flask was not.
- Service: `https://aviationweather.gov/api/site/metar?ids=KMCI`
  - Valid code: returns the raw METAR as plain text.
  - Unknown code (`ZZZZ`) or 3-letter code (`MCI`): empty `204` response.
  - Empty or malformed code: `400` error.
  - Adding `&format=json` also returns airport name and observation time.
- Created `.venv` and installed Flask, requests and pytest.
- Wrote `weather_service.py`, `metar_decoder.py`, `app.py`, the page and styles.
- First test run: 61 passed.
- Ran the decoder on 4,997 live worldwide reports: no crashes, 99.26% fully read.
- Fixed problems that run exposed:
  - A trailing `///` filler could erase the temperature.
  - Missing-value markers (`M`, `RE//`, `////SM` and others) showed as untranslated.
  - Storm clouds with no height (`///CB`) were not read.
  - Awkward wording ("drizzle and rain and mist").
  - Vague headline when a station reports no sky data.
- Retest: 71 passed. Same live reports: 99.86% fully read, no temperature mismatches.
- Ran the app against the live service (US, UK, Japan, India, Alaska, bad codes)
  and checked a screenshot of the KMCI page.
- Wrote `README.md`.
- Started the app locally on port 5001.
- Redesigned the interface: navigation bar, hero search, "How it works" and
  popular airports on the home page, weather icons, wind compass, detail cards,
  footer and mobile layout.
- Added `daylight.py` (sun or moon icon) and tests for the new features: 96 passed.
- Checked screenshots (desktop, dark mode, mobile) and fixed a gap in the
  detail cards and the headline wrapping.
- Switched all readings to metric (°C, km/h, km or m, hPa): 102 tests passed,
  and 4,997 live reports produced no imperial units.

### 2026-12-01
- Created the Git repository and made the initial commit.
- Preparing a public release: added comments and docstrings to `app.py` and
  rewrote `README.md` with installation and usage instructions for GitHub.
- Confirmed `app.py` behaves as before (only comments and docstrings changed).
- Tested the install steps on clean copies with Python 3.9.6 and 3.13.9 on
  macOS: 102 tests passed on both. Windows and Linux steps are untested.
- Set the README clone address to `DeepCloudmosphere/METAR_WEB_APP`.
- Created the `METAR_WEB_APP` repository on GitHub and pushed `main`.
- Removed co-author lines from the commit messages and force-pushed `main`.
  File contents were unchanged.

### 2026-12-02
- Wrote unit tests for `app.py` (`tests/test_app.py`). The weather service is
  replaced by a fake returning mock METAR readings; the real decoder and
  templates are used, so each reading is checked from raw text to the page.
  - 10 mock readings (clear night, rain, thunderstorm, snow and fog, gale,
    calm, haze, metres per second, hPa, missing data), each checked for
    headline, summary, icon type, temperature, wind, details and notes.
  - Also covered: report age and out-of-date flag, the day or night
    check, code cleanup, invalid codes, service errors, escaping of unsafe text,
    the port setting and the routes.
- Moved the weather service tests to `tests/test_weather_service.py` and
  added `pytest.ini` so a plain `pytest` also works.
- Result: 190 tests pass. `app.py` is 100% covered (lines and branches).
- Checked the tests by breaking `app.py` on purpose in a scratch copy. 11 of
  12 deliberate bugs were caught at first; the miss (spaces around the typed
  code) led to a new test, and all 12 are now caught.
- Expanded the README testing section: how to run all, one or some tests, what
  each test file covers, how the mock readings work and how to add one,
  how to measure coverage, and what the tests do not cover. Every command
  in it was run first to confirm it works.
- Committed and pushed the new tests, `pytest.ini` and README changes.
- Open: choose a license.

## Decisions
- Decode the raw METAR text ourselves; use the JSON only to get the raw text,
  airport name, time and location.
- No external fonts, icon libraries or CSS frameworks; icons are inline SVG.
- Wind is described by where it comes *from*, which is what METAR reports.
- Metric units only: °C, km/h, km or m, hPa (requested by the user, replacing
  the earlier °F and mph).
- A 3-letter code is treated as a US airport (`MCI` → `KMCI`).
- Forecast groups (`TEMPO`, `BECMG`, `NOSIG`) are shown separately from current weather.
- Port 5001, because macOS uses port 5000.

## Known limits
- Most remarks (after `RMK`) and runway surface condition groups are not translated.
- Times are in UTC only.
- Day or night (icon only) is approximate near sunrise and sunset.
- 3-letter codes do not work for Alaska, Hawaii or outside the US.
- Runs on Flask's development server, for local use only.

## Ideas for later (not started)
- Search by city or airport name.
- Show the airport's local time.
- Deploy online.
