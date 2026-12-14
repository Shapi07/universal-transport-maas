"""Standalone demo taxi orders. Serialize changes with SQLite's writer lock."""
from datetime import datetime, timedelta

from sqlalchemy import select, update, or_

from app.models import Booking, BookingSegment, RouteSegment, TaxiDispatch, TaxiPickup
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
            active = dict(**row, origin=route.origin, destination=route.destination,
                          pos=start, end=end, entrance=pickup.entrance, path=drive(start, end))
    history.sort(key=lambda item: item["finished"], reverse=True)
    return dict(active=active, offers=[] if active else offers, history=history,
                earnings=sum(item["fare"] for item in history))


def advance(db, driver_id, booking_id, state):
    try:
        # Acquire the write lock before checking ownership and the one-ride limit.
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
            job.completed_at = datetime.utcnow()
            booking.status = "completed"
            booking.legs[0].segment_status = "completed"
        record(db, driver_id, "taxi_" + state, "booking", booking.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return board(db, driver_id)
