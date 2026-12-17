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
    "AK-01": ("Hyundai Accent", "KeruenCity", [57.193231, 50.289176], 5),
    "AK-02": ("Kia Rio", "Aktobe Station", [57.217318, 50.281875], 5),
    "AK-03": ("Toyota Corolla", "Batys-2", [57.134169, 50.260202], 5),
    "AK-04": ("Kia Sportage", "Sapar", [57.199325, 50.293791], 5),
    "AK-05": ("Hyundai Tucson", "Aqtobe Mall", [57.130548, 50.296999], 5),
    "AK-06": ("Chevrolet Cobalt", "Aqtobe IT Hub", [57.157429, 50.293435], 5),
    "AK-07": ("Toyota Camry", "Dastan Hotel", [57.196204, 50.278098], 5),
    "AK-08": ("Kia Carnival", "Auto City", [57.186064, 50.267506], 7),
    "AK-09": ("Hyundai Sonata", "Arasan De Lux", [57.155285, 50.279493], 5),
    "AK-10": ("Kia K5", "Elegant Hall", [57.213083, 50.254281], 5),
    "AK-11": ("Toyota RAV4", "Express", [57.180954, 50.298574], 5),
    "AK-12": ("Hyundai Elantra", "ACE Tennis", [57.131374, 50.280153], 5),
    "AK-13": ("Kia Cerato", "Eset Batyr 32", [57.148426, 50.315314], 5),
    "AK-14": ("Toyota Yaris", "Compass", [57.144704, 50.286175], 5),
    "AK-15": ("Hyundai Santa Fe", "Eset Batyr 103", [57.166715, 50.296518], 7),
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
    return [dict(id=k, model=model, station=station, pos=pos, seats=seats, price=PRICE, available=k not in busy)
            for k, (model, station, pos, seats) in FLEET.items()]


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
    model, station, _, _ = FLEET[body.car_id]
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
