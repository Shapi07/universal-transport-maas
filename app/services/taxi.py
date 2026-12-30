"""On-demand demo rides. Only an estimate, never a dispatch request."""
from datetime import datetime, timedelta
from hashlib import sha256
from math import ceil
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, update

from app.models import NannyRide, TaxiPreferences
from app.models import (Booking, BookingSettlement, OperatorSegmentGrant,
                        RouteSegment, SegmentCapacity, TaxiRide, TaxiPickup, TaxiTracking, TaxiDispatch, User)
from app.services.booking import create_passenger_booking
from app.services.mobility import PLATFORMS, distance
from app.timeutils import local_time


class Point(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    pos: tuple[float, float] | None = None

    def resolve(self):
        pos = self.pos or next((p["pos"] for p in PLATFORMS.values() if p["name"] == self.name), None)
        if not pos or not (56.85 <= pos[0] <= 57.5 and 50.05 <= pos[1] <= 50.5):
            raise ValueError("Choose a mapped location in Aktobe.")
        return pos


class Route(BaseModel):
    start: Point
    end: Point


class Purchase(Route):
    preferences: list[Literal["quiet", "luggage", "meet", "seat", "handoff"]] = Field(default_factory=list, max_length=5)
    nanny: bool = False
    dropoff_entrance: str = Field(default="", max_length=20)
    entrance: str = Field(default="", max_length=20)
    tariff: Literal["economy", "comfort"]
    checkout_id: UUID
    expected_total: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_child_requests(self):
        if not self.nanny and {"seat", "handoff"}.intersection(self.preferences):
            raise ValueError("Child ride requests require Auto-Nanny.")
        return self


def quote(body: Route, *, roads=True):
    from app.services.driving import drive
    points = [body.start.resolve(), body.end.resolve()]
    meters = distance(*points)
    if meters < 100:
        raise ValueError("Choose locations at least 100 m apart.")
    path = drive(*points) if roads else []
    full = [points[0], *path, points[1]]
    length = sum(distance(a,b) for a,b in zip(full, full[1:])) if path else meters * 1.3
    km = ceil(length / 100) / 10
    minutes = ceil(km * 2)
    pickup = datetime.utcnow().replace(second=0, microsecond=0) + timedelta(minutes=5)
    return dict(points=points, path=path, km=km, minutes=minutes, pickup=local_time(pickup),
                arrival=local_time(pickup + timedelta(minutes=minutes)),
                fares={"economy": ceil(35 + km * 9) * 10, "comfort": ceil(50 + km * 12) * 10})


def materialize(db, body, estimate, pickup, digest):
    price = estimate['fares'][body.tariff]
    segment = RouteSegment(transport_type="TAXI", route_name="Taxi · " + body.tariff.title(),
                           operator_name="Aktobe Taxi Demo", origin=body.start.name,
                           destination=body.end.name, departure_time=pickup,
                           arrival_time=pickup + timedelta(minutes=estimate["minutes"]), price=price)
    db.add(segment)
    db.flush()
    db.add(TaxiRide(segment_id=segment.id, digest=digest))
    db.add(SegmentCapacity(segment_id=segment.id, seats=1))
    operator = db.scalar(select(User).filter_by(email="operator@demo.lezdezhet.test", role="OPERATOR"))
    if operator:
        db.add(OperatorSegmentGrant(user_id=operator.id, segment_id=segment.id))
    db.flush()
    return segment.id


def purchase(db, user_id, body):
    estimate = quote(body)
    price = estimate["fares"][body.tariff]
    if price != body.expected_total:
        raise ValueError("Fare changed. Refresh the estimate.")
    key = str(body.checkout_id)
    # Preserve the checkout signature for retries from older clients.
    excluded = set() if body.nanny else {"nanny"}
    if not body.preferences:
        excluded.add("preferences")
    else:
        body = body.model_copy(update={"preferences": sorted(set(body.preferences))})
    digest = sha256(body.model_dump_json(exclude=excluded).encode()).hexdigest()
    try:
        # Serialize retries before looking up the checkout in SQLite.
        db.execute(update(User).where(User.id == user_id).values(id=User.id))
        receipt = db.scalar(select(BookingSettlement).filter_by(checkout_id=key))
        if receipt:
            item = db.get(Booking, receipt.booking_id)
            ride = db.get(TaxiRide, item.segment_ids[0])
            if item.user_id != user_id or not ride or ride.digest != digest:
                raise ValueError("Checkout reference already used.")
            db.commit()
            return item
        pickup = datetime.utcnow().replace(second=0, microsecond=0) + timedelta(minutes=5)
        segment_id = materialize(db, body, estimate, pickup, digest)
        x, y = estimate["points"][0]
        db.add(TaxiPickup(segment_id=segment_id, longitude=x, latitude=y, entrance=body.entrance.strip()))
        db.flush()
        lon, lat = estimate["points"][1]
        db.add(TaxiDispatch(segment_id=segment_id, km=estimate["km"], end_lon=lon, end_lat=lat))
        db.flush()
        if body.preferences:
            db.add(TaxiPreferences(segment_id=segment_id, codes=",".join(body.preferences)))
        if body.nanny:
            db.add(NannyRide(segment_id=segment_id))
            db.flush()
        db.add(TaxiTracking(segment_id=segment_id, dropoff_entrance=body.dropoff_entrance.strip()))
        return create_passenger_booking(db, user_id, [segment_id], checkout_id=key,
                                        expected_total=price, taxi=True)
    except Exception:
        db.rollback()
        raise
