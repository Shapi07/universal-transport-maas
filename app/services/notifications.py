"""Transactional inbox. Callers own the transaction. Never store GPS, names or QR data."""
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update

from app.models import NannyRide, NannyDriver, DriverPause
from app.models import Notification, TaxiDispatch, User, UserCredential
from app.timeutils import local_time


def notify(db, booking, kind, detail="", *, driver=None, at=None):
    db.add(Notification(user_id=driver or booking.user_id, booking_id=booking.id,
                        role="DRIVER" if driver else "PASSENGER", kind=kind,
                        detail=detail, available_at=at or datetime.utcnow()))


def close_chat(db, booking):
    from app.models import RideMessage
    db.execute(delete(RideMessage).where(RideMessage.booking_id == booking.id))
    db.execute(delete(Notification).where(Notification.booking_id == booking.id, Notification.kind == "chat"))


def schedule(db, booking):
    now = datetime.utcnow()
    db.execute(delete(Notification).where(Notification.booking_id == booking.id,
               Notification.kind == "transfer", Notification.available_at > now))
    if booking.status == "cancelled":
        return
    for leg in booking.legs[1:]:
        due = leg.scheduled_pickup_time - timedelta(minutes=5)
        if due > now and leg.segment_status not in ("cancelled", "missed_connection"):
            notify(db, booking, "transfer", local_time(leg.scheduled_pickup_time), at=due)


def eligible_drivers(passenger, nanny):
    drivers = select(User.id).join(UserCredential, UserCredential.user_id == User.id).where(
        User.role == "DRIVER", UserCredential.suspended.is_(False),
        ~User.id.in_(select(DriverPause.user_id)))
    if not passenger.email.endswith("@demo.lezdezhet.test"):
        drivers = drivers.where(~User.email.endswith("@demo.lezdezhet.test"))
    if nanny:
        drivers = drivers.where(User.id.in_(select(NannyDriver.user_id)))
    return drivers


def booked(db, booking, taxi):
    notify(db, booking, "booked")
    if len(booking.legs) > 1:
        schedule(db, booking)
    if taxi and db.get(TaxiDispatch, booking.segment_ids[0]):
        drivers = eligible_drivers(booking.user, db.get(NannyRide, booking.segment_ids[0]) is not None)
        for driver in db.scalars(drivers):
            notify(db, booking, "offer", driver=driver)


def nearby(db, booking):
    exists = select(Notification.id).filter_by(booking_id=booking.id, kind="near")
    if db.scalar(exists) is None:
        notify(db, booking, "near")


def changed(db, booking, segment_id, cancelled, minutes, taxis, unresolved):
    notify(db, booking, "disrupted" if cancelled else "delay", "" if cancelled else str(minutes))
    if unresolved:
        notify(db, booking, "help")
    for taxi in taxis:
        notify(db, booking, "shift", taxi["new_pickup"])
    for leg in booking.legs:
        if leg.route_segment.transport_type.upper() != "TAXI":
            continue
        job = db.get(TaxiDispatch, leg.route_segment_id)
        if job and job.driver_id and job.state in ("accepted", "arrived", "riding"):
            if cancelled and leg.route_segment_id == segment_id:
                notify(db, booking, "disrupted", driver=job.driver_id)
            elif leg.route_segment_id == segment_id or leg.segment_status == "rescheduled":
                notify(db, booking, "shift", local_time(leg.scheduled_pickup_time), driver=job.driver_id)
    schedule(db, booking)


def scope(user):
    return (Notification.user_id == user.id, Notification.role == user.role,
            Notification.available_at <= datetime.utcnow())


def feed(db, user, limit, offset=0):
    filters = scope(user)
    rows = db.scalars(select(Notification).where(*filters).order_by(
        Notification.available_at.desc(), Notification.id.desc()).offset(offset).limit(limit + 1)).all()
    unread = db.scalar(select(func.count()).select_from(Notification).where(
        *filters, Notification.read_at.is_(None)))
    return dict(unread=unread, more=len(rows) > limit, items=[
        dict(id=row.id, booking=row.booking_id, kind=row.kind, detail=row.detail,
             time=local_time(row.available_at), read=row.read_at is not None)
        for row in rows[:limit]])


def mark_read(db, user, ids):
    db.execute(update(Notification).where(*scope(user), Notification.id.in_(ids),
               Notification.read_at.is_(None)).values(read_at=datetime.utcnow()))
    db.commit()
    return {"ok": True}
