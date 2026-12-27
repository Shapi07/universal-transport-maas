"""Messages exist only for the current passenger and assigned driver."""
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import HTTPException
from pydantic import Field, field_validator
from sqlalchemy import func, select, update

from app.models import Booking, Notification, RideMessage, TaxiDispatch
from app.schemas import Input
from app.services import driver, notifications
from app.timeutils import local_time


class Send(Input):
    text: str = Field(min_length=1, max_length=500)
    nonce: UUID

    @field_validator("text")
    @classmethod
    def clean(cls, value):
        value = value.strip()
        if not value or any(ord(c) < 32 and c != "\n" for c in value):
            raise ValueError("Invalid message.")
        return value


class Read(Input):
    through: int = Field(strict=True, gt=0, le=2147483647)


def participant(db, user, ride, *, write=False):
    member = Booking.user_id == user.id if user.role == "PASSENGER" else TaxiDispatch.driver_id == user.id
    query = driver.orders().where(Booking.id == ride, member,
        Booking.status.in_(("confirmed", "rescheduled")), TaxiDispatch.state.in_(driver.ACTIVE))
    if write:
        # Serialize sends and receipts with dispatch completion, including SQLite.
        active = query.with_only_columns(TaxiDispatch.segment_id).correlate(None)
        db.execute(update(TaxiDispatch).where(TaxiDispatch.segment_id.in_(active))
                   .values(state=TaxiDispatch.state).execution_options(synchronize_session=False))
    row = db.execute(query).first()
    if not row:
        raise HTTPException(404, "Chat unavailable.")
    return row[0], row[1]


def history(db, user, ride):
    participant(db, user, ride)
    rows = db.scalars(select(RideMessage).filter_by(booking_id=ride).order_by(RideMessage.id))
    return [dict(id=m.id, mine=m.sender_id == user.id, text=m.body,
                 time=local_time(m.sent_at), read=m.read_at is not None) for m in rows]


def send(db, user, ride, body):
    job, booking = participant(db, user, ride, write=True)
    keys = dict(booking_id=ride, sender_id=user.id, nonce=str(body.nonce))
    existing = db.scalar(select(RideMessage).filter_by(**keys))
    if existing:
        if existing.body != body.text:
            raise HTTPException(409, "Already sent.")
        return {"id": existing.id}
    recent = select(func.count()).select_from(RideMessage).where(
        RideMessage.booking_id == ride, RideMessage.sender_id == user.id,
        RideMessage.sent_at >= datetime.utcnow() - timedelta(seconds=10))
    if db.scalar(recent) >= 10:
        raise HTTPException(429, "Please slow down.")
    message = RideMessage(**keys, body=body.text)
    db.add(message)
    notifications.notify(db, booking, "chat", driver=job.driver_id if user.role == "PASSENGER" else None)
    db.flush()
    result = {"id": message.id}
    db.commit()
    return result


def mark_read(db, user, ride, through):
    participant(db, user, ride, write=True)
    incoming = (RideMessage.booking_id == ride, RideMessage.sender_id != user.id,
                RideMessage.read_at.is_(None))
    now = datetime.utcnow()
    db.execute(update(RideMessage).where(*incoming, RideMessage.id <= through).values(read_at=now))
    if not db.scalar(select(RideMessage.id).where(*incoming).limit(1)):
        db.execute(update(Notification).where(*notifications.scope(user),
                   Notification.kind == "chat", Notification.booking_id == ride,
                   Notification.read_at.is_(None)).values(read_at=now))
    db.commit()
    return {"ok": True}
