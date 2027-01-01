"""Estimated daily service, with UTC persistence and Aktobe civil-time display."""
from bisect import bisect_left, bisect_right
from datetime import datetime, time, timedelta, timezone
from functools import lru_cache
from math import ceil
from uuid import UUID

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, update

from app.config import settings
from app.services.fares import FareTier, bus_price
from app.models import (CityRide, Fare, OperatorSegmentGrant, RouteSegment, RouteStop,
                        SegmentCapacity, StopTime, Trip, User)
from app.services.booking import create_passenger_booking
from app.services.city import PATTERNS, network, transfer_walks
from app.services.mobility import edge_seconds
from app.timeutils import AKTOBE_TZ, local_time, utc_from_local

# 24kz approximate range, chosen planning interval, source page.
SERVICE = {
    "8": ("20:30", 15, 30, 20, 319),
    "15": ("21:30", 10, 20, 15, 304),
    "22": ("21:00", 15, 30, 30, 331),
    "24": ("21:30", 10, 20, 15, 309),
    "46": ("21:30", 15, 30, 20, 332),
    # Simulated headways only. Bustime supplies stop order, not departure times.
    **{n: ("21:30", 20, 20, 20, None)
       for n in ("7", "14", "16", "20", "27", "28", "40", "45", "48", "51", "51А")},
}


def route_number(value):
    return "51А" if value.strip().upper() in ("51А", "51A") else value.strip()


class Ride(BaseModel):
    _canonical = field_validator("number")(route_number)
    number: str
    start_index: int = Field(ge=0)
    end_index: int = Field(gt=0)


# A 4 km path plus two 60 m endpoint links takes up to 55 minutes at 75 m/min.
class Request(BaseModel):
    fare_tier: FareTier = "standard"
    rides: list[Ride] = Field(min_length=1, max_length=3)
    approach_minutes: int = Field(ge=0, le=55, default=0)
    extra_transfer_minutes: int = Field(ge=0, le=5, default=0)
    exit_minutes: int = Field(ge=0, le=55, default=0)


class Purchase(Request):
    departures: list[str] = Field(min_length=1, max_length=3)
    checkout_id: UUID
    expected_total: float = Field(ge=0, allow_inf_nan=False)


@lru_cache(maxsize=16)
def offsets(number, size):
    seconds, result = 0, [0]
    for i in range(size-1):
        seconds += edge_seconds(number, i)
        result.append(ceil(seconds/60))
    return tuple(result)


def departures(number, day):
    last, _, _, interval, _ = SERVICE[number]
    first = utc_from_local(day, time(6, 30))
    end = utc_from_local(day, time.fromisoformat(last))
    result = []
    while first <= end:
        result.append(first)
        first += timedelta(minutes=interval)
    return result


def rules():
    return {n: dict(first="06:30", last=end, low=low, high=high, interval=step,
                    synthetic=page is None,
                    source=f"https://www.24kz.ru/aktobe/route/{page}/" if page else PATTERNS[n]["source"])
            for n, (end, low, high, step, page) in SERVICE.items()}


def resolve(routes, rides):
    index = {r["number"]: r for r in routes}
    legs = []
    for ride in rides:
        r = index.get(ride.number)
        a, b = ride.start_index, ride.end_index
        if not r or ride.number not in SERVICE or not a < b < len(r["stops"]):
            raise ValueError("Invalid route positions.")
        stops = r["stops"][a:b+1]
        if stops[0] in stops[1:] or (legs and legs[-1]["stops"][-1] != stops[0]):
            raise ValueError("Invalid connection.")
        legs.append(dict(number=ride.number, start_index=a, stops=stops,
                         fare=r["estimate_kzt"], offsets=offsets(ride.number, len(r["stops"]))))
    return legs


def buffer(walk, extra=0):
    return extra + max(settings.default_connection_buffer_minutes,
               walk["minutes"] if walk["minutes"] is not None else 5)


