"""METAR Reader: a small Flask app that explains airport weather reports."""
import os
from datetime import datetime, timezone
from typing import Optional

from flask import Flask, render_template, request

from daylight import is_night
from metar_decoder import decode_metar
from weather_service import WeatherError, fetch_metar, normalize_code

# Reports are normally issued at least hourly.
STALE_AFTER_MINUTES = 120


def describe_age(observed_at: Optional[datetime],
                 now: Optional[datetime] = None) -> Optional[dict]:
    """Say when a report was observed and whether it is out of date."""
    if observed_at is None:
        return None
    now = now or datetime.now(timezone.utc)
    minutes = max(0, int((now - observed_at).total_seconds() // 60))
    if minutes < 1:
        ago = "just now"
    elif minutes < 60:
        ago = "{} minute{} ago".format(minutes, "" if minutes == 1 else "s")
    else:
        hours = minutes // 60
        ago = "{} hour{} ago".format(hours, "" if hours == 1 else "s")
    return {
        "ago": ago,
        "utc": observed_at.strftime("%d %b %Y, %H:%M UTC"),
        "stale": minutes > STALE_AFTER_MINUTES,
    }


def create_app() -> Flask:
    app = Flask(__name__)

    @app.route("/")
    def index():
        query = request.args.get("code")
        if query is None:
            return render_template("index.html", query="")

        query = query.strip()
        try:
            code = normalize_code(query)
            observation = fetch_metar(code)
        except WeatherError as error:
            return render_template(
                "index.html", query=query, error=str(error)), error.status

        return render_template(
            "index.html",
            query=query,
            observation=observation,
            report=decode_metar(observation.raw),
            age=describe_age(observation.observed_at),
            assumed_us=len(query) == 3,
            night=is_night(observation.latitude, observation.longitude,
                           observation.observed_at),
        )

    return app


app = create_app()

if __name__ == "__main__":
    # Port 5000 is used by AirPlay Receiver on macOS, so default to 5001.
    app.run(port=int(os.environ.get("PORT", 5001)))
