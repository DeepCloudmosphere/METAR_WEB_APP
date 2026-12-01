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

## Running the tests

With the virtual environment activated:

```bash
python -m pytest
```

The tests do not need an internet connection.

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
