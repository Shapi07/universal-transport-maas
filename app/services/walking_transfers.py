"""Pedestrian transfer estimates for timetable interchange points using free OSRM + offline fallback."""

from dataclasses import dataclass
import json
import logging
import math
import os
from pathlib import Path

import requests

from app.config import settings
from app.models import RouteSegment

ROUTING_URL = "https://router.project-osrm.org/route/v1/foot"
INTERCITY_BOARDING_MINUTES = 30
MAX_REQUESTS_PER_SEARCH = 4
WALKING_SPEED_METERS_PER_MIN = 75.0
DETOUR_FACTOR = 1.3
LOGGER = logging.getLogger(__name__)
Point = tuple[float, float]

# Approximate demo stop centres (lat, lon), not surveyed interchange entrances.
DEFAULT_AKTOBE_COORDS: dict[str, Point] = {
    "central market": (50.2958, 57.1670),
    "aktobe station": (50.2812, 57.2116),
    "aktobe-2": (50.2645, 57.2320),
    "11th microdistrict": (50.2788, 57.1522),
    "batys-2": (50.2890, 57.1255),
    "abulkhair khan avenue": (50.2839, 57.1669),
    "aktobe airport": (50.2458, 57.2067),
}


@dataclass(frozen=True)
class WalkEstimate:
    minutes: int
    source: str
    distance_meters: int | None = None


def _normalized(value: str) -> str:
    return value.strip().casefold()


def _load_points() -> dict[tuple[str, str], Point]:
    path = os.getenv("OSRM_TRANSFER_POINTS_FILE") or os.getenv("TRANSFER_POINTS_FILE")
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
        LOGGER.warning("Could not load transfer points file. Using built-in Aktobe coordinates.")
        return {}


def _route_2gis(origin: Point, destination: Point):
    key = os.getenv("DGIS_ROUTING_KEY", "").strip()
    if not key or os.getenv("WALK_PROVIDER") != "2gis":
        return None
    points = [{"type": "stop", "lat": lat, "lon": lon} for lat, lon in (origin, destination)]
    try:
        response = requests.post(
            "https://routing.api.2gis.com/routing/7.0.0/global",
            params={"key": key}, json={"points": points, "transport": "walking"},
            timeout=(1, 1.5), allow_redirects=False,
        )
        if response.status_code != 200:
            return None
        data = response.json()
    except (requests.RequestException, ValueError):
        return None
    if not isinstance(data, dict) or data.get("type") != "result" or not isinstance(data.get("result"), list):
        return None
    for route in data["result"]:
        if isinstance(route, dict):
            values = route.get("total_duration"), route.get("total_distance")
            if all(type(v) in (int, float) and 0 < v <= 100000 for v in values):
                return values
    return None


def _route_osrm(origin: Point, destination: Point) -> tuple[float, float] | None:
    """Query free public OSRM foot routing API. Returns (duration_seconds, distance_meters) or None."""
    lat_a, lon_a = origin
    lat_b, lon_b = destination
    url = f"{ROUTING_URL}/{lon_a},{lat_a};{lon_b},{lat_b}"
    try:
        response = requests.get(
            url,
            params={"overview": "false", "steps": "true"},
            timeout=(1, 1.5),
            allow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return None

    if not isinstance(data, dict) or data.get("code") != "Ok" or not isinstance(data.get("routes"), list):
        return None
    def pedestrian(route):
        legs = route.get("legs")
        if not isinstance(legs, list) or not legs:
            return False
        modes = []
        for leg in legs:
            if not isinstance(leg, dict) or not isinstance(leg.get("steps"), list):
                return False
            for step in leg["steps"]:
                if not isinstance(step, dict):
                    return False
                modes.append(step.get("mode"))
        # The public /foot URL can return a car profile. Never use driving times.
        return bool(modes) and all(mode in ("walking", "foot") for mode in modes)

    valid_routes = [
        (float(route["duration"]), float(route.get("distance", 0.0)))
        for route in data["routes"]
        if isinstance(route, dict) and pedestrian(route)
        and type(route.get("duration")) in (int, float)
        and 0 < route["duration"] <= 86_400
        and type(route.get("distance")) in (int, float)
        and math.isfinite(route["distance"]) and 0 <= route["distance"] <= 1_000_000
    ]
    if not valid_routes:
        return None
    return min(valid_routes, key=lambda item: item[0])


def _haversine_meters(origin: Point, destination: Point) -> float:
    lat_a, lon_a = map(math.radians, origin)
    lat_b, lon_b = map(math.radians, destination)
    haversine = (math.sin((lat_b - lat_a) / 2) ** 2
                 + math.cos(lat_a) * math.cos(lat_b) * math.sin((lon_b - lon_a) / 2) ** 2)
    return 12_742_000 * math.asin(math.sqrt(min(1.0, max(0.0, haversine))))


def _estimated_minutes_and_distance(origin: Point, destination: Point) -> tuple[float, float]:
    metres = _haversine_meters(origin, destination) * DETOUR_FACTOR
    return metres / WALKING_SPEED_METERS_PER_MIN, metres


class WalkingTransfers:
    def __init__(self, *, heavy_luggage: bool = False, reduced_mobility: bool = False):
        self._points = _load_points()
        self._remaining_requests = 0 if os.getenv("OSRM_OFFLINE") == "1" else MAX_REQUESTS_PER_SEARCH
        self._cache: dict[tuple[Point, Point], tuple[float, str, int | None]] = {}
        self._pace = (1.25 if heavy_luggage else 1.0) * (1.5 if reduced_mobility else 1.0)

    def _resolve_point(self, station_name: str, route_name: str) -> Point | None:
        norm_station = _normalized(station_name)
        point = self._points.get((norm_station, _normalized(route_name)))
        if point is not None:
            return point
        return DEFAULT_AKTOBE_COORDS.get(norm_station)

    def minimum(self, arrival: RouteSegment, departure: RouteSegment) -> WalkEstimate:
        origin = self._resolve_point(arrival.destination, arrival.route_name)
        destination = self._resolve_point(departure.origin, departure.route_name)
        floor = settings.default_connection_buffer_minutes
        if departure.operator_name == "Aktobe Intercity Demo":
            floor = max(floor, INTERCITY_BOARDING_MINUTES)
        if origin is None or destination is None or origin == destination:
            return WalkEstimate(math.ceil(floor * self._pace), "timetable estimate", 0 if origin == destination and origin is not None else None)

        pair = (origin, destination)
        if pair not in self._cache:
            result = None
            if self._remaining_requests:
                self._remaining_requests -= 1
                result = _route_2gis(origin, destination)
                source = "2GIS" if result else "OSRM"
                if not result:
                    result = _route_osrm(origin, destination)
            if result is None:
                minutes, metres = _estimated_minutes_and_distance(origin, destination)
                self._cache[pair] = (minutes, "distance estimate", round(metres))
            else:
                seconds, metres = result
                self._cache[pair] = (seconds / 60.0, source, round(metres))
        minutes, source, distance_meters = self._cache[pair]
        return WalkEstimate(math.ceil(max(floor, minutes) * self._pace), source, distance_meters)