def preview(routes, body, now):
    legs = resolve(routes, body.rides)
    walks = transfer_walks(legs)
    day = now.replace(tzinfo=timezone.utc).astimezone(AKTOBE_TZ).date()
    ready = now + timedelta(minutes=body.approach_minutes + 2)
    options = []
    for delta in (-1, 0, 1, 2):
        date = day + timedelta(days=delta)
        starts = {leg["number"]: departures(leg["number"], date) for leg in legs}
        for first in starts[legs[0]["number"]]:
            earliest = ready
            items, transfers = [], []
            for i, leg in enumerate(legs):
                n, a = leg["number"], leg["start_index"]
                offset = timedelta(minutes=leg["offsets"][a])
                if i:
                    index = bisect_left(starts[n], earliest - offset)
                    if index == len(starts[n]):
                        break
                    run = starts[n][index]
                    following = starts[n][index + 1:index + 2]
                    transfers.append(dict(
                        gap_minutes=int((run + offset - times[-1]).total_seconds() // 60),
                        required_minutes=required,
                        next_departure=local_time(following[0] + offset) if following else None,
                    ))
                else:
                    run = first
                    if run + offset < earliest:
                        break
                times = [run + timedelta(minutes=leg["offsets"][a+j]) for j in range(len(leg["stops"]))]
                items.append(dict(number=n, run=local_time(run), times=[local_time(t) for t in times]))
                if i < len(walks):
                    required = buffer(walks[i], body.extra_transfer_minutes)
                    earliest = times[-1] + timedelta(minutes=required)
            if len(items) == len(legs):
                options.append(dict(legs=items, transfers=transfers, arrival=local_time(times[-1]+timedelta(minutes=body.exit_minutes)),
                                    total=sum(bus_price(l["fare"], body.fare_tier) for l in legs)))
                if len(options) == 3:
                    return options
    return options


def materialize(db, leg, run):
    n, a = leg["number"], leg["start_index"]
    b = a + len(leg["stops"]) - 1
    source = f"estimate:{n}:{run.isoformat()}"
    trip = db.scalar(select(Trip).filter_by(number=n, source=source))
    times = [run + timedelta(minutes=m) for m in leg["offsets"]]
    if trip is None:
        trip = Trip(number=n, source=source)
        db.add(trip)
        db.flush()
        for stop in db.scalars(select(RouteStop).filter_by(number=n)):
            db.add(StopTime(trip_id=trip.id, position=stop.position, stop_id=stop.stop_id,
                            departure_time=times[stop.position]))
    ride = db.scalar(select(CityRide).filter_by(trip_id=trip.id, start_index=a, end_index=b))
    if ride:
        segment = db.get(RouteSegment, ride.segment_id)
        if segment.delay_minutes or segment.departure_time != times[a] or segment.arrival_time != times[b]:
            raise ValueError("Schedule changed.")
        return ride.segment_id
    segment = RouteSegment(transport_type="BUS", route_name=f"№ {n} · DEMO", operator_name="Aktobe demo",
                           origin=leg["stops"][0], destination=leg["stops"][-1],
                           departure_time=times[a], arrival_time=times[b], price=leg["fare"])
    db.add(segment)
    db.flush()
    db.add(CityRide(segment_id=segment.id, trip_id=trip.id, start_index=a, end_index=b))
    db.add(SegmentCapacity(segment_id=segment.id, seats=35))
    operator = db.scalar(select(User).filter_by(email="operator@demo.lezdezhet.test", role="OPERATOR"))
    if operator:
        db.add(OperatorSegmentGrant(user_id=operator.id, segment_id=segment.id))
    db.flush()
    return segment.id


def purchase(db, user_id, body):
    try:
        # Serialize materialization and capacity checks before reading shared trips in SQLite.
        db.execute(update(Fare).where(Fare.number == body.rides[0].number).values(number=Fare.number))
        legs = resolve(network(db), body.rides)
        if len(legs) != len(body.departures):
            raise ValueError("Invalid departures.")
        walks = transfer_walks(legs)
        ids = []
        today = datetime.now(AKTOBE_TZ).date()
        for i, (leg, stamp) in enumerate(zip(legs, body.departures)):
            local = datetime.strptime(stamp, "%Y-%m-%d %H:%M")
            run = utc_from_local(local.date(), local.time())
            if not -1 <= (local.date()-today).days <= 2 or run not in departures(leg["number"], local.date()):
                raise ValueError("Invalid service time.")
            a = leg["start_index"]
            pickup = run + timedelta(minutes=leg["offsets"][a])
            if i and (local.date() != service_day or pickup < arrival + timedelta(minutes=buffer(walks[i-1], body.extra_transfer_minutes))):
                raise ValueError("Invalid transfer.")
            service_day = local.date()
            arrival = run + timedelta(minutes=leg["offsets"][a+len(leg["stops"])-1])
            ids.append(materialize(db, leg, run))
        return create_passenger_booking(db, user_id, ids, checkout_id=str(body.checkout_id),
                                        expected_total=body.expected_total, city=True, fare_tier=body.fare_tier)
    except Exception:
        db.rollback()
        raise


def arrivals(route, now):
    number = route["number"]
    day = now.replace(tzinfo=timezone.utc).astimezone(AKTOBE_TZ).date()
    days = [departures(number, day + timedelta(days=delta)) for delta in (-1, 0, 1)]
    runs = [run for service in days for run in service]
    last = {service[-1] for service in days}
    rows = []
    for stop, minutes in zip(PATTERNS[number].get("labels", route["stops"]), offsets(number, len(route["stops"]))):
        offset = timedelta(minutes=minutes)
        start = bisect_right(runs, now - offset)
        upcoming = runs[start:start + 3]
        rows.append(dict(name=stop, times=[local_time(run + offset) for run in upcoming],
                         last_runs=[local_time(run + offset) for run in upcoming if run in last]))
    return dict(service=rules()[number], stops=rows, estimated=True, timezone="Asia/Aqtobe")
