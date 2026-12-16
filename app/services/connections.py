"""Plan backwards from a selected intercity train. Preview never reserves seats."""
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import func, select, update

from app.models import (Booking, BookingSegment, BookingSettlement, CityRide, ConnectionReceipt,
                        RouteSegment, Trip, User)
from app.services import booking, rail, taxi, timetable
from app.services.city import PLATFORMS, network
from app.services.walking_transfers import INTERCITY_BOARDING_MINUTES
from app.services.fares import FareTier, bus_price
from app.timeutils import local_time, utc_from_local

STATION = "Железнодорожный вокзал"
CHANGE = timedelta(minutes=10)


class Query(BaseModel):
    fare_tier: FareTier = "standard"
    start: str = Field(min_length=1, max_length=120)
    day: date
    number: str
    coach: Literal["open", "coupe"]
    boarding_minutes: Literal[30, 45, 60] = INTERCITY_BOARDING_MINUTES
    tariff: Literal["economy", "comfort"] = "economy"


class Purchase(Query):
    choice: str
    checkout_id: UUID
    expected_total: int | float = Field(gt=0, allow_inf_nan=False)


def leg(mode, start, end, departure, arrival, price, number=""):
    return dict(mode=mode, start=start, end=end, departure=local_time(departure),
                arrival=local_time(arrival), price=float(price), number=number)


def bus_inventory(db, day):
    """Index previously booked trips, including overlapping sections of a bus."""
    runs = {}
    segments = {}
    for trip, ride, segment in db.execute(
        select(Trip, CityRide, RouteSegment).join(CityRide, CityRide.trip_id == Trip.id)
        .join(RouteSegment, RouteSegment.id == CityRide.segment_id)
        .where(Trip.source.like(f"estimate:%:{day}T%"))
    ):
        runs[trip.source] = trip.id
        segments[trip.id, ride.start_index, ride.end_index] = segment
    loads = {}
    if runs:
        for trip_id, a, b in db.execute(
            select(CityRide.trip_id, CityRide.start_index, CityRide.end_index)
            .join(BookingSegment, BookingSegment.route_segment_id == CityRide.segment_id)
            .join(Booking, Booking.id == BookingSegment.booking_id)
            .where(CityRide.trip_id.in_(list(runs.values())), func.lower(Booking.status).in_(booking.ACTIVE),
                   BookingSegment.segment_status.notin_(["cancelled", "missed_connection"]))
        ):
            for i in range(a, b):
                loads[trip_id, i] = loads.get((trip_id, i), 0) + 1

    def available(n, run, a, b):
        trip_id = runs.get(f"estimate:{n}:{run.isoformat()}")
        if not trip_id:
            return True
        segment = segments.get((trip_id, a, b))
        if segment and (segment.status.lower() == "cancelled" or segment.delay_minutes):
            return False
        capacity = booking._capacity(db, segment) if segment else 35
        return all(loads.get((trip_id, i), 0) < capacity for i in range(a, b))

    return available


