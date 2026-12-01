"""METAR Reader: a small Flask app that explains airport weather reports.

A visitor types an airport code, the app fetches the latest METAR (a coded
aviation weather report) and shows it in plain English.

The work is split across modules so that each one can be tested on its own:

    app.py              Web routes and page rendering (this file)
    weather_service.py  Validates airport codes and downloads reports
    metar_decoder.py    Translates a raw METAR into plain English
    daylight.py         Decides whether it is night at the airport

Usage:
    python app.py

Then open http://127.0.0.1:5001. Set the PORT environment variable to use a
different port.
"""
import os
from datetime import datetime, timezone
from typing import Optional

from flask import Flask, render_template, request

from daylight import is_night
from metar_decoder import decode_metar
from weather_service import WeatherError, fetch_metar, normalize_code

# Reports are normally issued at least hourly, so one older than this many
# minutes is flagged on the page as outdated.
STALE_AFTER_MINUTES = 120


def describe_age(observed_at: Optional[datetime],
                 now: Optional[datetime] = None) -> Optional[dict]:
    """Say when a report was observed and whether it is out of date.

    Args:
        observed_at: Time of the observation, as a timezone-aware datetime,
            or None if the weather service did not supply one.
        now: The current time. Defaults to the present; tests pass a fixed
            value so that their results do not depend on the clock.

    Returns:
        None if ``observed_at`` is None. Otherwise a dictionary with:
            "ago":   relative age, for example "5 minutes ago"
            "utc":   the observation time formatted in UTC
            "stale": True if older than ``STALE_AFTER_MINUTES``
    """
    if observed_at is None:
        return None

    now = now or datetime.now(timezone.utc)
    # Clamp to zero in case this computer's clock is behind the station's.
    minutes = max(0, int((now - observed_at).total_seconds() // 60))

    if minutes < 1:
        ago = "just now"
    elif minutes < 60:
        ago = "{} minute{} ago".format(minutes, "" if minutes == 1 else "s")
    else:
        # Whole hours are precise enough once a report is this old.
        hours = minutes // 60
        ago = "{} hour{} ago".format(hours, "" if hours == 1 else "s")

    return {
        "ago": ago,
        "utc": observed_at.strftime("%d %b %Y, %H:%M UTC"),
        "stale": minutes > STALE_AFTER_MINUTES,
    }


def create_app() -> Flask:
    """Build and configure the Flask application.

    Using a factory function keeps setup in one place and lets callers create
    a fresh application when they need one.

    Returns:
        The configured Flask application.
    """
    app = Flask(__name__)

    @app.route("/")
    def index():
        """Show the home page, or the weather report for ``?code=XXXX``.

        The search form uses GET, so every report has its own address that can
        be bookmarked or shared.

        Returns:
            The rendered page. If the report cannot be shown, the page carries
            an error message and a matching HTTP status: 400 for an invalid
            code, 404 if there is no report, or 502 if the weather service
            fails.
        """
        query = request.args.get("code")

        # No "code" parameter at all means a first visit. An empty value is
        # different: it falls through and is reported as an invalid code.
        if query is None:
            return render_template("index.html", query="")

        query = query.strip()
        try:
            # Validate before making any request to the outside service.
            code = normalize_code(query)
            observation = fetch_metar(code)
        except WeatherError as error:
            # WeatherError messages are written to be shown to visitors.
            return render_template(
                "index.html", query=query, error=str(error)), error.status

        # Jinja escapes these values automatically, which protects the page
        # against HTML injection from user input or the weather service.
        return render_template(
            "index.html",
            query=query,
            observation=observation,
            report=decode_metar(observation.raw),
            age=describe_age(observation.observed_at),
            # A 3-letter entry was given a "K" prefix; the page says so.
            assumed_us=len(query) == 3,
            night=is_night(observation.latitude, observation.longitude,
                           observation.observed_at),
        )

    return app


# Created at import time so that tests and WSGI servers can use "app:app".
app = create_app()

if __name__ == "__main__":
    # Port 5000 is used by AirPlay Receiver on macOS, so default to 5001.
    # app.run() starts Flask's development server, which is meant for local
    # use only. Debug mode stays off because its debugger can execute code.
    app.run(port=int(os.environ.get("PORT", 5001)))
