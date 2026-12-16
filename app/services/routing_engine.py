"""Multimodal Routing Engine for Universal Public Transport (MaaS).

Matches and constructs seamless combined journeys across Bus, Train, and Taxi legs.
Calculates connection buffer times, total fares, and interchange stations.
"""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.timeutils import departure_at, arrival_at, local_time
from app.models import TaxiRide, CityRide, RouteSegment

from app.services.booking import create_passenger_booking as create_passenger_booking
from app.services.booking import _seat_counts, _capacity
from app.services.walking_transfers import WalkEstimate, WalkingTransfers


DEMO_ONLY = (RouteSegment.transport_type != "CAR") & ~RouteSegment.id.in_(select(TaxiRide.segment_id)) & ~RouteSegment.id.in_(select(CityRide.segment_id))


def get_all_locations(db: Session) -> List[str]:
    """Returns sorted list of distinct origin and destination stops."""
    origins = [r[0] for r in db.query(RouteSegment.origin).filter(DEMO_ONLY).distinct().all()]
    destinations = [r[0] for r in db.query(RouteSegment.destination).filter(DEMO_ONLY).distinct().all()]
    all_locs = sorted(list(set(origins + destinations)))
    return all_locs


def find_multimodal_routes(
    db: Session,
    origin: str,
    destination: str,
    earliest_departure: Optional[datetime] = None,
    allow_taxi_feeder: bool = True,
    max_transfers: int = 2,
    *,
    heavy_luggage: bool = False,
    reduced_mobility: bool = False,
    latest_departure: Optional[datetime] = None,
    sort_by: str = "duration",
) -> List[Dict[str, Any]]:
    """Find journeys with at most max_transfers and the configured transfer buffer."""
    origin_key = origin.strip().casefold()
    destination_key = destination.strip().casefold()
    if not origin_key or not destination_key or origin_key == destination_key:
        return []
    if type(max_transfers) is not int or not 0 <= max_transfers <= 2:
        raise ValueError("max_transfers must be between 0 and 2")
    if sort_by not in ("duration", "price", "departure"):
        raise ValueError("Unknown route sort order")
    if earliest_departure is None:
        earliest_departure = datetime.utcnow()

    query = db.query(RouteSegment).filter(
        DEMO_ONLY,
        func.lower(RouteSegment.status) != "cancelled",
        RouteSegment.arrival_time > RouteSegment.departure_time,
    )
    if not allow_taxi_feeder:
        query = query.filter(func.lower(RouteSegment.transport_type) != "taxi")

    departures = defaultdict(list)
    segments = query.order_by(RouteSegment.departure_time, RouteSegment.id).all()
    counts = _seat_counts(db, {segment.id for segment in segments})
    for segment in segments:
        if counts[segment.id] >= _capacity(db, segment):
            continue
        departures[segment.origin.strip().casefold()].append(segment)

    transfers = WalkingTransfers(heavy_luggage=heavy_luggage, reduced_mobility=reduced_mobility)
    floor = timedelta(minutes=settings.default_connection_buffer_minutes)
    pending = [(origin_key, earliest_departure, [], [], {origin_key})]
    results = []
    while pending:
        location, ready_at, legs, walks, visited = pending.pop()
        for segment in departures[location]:
            next_location = segment.destination.strip().casefold()
            if not legs and latest_departure is not None and departure_at(segment) >= latest_departure:
                continue
            if legs and arrival_at(segment) - departure_at(legs[0]) > timedelta(hours=24):
                continue
            if departure_at(segment) < ready_at or next_location in visited:
                continue
            next_walks = walks
            if legs:
                walk = transfers.minimum(legs[-1], segment)
                if departure_at(segment) < arrival_at(legs[-1]) + timedelta(minutes=walk.minutes):
                    continue
                next_walks = [*walks, walk]
            itinerary = [*legs, segment]
            if next_location == destination_key:
                journey = _build_journey(itinerary, next_walks)
                journey.update(heavy_luggage=heavy_luggage, reduced_mobility=reduced_mobility)
                results.append(journey)
            elif len(itinerary) <= max_transfers:
                pending.append(
                    (next_location, arrival_at(segment) + floor, itinerary, next_walks, visited | {next_location})
                )

    primary = {"duration": "total_duration_minutes", "price": "total_price", "departure": "departure_time"}[sort_by]
    results.sort(key=lambda journey: (
        journey[primary], journey["total_duration_minutes"], journey["total_price"],
        journey["departure_time"], journey["segment_ids"],
    ))
    return results


def _build_journey(segments: List[RouteSegment], walks: list[WalkEstimate]) -> Dict[str, Any]:
    """Helper to assemble a multimodal journey representation."""
    total_price = sum(s.price for s in segments)
    dep_time = departure_at(segments[0])
    arr_time = arrival_at(segments[-1])
    total_duration = int((arr_time - dep_time).total_seconds() // 60)

    modes = [s.transport_type.lower() for s in segments]
    mode_emojis = {
        "bus": "🚌 Bus",
        "train": "🚆 Train",
        "taxi": "🚕 Taxi",
    }
    mode_badges = [mode_emojis.get(m, m.title()) for m in modes]

    segment_data = []
    for idx, s in enumerate(segments):
        buffer_before = 0
        if idx > 0:
            prev_arr = arrival_at(segments[idx - 1])
            buffer_before = max(0, int((departure_at(s) - prev_arr).total_seconds() // 60))

        segment_data.append({
            "id": s.id,
            "segment_code": s.segment_code,
            "transport_type": s.transport_type,
            "operator_name": s.operator_name,
            "origin": s.origin,
            "destination": s.destination,
            "departure_time": departure_at(s),
            "departure_str": local_time(departure_at(s), "%d.%m %H:%M"),
            "arrival_time": arrival_at(s),
            "arrival_str": local_time(arrival_at(s), "%d.%m %H:%M"),
            "duration_minutes": s.duration_minutes,
            "price": s.price,
            "status": s.status,
            "delay_minutes": s.delay_minutes,
            "platform_or_vehicle": s.platform_or_vehicle or "N/A",
            "transfer_buffer_minutes": buffer_before,
            "minimum_transfer_minutes": walks[idx - 1].minutes if idx else None,
            "transfer_source": walks[idx - 1].source if idx else None,
        })

    return {
        "segment_ids": [s.id for s in segments],
        "origin": segments[0].origin,
        "destination": segments[-1].destination,
        "departure_str": local_time(dep_time, "%d.%m %H:%M"),
        "arrival_str": local_time(arr_time, "%d.%m %H:%M"),
        "departure_time": dep_time,
        "arrival_time": arr_time,
        "total_duration_minutes": total_duration,
        "total_price": round(total_price, 2),
        "transfers_count": len(segments) - 1,
        "modes": modes,
        "modes_summary": " ➔ ".join(mode_badges),
        "segments": segment_data,
    }
