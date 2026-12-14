"""Reference times and simulated inventory for intercity trains from Aktobe."""
from datetime import date, datetime, time, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select, update

from app.models import OperatorSegmentGrant, RouteSegment, SegmentCapacity, User
from app.services import booking
from app.timeutils import AKTOBE_TZ, local_time, utc_from_local

OPERATOR = "Aktobe Intercity Demo"
# Reference times only. Service dates, fares and inventory are synthetic.
TRAINS = {
    "692Х": ("Атырау", time(16, 57), 923, {"open": 5900, "coupe": 9200}),
    "206Ц": ("Астана", time(17), 1378, {"open": 8300, "coupe": 13400}),
    "034Т": ("Алматы-1", time(23, 47), 1168, {"open": 11500, "coupe": 16800}),
    "007Р": ("Уральск", time(14, 57), 619, {"open": 3900, "coupe": 6500}),
}
COACHES = {"open": ("Плацкарт", 54), "coupe": ("Купе", 36)}


class Purchase(BaseModel):
    number: str
    day: date
    coach: Literal["open", "coupe"]
    expected_total: int = Field(gt=0)
    checkout_id: UUID


def days():
    today = datetime.now(AKTOBE_TZ).date()
    return [today + timedelta(days=i) for i in range(1, 8)]


def title(number, coach):
    return f"№ {number} · {COACHES[coach][0]} · DEMO"


def board(db):
    dates = days()
    existing = {(s.route_name, s.departure_time): s for s in db.scalars(
        select(RouteSegment).filter_by(operator_name=OPERATOR).where(
            RouteSegment.departure_time >= utc_from_local(dates[0], time.min),
            RouteSegment.departure_time <= utc_from_local(dates[-1], time.max)))}
    counts = booking._seat_counts(db, {s.id for s in existing.values()}) if existing else {}
    rows = []
    for day in dates:
        for number, (destination, clock, minutes, prices) in TRAINS.items():
            start = utc_from_local(day, clock)
            classes = {}
            for coach, price in prices.items():
                segment = existing.get((title(number, coach), start))
                left = COACHES[coach][1]
                delay = 0
                if segment:
                    price = segment.price
                    delay = segment.delay_minutes
                    left = 0 if segment.status.lower() == "cancelled" else max(
                        0, booking._capacity(db, segment) - counts[segment.id])
                departure = start + timedelta(minutes=delay)
                classes[coach] = dict(price=price, left=left, departure=local_time(departure),
                                      arrival=local_time(departure + timedelta(minutes=minutes)))
            rows.append(dict(number=number, day=day, destination=destination,
                             departure=local_time(start), arrival=local_time(start + timedelta(minutes=minutes)),
                             classes=classes))
    return rows


def materialize(db, body):
    if body.number not in TRAINS or body.day not in days():
        raise ValueError("Choose an available demo train.")
    destination, clock, minutes, prices = TRAINS[body.number]
    start = utc_from_local(body.day, clock)
    name = title(body.number, body.coach)
    segment = db.scalar(select(RouteSegment).filter_by(
        operator_name=OPERATOR, route_name=name, departure_time=start))
    if segment is None:
        segment = RouteSegment(transport_type="TRAIN", operator_name=OPERATOR, route_name=name,
                               origin="Aktobe Station", destination=destination, departure_time=start,
                               arrival_time=start + timedelta(minutes=minutes), price=prices[body.coach])
        db.add(segment)
        db.flush()
        db.add(SegmentCapacity(segment_id=segment.id, seats=COACHES[body.coach][1]))
        operator = db.scalar(select(User).filter_by(email="operator@demo.lezdezhet.test", role="OPERATOR"))
        if operator:
            db.add(OperatorSegmentGrant(user_id=operator.id, segment_id=segment.id))
        db.flush()
    return segment.id


def purchase(db, user_id, body):
    try:
        # Acquire the SQLite writer lock before checking for a shared departure.
        db.execute(update(User).where(User.id == user_id).values(id=User.id))
        segment_id = materialize(db, body)
        return booking.create_passenger_booking(db, user_id, [segment_id],
            checkout_id=str(body.checkout_id), expected_total=body.expected_total)
    except Exception:
        db.rollback()
        raise
