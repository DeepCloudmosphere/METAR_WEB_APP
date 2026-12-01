"""Work out whether it is dark at an airport, to choose a sun or moon icon."""
import math
from datetime import datetime
from typing import Optional

# The sun's height, in degrees, at sunrise and sunset.
HORIZON = -0.833


def is_night(latitude: Optional[float], longitude: Optional[float],
             when: Optional[datetime]) -> bool:
    """Approximate answer (within about 20 minutes of sunrise and sunset).

    ``when`` must be in UTC. Returns False if anything is unknown.
    """
    if not isinstance(latitude, (int, float)) or when is None:
        return False
    if not isinstance(longitude, (int, float)):
        return False

    day = when.timetuple().tm_yday
    tilt = math.radians(-23.44 * math.cos(2 * math.pi * (day + 10) / 365))
    hours = when.hour + when.minute / 60
    hour_angle = math.radians(hours * 15 + longitude - 180)
    lat = math.radians(latitude)
    height = (math.sin(lat) * math.sin(tilt)
              + math.cos(lat) * math.cos(tilt) * math.cos(hour_angle))
    return math.degrees(math.asin(max(-1.0, min(1.0, height)))) < HORIZON
