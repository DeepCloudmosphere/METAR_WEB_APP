# METAR Reader

A small web app that turns cryptic airport weather reports into plain English.

A [METAR](https://en.wikipedia.org/wiki/METAR) is the standard weather report
issued by airports. Type an airport code, and METAR Reader fetches the latest
report and explains it.

| The raw METAR | What you read |
|---------------|---------------|
| `KMCI 300653Z 22006KT 10SM CLR M01/M02 A3008` | Clear skies, -1°C, light wind from the southwest at 11 km/h. |

## Features

- Plain English summary of the current weather
- Details for wind, visibility, sky, humidity and air pressure
- Short-term outlook, when the report includes one
- Metric units: °C, km/h, km or m, and hPa
- Responsive design with light and dark modes
- Clear messages for unknown codes and service problems
- No API key or account needed

## Requirements

- Python 3.9 or newer
- [Git](https://git-scm.com/) (or download the project as a ZIP from GitHub)
- An internet connection, to fetch weather reports

## Installation

### 1. Get the code

```bash
git clone https://github.com/DeepCloudmosphere/METAR_WEB_APP.git
cd METAR_WEB_APP
```

### 2. Create a virtual environment

A virtual environment keeps this project's packages separate from the rest of
your system.

**macOS and Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt)**

```bat
py -m venv .venv
.venv\Scripts\activate.bat
```

### 3. Install the dependencies

```bash
python -m pip install -r requirements.txt
```

## Running the app

With the virtual environment activated:

```bash
python app.py
```

Open <http://127.0.0.1:5001> in your browser. Press `Ctrl+C` to stop the app.

The next time, you only need to activate the virtual environment (the second
command in step 2) and run `python app.py`.

### Using a different port

The default port is 5001. To change it:

```bash
# macOS and Linux
PORT=8000 python app.py
```

```powershell
# Windows (PowerShell)
$env:PORT = "8000"
python app.py
```

## Using the app

Enter an airport code and select **Get weather**.

| Code type | Example | Notes |
|-----------|---------|-------|
| 4-character ICAO code | `KMCI`, `EGLL`, `RJTT` | Works worldwide |
| 3-letter US code | `MCI` | Read as `KMCI`; continental US only |

Alaska, Hawaii and countries outside the US need the 4-letter code, such as
`PANC`, `PHNL` or `CYYZ`.

Each report has its own address, so you can bookmark it:
<http://127.0.0.1:5001/?code=EGLL>

### Reading the report

- **Wind direction** is where the wind comes *from*.
- **Times** are shown in UTC.
- **Units** are converted to metric when a station reports miles, feet or inches
  of mercury.
- The **original METAR** is available at the bottom of each report.

## Testing

The project uses [pytest](https://docs.pytest.org/). The tests do not need an
internet connection: they replace the weather service with **mock METAR
readings**, so results never depend on the real weather or on aviationweather.gov
being available.

### Running the tests

With the virtual environment activated:

```bash
python -m pytest
```

A successful run ends with a line such as `190 passed in 1.3s`. The exact count
changes as tests are added.

| Goal | Command |
|------|---------|
| Run one file | `python -m pytest tests/test_app.py` |
| Run one test | `python -m pytest "tests/test_app.py::test_describe_age"` |
| Run tests whose name contains a word | `python -m pytest -k thunderstorm` |
| List every test as it runs | `python -m pytest -v` |
| Stop at the first failure | `python -m pytest -x` |

### What is tested

| Test file | Tests | What it covers |
|-----------|-------|----------------|
| `tests/test_app.py` | 86 | The web app: mock readings through to the page, report age, code handling, error pages, escaping of unsafe text, routes and port setting |
| `tests/test_weather_service.py` | 22 | Code validation and downloading reports, including service failures |
| `tests/test_decoder.py` | 57 | The rules for translating each part of a METAR |
| `tests/test_ui.py` | 25 | Weather icons, wind direction and day or night |

The counts were correct when this was written and will change over time.

### How the app tests work

`tests/test_app.py` fakes only one thing: `fetch_metar`, the point where the app
asks the outside world for a report. Everything after that is real: code
validation, the METAR decoder, the page templates and error handling. A mock
METAR therefore has to come out as the right words on the page.

The mock readings live in a table called `SCENARIOS`. Each entry is a METAR and
what it should be turned into:

```python
pytest.param(
    "KSEA 020053Z 00000KT 10SM FEW250 12/08 A3010",
    dict(headline="Mostly clear",
         summary="Mostly clear, 12°C, calm winds.",
         condition="partly", temperature=12, wind_degrees=None,
         details={"Wind": "Calm"}),
    id="calm-wind"),
```

Each scenario is checked three ways: the decoded report is correct, the
words appear on the page, and only metric units are shown. The readings
currently cover clear, rainy, stormy, snowy, foggy, hazy, windy, calm and
no-data conditions, plus reports in knots, metres per second and hPa.

To add a case, add an entry to `SCENARIOS` and run the tests. Work out the
expected values from the METAR rules, not by copying what the app prints, or the
test will only confirm the app's mistakes.

### Checking test coverage

Coverage shows which lines the tests run. It is optional, so it is not in
`requirements.txt`:

```bash
python -m pip install pytest-cov
python -m pytest --cov=app --cov=weather_service --cov=metar_decoder --cov=daylight --cov-branch --cov-report=term-missing
```

| File | Coverage when last measured |
|------|-----------------------------|
| `app.py` | 100% |
| `weather_service.py` | 100% |
| `metar_decoder.py` | 92% |
| `daylight.py` | 90% |

Coverage only shows that a line ran, not that its result was checked. To test
the tests, the app code was deliberately broken in 12 ways and the suite caught
all of them.

### What the tests do not cover

- **The live service.** No test contacts aviationweather.gov. If the service
  changes its format, the tests keep passing, but the app can fail. Check by
  searching for an airport in the running app.
- **Some unusual readings** in `metar_decoder.py`: wind shear for a single
  runway, visibility given by direction or in kilometres, `NSW` (no
  significant weather), and clouds with no height.
- **Looks.** Appearance in different browsers is checked by hand.
- **Windows and Linux.** The tests were run on macOS only.

## Project structure

```text
.
├── app.py               Web routes and page rendering
├── weather_service.py   Validates airport codes and downloads reports
├── metar_decoder.py     Translates a METAR into plain English
├── daylight.py          Chooses between sun and moon icons
├── templates/           Page layout, report layout and icons
├── static/              Stylesheet and browser tab icon
├── tests/               Automated tests
├── pytest.ini           Test settings
├── requirements.txt     Python dependencies
└── tracker.md           Development log
```

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError: No module named 'flask'` | Activate the virtual environment, then install the dependencies. |
| `Address already in use` | Another program is using the port. [Choose a different port](#using-a-different-port). |
| PowerShell says running scripts is disabled | Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again. This applies to the current window only. |
| `NotOpenSSLWarning` on macOS | A warning from the `urllib3` library when using the built-in macOS Python. The app worked normally in testing. |
| "The weather service is not responding properly" | Check your internet connection and try again shortly. |

## Limitations

- Most remarks (after `RMK`) and runway surface condition groups are not
  translated.
- Search is by airport code only, not by city or airport name.
- The sun or moon icon is approximate near sunrise and sunset.
- `python app.py` starts Flask's development server, which is intended for local
  use. To host the app publicly, run it with a
  [production server](https://flask.palletsprojects.com/en/stable/deploying/).

## Data source

Weather reports come from the Aviation Weather Center at
[aviationweather.gov](https://aviationweather.gov/), using
`https://aviationweather.gov/api/site/metar?ids=KMCI`.

## Disclaimer

This project is for general information only. **Do not use it for flight
planning or any safety-related decision.** It is not affiliated with or endorsed
by the Aviation Weather Center or the National Weather Service.