def plans(db, query):
    row = next((r for r in rail.board(db) if r["number"] == query.number and r["day"] == query.day), None)
    if not row:
        raise ValueError("Select an available train.")
    fare = row["classes"][query.coach]
    if not fare["left"] or query.start == STATION:
        return []
    def utc(stamp):
        dt = datetime.fromisoformat(stamp)
        return utc_from_local(dt.date(), dt.time())
    departure = utc(fare["departure"])
    deadline = departure - timedelta(minutes=query.boarding_minutes)
    train = leg("TRAIN", STATION, row["destination"], departure, utc(fare["arrival"]), fare["price"], query.number)
    best = {}

    def offer(kind, legs, bus=None, cab=None):
        legs = legs + [train]
        base_total = sum(item["price"] for item in legs)
        legs = [dict(item, price=bus_price(item["price"], query.fare_tier))
                if item["mode"] == "BUS" else item for item in legs]
        total = sum(item["price"] for item in legs)
        # Prefer a feeder that saves money over a direct taxi, then a later start.
        saves = kind == "mixed" and direct is not None and total < best["taxi"][1]["total"]
        score = (saves, legs[0]["departure"], -total)
        if kind not in best or score > best[kind][0]:
            key = sha256(repr((legs, query.coach, query.tariff, query.boarding_minutes, bus)).encode()).hexdigest()
            spare = int((departure - utc(legs[-2]["arrival"])).total_seconds() / 60)
            best[kind] = score, dict(kind=kind, legs=legs, total=total, base_total=base_total, choice=key,
                                     station_minutes=spare), bus, cab

    def transfer(name, pos=None):
        route = taxi.Route(start=taxi.Point(name=name, pos=pos), end=taxi.Point(name=STATION))
        try:
            estimate = taxi.quote(route, roads=False)
        except ValueError:
            return None
        pickup = deadline - timedelta(minutes=estimate["minutes"])
        return (leg("TAXI", name, STATION, pickup, deadline, estimate["fares"][query.tariff]),
                (route, estimate, pickup))

    direct = transfer(query.start)
    if direct:
        offer("taxi", [direct[0]], cab=direct[1])
    available = bus_inventory(db, query.day)
    for route in network(db):
        names, n = route["stops"], route["number"]
        if query.start not in names or n not in timetable.SERVICE:
            continue
        runs = timetable.departures(n, query.day)
        offsets = timetable.offsets(n, len(names))
        for a, origin in enumerate(names):
            if origin != query.start:
                continue
            for b in range(a+1, len(names)):
                stop = names[b]
                if stop == origin:
                    break
                platform = PLATFORMS.get(f"{n}/{b}")
                if stop != STATION and not platform:
                    continue
                cab = None if stop == STATION else transfer(stop, platform["pos"])
                if stop != STATION and not cab:
                    continue
                latest = cab[1][2] - CHANGE if cab else deadline
                run = next((r for r in reversed(runs) if r + timedelta(minutes=offsets[b]) <= latest
                            and available(n, r, a, b)), None)
                if not run:
                    continue
                ride = dict(number=n, start_index=a, stops=names[a:b+1], fare=route["estimate_kzt"], offsets=offsets)
                bus = leg("BUS", origin, stop, run + timedelta(minutes=offsets[a]),
                          run + timedelta(minutes=offsets[b]), ride["fare"], n)
                if cab:
                    # Meet the passenger after the bus, even when the last bus is early.
                    request, estimate, _ = cab[1]
                    pickup = run + timedelta(minutes=offsets[b]) + CHANGE
                    station = pickup + timedelta(minutes=estimate["minutes"])
                    taxi_leg = leg("TAXI", stop, STATION, pickup, station, cab[0]["price"])
                    offer("mixed", [bus, taxi_leg], (ride, run), (request, estimate, pickup))
                else:
                    offer("bus", [bus], (ride, run))
                    break
    return sorted(best.values(), key=lambda item: item[1]["total"])


def purchase(db, user_id, body):
    exclude = {"fare_tier"} if body.fare_tier == "standard" else set()
    digest = sha256(body.model_dump_json(exclude=exclude).encode()).hexdigest()
    key = str(body.checkout_id)
    try:
        db.execute(update(User).where(User.id == user_id).values(id=User.id))
        receipt = db.scalar(select(BookingSettlement).filter_by(checkout_id=key))
        if receipt:
            saved = db.get(ConnectionReceipt, receipt.booking_id)
            item = db.get(Booking, receipt.booking_id)
            if not saved or saved.digest != digest or item.user_id != user_id:
                raise ValueError("Checkout reference already used.")
            db.commit()
            return item
        match = next((p for p in plans(db, body) if p[1]["choice"] == body.choice), None)
        if not match:
            raise ValueError("Connection unavailable. Refresh the schedule.")
        _, _, bus, cab = match
        ids = []
        if bus:
            ids.append(timetable.materialize(db, *bus))
        if cab:
            route, estimate, pickup = cab
            request = taxi.Purchase(**route.model_dump(), tariff=body.tariff,
                                    checkout_id=body.checkout_id, expected_total=estimate["fares"][body.tariff])
            ids.append(taxi.materialize(db, request, estimate, pickup, digest))
        ids.append(rail.materialize(db, body))
        return booking.create_passenger_booking(db, user_id, ids, checkout_id=key,
            expected_total=body.expected_total, city=True, taxi=True, connection_digest=digest, fare_tier=body.fare_tier)
    except Exception:
        db.rollback()
        raise
