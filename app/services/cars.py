"""Simulated car sharing. No connection to physical vehicles."""
from datetime import datetime, timedelta
from secrets import compare_digest
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.models import Booking, BookingSettlement, CarRental, RouteSegment, User
from app.services import booking
from app.services.audit import record

FLEET = {
    "AK-01": ("Hyundai Accent", "KeruenCity"),
    "AK-02": ("Kia Rio", "Aktobe Station"),
    "AK-03": ("Toyota Corolla", "Batys-2"),
}
PRICE = 1200


class Purchase(BaseModel):
    car_id: str
    expected_total: int
    checkout_id: UUID


class Key(BaseModel):
    key: str = Field(max_length=256)


def fleet(db):
    busy = set(db.scalars(select(CarRental.active_car).where(CarRental.expires_at > datetime.utcnow())))
    return [dict(id=k, model=model, station=station, price=PRICE, available=k not in busy)
            for k, (model, station) in FLEET.items()]


def purchase(db, user_id, body):
    if body.car_id not in FLEET or body.expected_total != PRICE:
        raise ValueError("Check the vehicle and rental price.")
    key = str(body.checkout_id)
    db.execute(update(User).where(User.id == user_id).values(id=User.id))
    receipt = db.scalar(select(BookingSettlement).filter_by(checkout_id=key))
    if receipt:
        item = db.get(Booking, receipt.booking_id)
        rental = db.get(CarRental, item.segment_ids[0])
        if item.user_id != user_id or not rental or rental.car_id != body.car_id:
            raise ValueError("Checkout reference already used.")
        return item
    now = datetime.utcnow()
    db.execute(update(CarRental).where(CarRental.active_car == body.car_id,
                                       CarRental.expires_at <= now).values(active_car=None))
    model, station = FLEET[body.car_id]
    end = now + timedelta(hours=1)
    segment = RouteSegment(transport_type="CAR", route_name=f"{model} · {body.car_id}",
                           operator_name="Aktobe Car Demo", origin=station, destination=station,
                           departure_time=now, arrival_time=end, price=PRICE)
    db.add(segment)
    db.flush()
    db.add(CarRental(segment_id=segment.id, car_id=body.car_id, active_car=body.car_id,
                     state="reserved", expires_at=end))
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Car already reserved.") from exc
    return booking.create_passenger_booking(db, user_id, [segment.id], checkout_id=key,
                                            expected_total=PRICE, rental=True)


def control(db, user_id, booking_id, action, key):
    item = db.get(Booking, booking_id)
    if not item or item.user_id != user_id or not compare_digest(item.qr_code_payload.encode(), key.encode()):
        raise PermissionError("Invalid rental key.")
    booking._lock_segments(db, item.segment_ids)
    db.refresh(item)
    rental = db.get(CarRental, item.segment_ids[0], populate_existing=True)
    allowed = {"reserved": {"unlock"}, "unlocked": {"lock"}, "locked": {"unlock", "finish"}}
    if (not rental or item.status != "confirmed" or not rental.active_car
            or rental.expires_at <= datetime.utcnow() or action not in allowed.get(rental.state, set())):
        raise ValueError("Key expired or action unavailable.")
    rental.state = {"unlock":"unlocked", "lock":"locked", "finish":"completed"}[action]
    if action == "finish":
        rental.active_car = None
        item.status = item.legs[0].segment_status = "completed"
    record(db, user_id, "car_" + action, "booking", item.id)
    db.commit()
    return item
