"""Standalone demo taxi orders. Serialize assignment by driver and dispatch."""
from datetime import datetime, timedelta
from math import ceil
from secrets import randbelow

from app.services.mobility import distance

from pydantic import BaseModel, Field, model_validator

from sqlalchemy import select, update, or_, func
from sqlalchemy.exc import IntegrityError
from app.models import NannyPin, NannyRide, NannyDriver, DriverVehicle
from app.models import RideReview, DriverPause, TaxiPreferences
from fastapi import HTTPException

from app.models import Booking, BookingSegment, RouteSegment, TaxiDispatch, TaxiPickup, TaxiTracking, User
from app.services.audit import record
from app.services import notifications
from app.services.driving import drive
from app.timeutils import local_time

NEXT = {"waiting": "accepted", "accepted": "arrived", "arrived": "riding", "riding": "completed"}
ACTIVE = ("accepted", "arrived", "riding")


def shared_driver(db, driver_id):
    return db.get(User, driver_id).email.endswith("@demo.lezdezhet.test")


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

    age_ms: int = Field(default=0, ge=0, le=15000)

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
        if not row or (shared_driver(db, driver_id) and not row[1].user.email.endswith("@demo.lezdezhet.test")):
            raise PermissionError("No active assignment.")
        segment = row[0].segment_id
        tracking = db.get(TaxiTracking, segment) or TaxiTracking(segment_id=segment)
        if fix.lon is None:
            tracking.clear_position()
        else:
            captured = datetime.utcnow() - timedelta(milliseconds=fix.age_ms)
            if tracking.updated_at and captured <= tracking.updated_at:
                db.rollback()
                return {"sharing": True, "ignored": True}
            tracking.longitude, tracking.latitude = fix.lon, fix.lat
            tracking.accuracy, tracking.updated_at = fix.accuracy, captured
            if row[0].state == "accepted" and fix.accuracy <= 100:
                pickup = db.get(TaxiPickup, segment)
                if pickup and distance([fix.lon, fix.lat], [pickup.longitude, pickup.latitude]) <= 500:
                    notifications.nearby(db, row[1])
        db.add(tracking)
        db.commit()
        return {"sharing": fix.lon is not None}
    except Exception:
        db.rollback()
        raise


def approach(start, target, state, *, accuracy=0):
    """Match taxi quote assumptions (30 km/h, 1.3 detour outside road coverage)."""
    direct = distance(start, target)
    if direct <= 50 and accuracy > 50:
        return None  # GPS uncertainty exceeds the entire proximity radius.
    near = direct <= 50
    path = [] if near else drive(start, target)
    points = [start, *path, target]
    meters = sum(distance(a, b) for a, b in zip(points, points[1:])) if path else direct * (1 if near else 1.3)
    return dict(target="pickup" if state == "accepted" else "destination",
                meters=round(meters), minutes=0 if near else ceil(meters / 500),
                source="near" if near else "road" if path else "estimate",
                path=path)


def live_position(job, pickup, tracking):
    if job.state not in ACTIVE or not tracking or not tracking.updated_at:
        return None
    if datetime.utcnow() - tracking.updated_at >= timedelta(seconds=45):
        return None
    point = [tracking.longitude, tracking.latitude]
    eta = None
    if tracking.accuracy <= 150 and job.state != "arrived":
        target = ([pickup.longitude, pickup.latitude] if job.state == "accepted"
                  else [job.end_lon, job.end_lat])
        eta = approach(point, target, job.state, accuracy=tracking.accuracy)
    return dict(pos=point, accuracy=tracking.accuracy,
                updated_at=tracking.updated_at.isoformat()+"Z", eta=eta)


def vehicle(db, uid):
    row = db.get(DriverVehicle, uid)
    return dict(model=row.model, color=row.color, plate=row.plate) if row else None


def passenger_view(db, job, pickup, tracking):
    if job.state not in ACTIVE or not pickup or not job.driver_id:
        return None
    pos = live_position(job, pickup, tracking)
    end = [job.end_lon, job.end_lat]
    return dict(vehicle=vehicle(db, job.driver_id), driver=db.get(User, job.driver_id).name, end=end, position=pos,
                path=drive([pickup.longitude, pickup.latitude], end))


def rate(db, passenger_id, booking_id, stars, comment):
    booking = db.scalar(select(Booking).where(Booking.id == booking_id,
                        Booking.user_id == passenger_id).with_for_update())
    if not booking:
        raise LookupError("Ride not found.")
    job = db.get(TaxiDispatch, booking.segment_ids[0]) if len(booking.legs) == 1 else None
    if (not job or job.state != "completed" or not job.driver_id
            or booking.status != "completed" or job.driver_id == passenger_id):
        raise ValueError("Only completed taxi rides can be rated.")
    review = RideReview(booking_id=booking.id, driver_id=job.driver_id,
                        stars=stars, comment=comment.strip())
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(RideReview, booking_id):
            raise ValueError("Ride already rated.") from None
        raise
    return review


def rating(db, driver_id):
    average, count = db.execute(select(func.avg(RideReview.stars), func.count())
                                .where(RideReview.driver_id == driver_id)).one()
    return dict(average=round(float(average), 2) if count else None, count=count)


def eligible(db, passenger, nanny):
    # Eligibility does not imply an open browser or a guaranteed pickup.
    busy = select(TaxiDispatch.driver_id).where(
        TaxiDispatch.driver_id.is_not(None), TaxiDispatch.state.in_(ACTIVE))
    query = notifications.eligible_drivers(passenger, nanny).where(~User.id.in_(busy))
    return db.scalar(query.limit(1)) is not None


