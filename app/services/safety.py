"""Short-lived, revocable ride capabilities. Never persist a raw link or GPS history."""
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Literal
from app.models import AuditLog, NannyPin, NannyRide, BookingSegment
from app.services.audit import record
from secrets import token_urlsafe

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, update

from app.models import Booking, DriverVehicle, RideShare, TaxiDispatch, TaxiTracking, User
from app.services import driver


class Vehicle(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    model: str = Field(min_length=1, max_length=50, pattern=r"^[\p{L}\p{N} .-]+$")
    color: str = Field(min_length=1, max_length=30, pattern=r"^[\p{L} -]+$")
    plate: str = Field(min_length=3, max_length=15, pattern=r"^[\p{L}\p{N}][\p{L}\p{N} -]+$")


class Capability(BaseModel):
    token: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$")


def save_vehicle(db, uid, body):
    db.execute(update(User).where(User.id == uid).values(id=User.id))
    if db.scalar(select(TaxiDispatch.segment_id).filter(
            TaxiDispatch.driver_id == uid, TaxiDispatch.state.in_(driver.ACTIVE))):
        raise HTTPException(409, "Finish the current ride first.")
    db.merge(DriverVehicle(driver_id=uid, **body.model_dump()))
    db.commit()
    return body


def issue(db, uid, booking_id):
    row = db.execute(driver.orders().where(
        Booking.user_id == uid, Booking.id == booking_id,
        Booking.status.in_(("confirmed", "rescheduled"))).with_for_update()).first()
    if not row or driver.status(row[0], row[2]) not in ("waiting", *driver.ACTIVE):
        raise HTTPException(404, "No active ride.")
    token = token_urlsafe(32)
    expires = datetime.utcnow() + timedelta(hours=2)
    db.merge(RideShare(booking_id=booking_id, digest=sha256(token.encode()).hexdigest(), expires_at=expires))
    db.commit()
    return {"token":token,"expires":expires.isoformat()+"Z"}


def revoke(db, uid, booking_id):
    db.execute(delete(RideShare).where(RideShare.booking_id == booking_id,
               RideShare.booking_id.in_(select(Booking.id).where(Booking.user_id == uid))))
    db.commit()
    return {"ok":True}


def lookup(db, token):
    now = datetime.utcnow()
    row = db.execute(driver.orders().join(RideShare, RideShare.booking_id == Booking.id)
                     .outerjoin(TaxiTracking, TaxiTracking.segment_id == TaxiDispatch.segment_id)
                     .add_columns(TaxiTracking)
                     .where(RideShare.digest == sha256(token.encode()).hexdigest(),
                            RideShare.expires_at > now)).first()
    if not row:
        raise HTTPException(404, "Link unavailable.")
    job, booking, route, fix = row
    state = driver.status(job, route)
    if state not in ("waiting", *driver.ACTIVE, "completed"):
        raise HTTPException(404, "Link unavailable.")
    point = None
    if (state == "riding" and booking.status in ("confirmed","rescheduled")
            and fix and fix.updated_at and now - fix.updated_at < timedelta(seconds=45)
            and fix.accuracy is not None and fix.accuracy <= 150):
        point = [round(fix.longitude,3), round(fix.latitude,3)]
    return {"state":state,"position":point}


class Report(BaseModel):
    reason: Literal["vehicle", "driver", "support", "boarded"]


def owned_dispatch(db, uid, booking_id):
    # Same serialization point as driver.advance, including on SQLite.
    db.execute(update(TaxiDispatch).where(TaxiDispatch.segment_id.in_(
        select(BookingSegment.route_segment_id).join(Booking, Booking.id == BookingSegment.booking_id)
        .where(Booking.id == booking_id, Booking.user_id == uid)
    )).values(state=TaxiDispatch.state))
    job = db.scalar(driver.orders().where(Booking.user_id == uid, Booking.id == booking_id))
    if not job or not job.driver_id:
        raise HTTPException(404, "Ride unavailable.")
    return job


def reveal_pin(db, uid, booking_id):
    job = owned_dispatch(db, uid, booking_id)
    if job.state not in ("arrived", "riding") or not db.get(NannyRide, job.segment_id):
        raise HTTPException(404, "Confirmation unavailable.")
    entry = db.get(NannyPin, job.segment_id)
    if not entry:
        entry = NannyPin(segment_id=job.segment_id, code=driver.new_code())
        db.add(entry)
    result = {"pin": entry.code, "stage": job.state}
    db.commit()
    return result


def report(db, uid, booking_id, reason):
    job = owned_dispatch(db, uid, booking_id)
    if reason == "boarded" and (job.state not in ("arrived", "riding")
                                or db.get(NannyRide, job.segment_id)
                                or not db.get(DriverVehicle, job.driver_id)):
        raise HTTPException(409, "Boarding confirmation unavailable.")
    action = "safety_" + reason
    if not db.scalar(select(AuditLog.id).filter_by(
            actor_id=uid, target_type="booking", target_id=booking_id, action=action)):
        record(db, uid, action, "booking", booking_id)
        if reason != "boarded":
            from app.services import support
            support.create(db, uid, reason, booking_id)
    db.commit()
    return {"recorded": True}
