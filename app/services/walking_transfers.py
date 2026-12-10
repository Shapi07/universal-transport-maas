"""Pedestrian transfer estimates for timetable interchange points."""

from dataclasses import dataclass
import json
import logging
import math
import os
from pathlib import Path

import requests

from app.config import settings
from app.models import RouteSegment

ROUTING_URL = "https://routing.api.2gis.com/routing/7.0.0/global"
MAX_REQUESTS_PER_SEARCH = 4
LOGGER = logging.getLogger(__name__)
Point = tuple[float, float]


@dataclass(frozen=True)
class WalkEstimate:
    minutes: int
    source: str


def _normalized(value: str) -> str:
    return value.strip().casefold()


def _load_points() -> dict[tuple[str, str], Point]:
    path = os.getenv("DGIS_TRANSFER_POINTS_FILE")
    if not path:
        return {}
    try:
        with Path(path).open(encoding="utf-8-sig") as stream:
            stops = json.load(stream)
        points = {}
        for station, routes in stops.items():
            for route, coordinates in routes.items():
                lat, lon = coordinates
                if (type(lat) not in (int, float) or type(lon) not in (int, float)
                        or not -90 <= lat <= 90 or not -180 <= lon <= 180):
                    raise ValueError("Invalid transfer coordinates")
                points[_normalized(station), _normalized(route)] = (lat, lon)
        return points
    except (OSError, ValueError, TypeError, AttributeError):
        LOGGER.warning("Could not load 2GIS transfer points. Using timetable estimates.")
        return {}


def _route_seconds(api_key: str, origin: Point, destination: Point) -> float | None:
    points = [{"type": "walking", "lat": lat, "lon": lon} for lat, lon in (origin, destination)]
    try:
        response = requests.post(
            ROUTING_URL, params={"key": api_key}, timeout=(1, 1.5), allow_redirects=False,
            json={"transport": "walking", "points": points, "output": "detailed", "alternative": 0},
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return None

    if not isinstance(data, dict) or data.get("status") != "OK" or not isinstance(data.get("result"), list):
        return None
    durations = [
        duration for route in data["result"] if isinstance(route, dict)
        for duration in [route.get("total_duration")]
        if type(duration) in (int, float) and 0 < duration <= 86_400
    ]
    return min(durations, default=None)


def _estimated_minutes(origin: Point, destination: Point) -> float:
    lat_a, lon_a = map(math.radians, origin)
    lat_b, lon_b = map(math.radians, destination)
    haversine = (math.sin((lat_b - lat_a) / 2) ** 2
                 + math.cos(lat_a) * math.cos(lat_b) * math.sin((lon_b - lon_a) / 2) ** 2)
    metres = 12_742_000 * math.asin(math.sqrt(min(1, max(0, haversine))))
    return metres * 1.3 / 75


class WalkingTransfers:
    def __init__(self, *, heavy_luggage: bool = False, reduced_mobility: bool = False):
        self._key = os.getenv("DGIS_API_KEY", "").strip()
        self._points = _load_points()
        self._remaining_requests = MAX_REQUESTS_PER_SEARCH
        self._cache: dict[tuple[Point, Point], tuple[float, str]] = {}
        self._pace = (1.25 if heavy_luggage else 1) * (1.5 if reduced_mobility else 1)

    def minimum(self, arrival: RouteSegment, departure: RouteSegment) -> WalkEstimate:
        station = _normalized(arrival.destination)
        origin = self._points.get((station, _normalized(arrival.route_name)))
        destination = self._points.get((station, _normalized(departure.route_name)))
        floor = settings.default_connection_buffer_minutes
        if origin is None or destination is None or origin == destination:
            return WalkEstimate(math.ceil(floor * self._pace), "timetable estimate")

        pair = (origin, destination)
        if pair not in self._cache:
            seconds = None
            if self._key and self._remaining_requests:
                self._remaining_requests -= 1
                seconds = _route_seconds(self._key, origin, destination)
            if seconds is None:
                self._cache[pair] = (_estimated_minutes(origin, destination), "distance estimate")
            else:
                self._cache[pair] = (seconds / 60, "2GIS")
        minutes, source = self._cache[pair]
        return WalkEstimate(math.ceil(max(floor, minutes) * self._pace), source)