def set_pause(db, driver_id, paused):
    # Same driver lock as acceptance, including a write lock on SQLite.
    db.execute(update(User).where(User.id == driver_id).values(id=User.id))
    row = db.get(DriverPause, driver_id)
    if paused and row is None:
        db.add(DriverPause(user_id=driver_id))
    elif not paused and row is not None:
        db.delete(row)
    db.commit()
    return board(db, driver_id)


def board(db, driver_id):
    today = local_time(datetime.utcnow(), "%Y-%m-%d")
    paused = db.get(DriverPause, driver_id) is not None
    mine = TaxiDispatch.driver_id == driver_id
    query = orders().where(mine if paused else or_(mine, TaxiDispatch.state == "waiting"))
    if shared_driver(db, driver_id):
        query = query.where(Booking.user_id.in_(
            select(User.id).where(User.email.endswith("@demo.lezdezhet.test"))))
    offers, history, active = [], [], None
    query = query.outerjoin(NannyRide, NannyRide.segment_id == TaxiDispatch.segment_id).add_columns(NannyRide.segment_id)
    approved = db.get(NannyDriver, driver_id) is not None
    query = query.outerjoin(TaxiPreferences, TaxiPreferences.segment_id == TaxiDispatch.segment_id)
    for job, booking, route, nanny, codes in db.execute(
            query.add_columns(TaxiPreferences.codes).order_by(Booking.id.desc())):
        if nanny and not approved and job.state == "waiting":
            continue
        row = dict(id=booking.id, nanny=nanny is not None, state=job.state, fare=booking.total_price,
                   tariff=route.route_name, km=job.km, pickup=local_time(route.departure_time))
        if job.state == "waiting" or job.state in ACTIVE:
            row["minutes"] = ceil((route.arrival_time - route.departure_time).total_seconds() / 60)
            row["preferences"] = codes.split(",") if codes else []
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
                          position=live_position(job, pickup, tracking),
                          pos=start, end=end, entrance=pickup.entrance, path=drive(start, end))
    history.sort(key=lambda item: item["finished"], reverse=True)
    recent = db.scalars(select(RideReview).where(RideReview.driver_id == driver_id)
                        .order_by(RideReview.created_at.desc(), RideReview.booking_id.desc()).limit(10))
    reviews = [dict(stars=r.stars, comment=r.comment, date=local_time(r.created_at, "%Y-%m-%d"))
               for r in recent]
    return dict(vehicle=vehicle(db,driver_id), paused=paused, rating=rating(db, driver_id), reviews=reviews, active=active, offers=[] if active else offers, history=history,
                earnings=sum(item["fare"] for item in history))


class Confirmation(BaseModel):
    pin: str | None = Field(default=None, pattern=r"^[0-9]{6}$")


def new_code(previous=None):
    code = previous
    while code == previous:
        code = f"{randbelow(1000000):06d}"
    return code


def confirm_nanny(db, job, booking_id, pin):
    # Called under the dispatch lock, after assignment and transition checks.
    entry = db.get(NannyPin, job.segment_id)
    now = datetime.utcnow()
    if entry and entry.blocked_until and entry.blocked_until > now:
        raise HTTPException(429, "Try again later.")
    if not entry or not pin:
        raise HTTPException(409, "Passenger confirmation required.")
    if entry.code != pin:
        entry.failures += 1
        if entry.failures >= 5:
            entry.failures = 0
            entry.blocked_until = now + timedelta(minutes=5)
            record(db, job.driver_id, "nanny_pin_locked", "booking", booking_id)
        db.commit()  # Persist throttling without advancing the dispatch.
        raise HTTPException(429 if entry.blocked_until and entry.blocked_until > now else 409,
                            "Confirmation unavailable.")
    pickup = job.state == "arrived"
    record(db, job.driver_id, "nanny_pin_pickup" if pickup else "nanny_pin_handoff", "booking", booking_id)
    if pickup:
        entry.code = new_code(entry.code)
        entry.failures = 0
        entry.blocked_until = None
    else:
        db.delete(entry)


def advance(db, driver_id, booking_id, state, pin=None):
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
        if shared_driver(db, driver_id) and not booking.user.email.endswith("@demo.lezdezhet.test"):
            raise PermissionError("Shared drivers can only access demo rides.")
        if state == "accepted":
            if db.get(DriverPause, driver_id):
                raise HTTPException(409, "Resume offers before accepting a ride.")
            if db.get(NannyRide, job.segment_id) and not db.get(NannyDriver, driver_id):
                raise PermissionError("Driver approval required.")
            if status(job, route) == "expired":
                raise ValueError("Order expired.")
            if db.scalar(select(TaxiDispatch.segment_id).where(
                    TaxiDispatch.driver_id == driver_id, TaxiDispatch.state.in_(ACTIVE))):
                raise ValueError("Finish your active trip first.")
            job.driver_id = driver_id
        elif job.driver_id != driver_id:
            raise PermissionError("This order belongs to another driver.")
        if state in ("riding", "completed") and db.get(NannyRide, job.segment_id):
            confirm_nanny(db, job, booking_id, pin)
        job.state = state
        if state == "completed":
            tracking = db.get(TaxiTracking, job.segment_id)
            if tracking:
                tracking.clear_position()
            job.completed_at = datetime.utcnow()
            notifications.close_chat(db, booking)
            booking.status = "completed"
            booking.legs[0].segment_status = "completed"
        notifications.notify(db, booking, state)
        record(db, driver_id, "taxi_" + state, "booking", booking.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return board(db, driver_id)
