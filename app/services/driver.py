"""Standalone demo taxi orders. Serialize assignment by driver and dispatch."""
from datetime import datetime, timedelta

from pydantic import BaseModel, Field, model_validator

from sqlalchemy import select, update, or_

from app.models import Booking, BookingSegment, RouteSegment, TaxiDispatch, TaxiPickup, TaxiTracking, User
from app.services.audit import record
from app.services.driving import drive
from app.timeutils import local_time

NEXT = {"waiting": "accepted", "accepted": "arrived", "arrived": "riding", "riding": "completed"}
ACTIVE = ("accepted", "arrived", "riding")


def orders():
    return (select(TaxiDispatch, Booking, RouteSegment)
            .join(BookingSegment, BookingSegment.route_segment_id == TaxiDispatch.segment_id)
            .join(Booking, Booking.id == BookingSegment.booking_id)
            .join(RouteSegment, RouteSegment.id == TaxiDispatch.segment_id)
            .where(Booking.status.in_(("confirmed", "rescheduled", "completed")), RouteSegment.status != "cancelled"))


def status(job, route):
    if job.state == "waiting" and route.departure_time < datetime.utcnow() - timedelta(minutes=10):
        return "expired"
    return job.state


class Fix(BaseModel, extra="forbid"):
    lon: float | None = Field(default=None, ge=56.85, le=57.5)
    lat: float | None = Field(default=None, ge=50.05, le=50.5)
    accuracy: float | None = Field(default=None, ge=0, le=10000)

    @model_validator(mode="after")
    def complete(self):
        if sum(v is not None for v in (self.lon, self.lat, self.accuracy)) not in (0, 3):
            raise ValueError("Incomplete location.")
        return self


def locate(db, driver_id, booking_id, fix):
    try:
        # Serialize with cancellation and completion before checking ownership.
        db.execute(update(TaxiDispatch).where(TaxiDispatch.segment_id.in_(
            select(BookingSegment.route_segment_id).where(BookingSegment.booking_id == booking_id)
        )).values(state=TaxiDispatch.state))
        row = db.execute(orders().where(Booking.id == booking_id,
                         TaxiDispatch.driver_id == driver_id, TaxiDispatch.state.in_(ACTIVE))).first()
        if not row:
            raise PermissionError("No active assignment.")
        segment = row[0].segment_id
        tracking = db.get(TaxiTracking, segment) or TaxiTracking(segment_id=segment)
        if fix.lon is None:
            tracking.clear_position()
        else:
            tracking.longitude, tracking.latitude = fix.lon, fix.lat
            tracking.accuracy, tracking.updated_at = fix.accuracy, datetime.utcnow()
        db.add(tracking)
        db.commit()
        return {"sharing": fix.lon is not None}
    except Exception:
        db.rollback()
        raise


def passenger_view(db, job, pickup, tracking):
    if job.state not in ACTIVE or not pickup or not job.driver_id:
        return None
    pos = None
    if tracking and tracking.updated_at and datetime.utcnow() - tracking.updated_at < timedelta(seconds=45):
        pos = dict(pos=[tracking.longitude, tracking.latitude], accuracy=tracking.accuracy,
                   updated_at=tracking.updated_at.isoformat()+"Z")
    end = [job.end_lon, job.end_lat]
    return dict(driver=db.get(User, job.driver_id).name, end=end, position=pos,
                path=drive([pickup.longitude, pickup.latitude], end))


def board(db, driver_id):
    today = local_time(datetime.utcnow(), "%Y-%m-%d")
    query = orders().where(or_(TaxiDispatch.driver_id == driver_id, TaxiDispatch.state == "waiting"))
    offers, history, active = [], [], None
    for job, booking, route in db.execute(query.order_by(Booking.id.desc())):
        row = dict(id=booking.id, state=job.state, fare=booking.total_price,
                   tariff=route.route_name, km=job.km, pickup=local_time(route.departure_time))
        if job.state == "waiting":
            if status(job, route) == "waiting":
                offers.append(row)
        elif job.state == "completed":
            row["finished"] = local_time(job.completed_at)
            if row["finished"].startswith(today):
                history.append(row)
        elif job.state in ACTIVE:
            pickup = db.get(TaxiPickup, job.segment_id)
            start, end = [pickup.longitude, pickup.latitude], [job.end_lon, job.end_lat]
            tracking = db.get(TaxiTracking, job.segment_id)
            active = dict(**row, dropoff_entrance=tracking.dropoff_entrance if tracking else "", origin=route.origin, destination=route.destination,
                          pos=start, end=end, entrance=pickup.entrance, path=drive(start, end))
    history.sort(key=lambda item: item["finished"], reverse=True)
    return dict(active=active, offers=[] if active else offers, history=history,
                earnings=sum(item["fare"] for item in history))


def advance(db, driver_id, booking_id, state):
    try:
        # Different dispatch rows can be accepted concurrently on PostgreSQL.
        if state == "accepted":
            db.execute(select(User.id).where(User.id == driver_id).with_for_update())
        db.execute(update(TaxiDispatch).where(TaxiDispatch.segment_id.in_(
            select(BookingSegment.route_segment_id).where(BookingSegment.booking_id == booking_id)
        )).values(state=TaxiDispatch.state))
        row = db.execute(orders().where(Booking.id == booking_id)).first()
        if not row or NEXT.get(row[0].state) != state:
            raise ValueError("Order is no longer available for this action.")
        job, booking, route = row
        if state == "accepted":
            if status(job, route) == "expired":
                raise ValueError("Order expired.")
            if db.scalar(select(TaxiDispatch.segment_id).where(
                    TaxiDispatch.driver_id == driver_id, TaxiDispatch.state.in_(ACTIVE))):
                raise ValueError("Finish your active trip first.")
            job.driver_id = driver_id
        elif job.driver_id != driver_id:
            raise PermissionError("This order belongs to another driver.")
        job.state = state
        if state == "completed":
            tracking = db.get(TaxiTracking, job.segment_id)
            if tracking:
                tracking.clear_position()
            job.completed_at = datetime.utcnow()
            booking.status = "completed"
            booking.legs[0].segment_status = "completed"
        record(db, driver_id, "taxi_" + state, "booking", booking.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return board(db, driver_id)
