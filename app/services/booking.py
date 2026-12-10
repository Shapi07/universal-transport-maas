"""Atomic simulated checkout, cancellation, and operator pass verification."""

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import secrets
from uuid import uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.config import UserRole, settings
from app.models import Booking, BookingSettlement, OperatorSegmentGrant, RouteSegment, SegmentCapacity, User
from app.services.auth import session_user

ACTIVE = ("confirmed", "rescheduled")
DEFAULT_SEATS = {"bus": 35, "train": 120, "taxi": 4}


def _lock_segments(db: Session, ids: list[int]) -> list[RouteSegment]:
    # UPDATE locks the rows in PostgreSQL and acquires the write lock in SQLite.
    for segment_id in sorted(ids):
        db.execute(
            update(RouteSegment).where(RouteSegment.id == segment_id)
            .values(id=RouteSegment.id).execution_options(synchronize_session=False)
        )
    by_id = {
        segment.id: segment for segment in db.scalars(
            select(RouteSegment).where(RouteSegment.id.in_(ids)).execution_options(populate_existing=True)
        )
    }
    return [by_id[segment_id] for segment_id in ids if segment_id in by_id]


def _seat_counts(db: Session, ids: set[int]) -> dict[int, int]:
    counts = dict.fromkeys(ids, 0)
    for booking in db.scalars(select(Booking).where(func.lower(Booking.status).in_(ACTIVE))):
        for segment_id in ids.intersection(booking.segment_ids):
            counts[segment_id] += 1
    return counts


def _capacity(db: Session, segment: RouteSegment) -> int:
    configured = db.get(SegmentCapacity, segment.id)
    return configured.seats if configured else DEFAULT_SEATS.get(segment.transport_type.lower(), 20)


def _cents(amount: float) -> int:
    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def create_passenger_booking(
    db: Session, user_id: int, segment_ids: list[int], payment_method: str = "mock_credit_card",
    *, checkout_id: str | None = None, expected_total: float | None = None,
) -> Booking:
    if not segment_ids or len(segment_ids) != len(set(segment_ids)):
        raise ValueError("Select existing, distinct segments to book.")
    if payment_method != "mock_credit_card":
        raise ValueError("Only simulated payment is available.")
    request_id = checkout_id or str(uuid4())
    try:
        segments = _lock_segments(db, segment_ids)
        receipt = db.scalar(select(BookingSettlement).where(BookingSettlement.checkout_id == request_id))
        if receipt:
            existing = db.get(Booking, receipt.booking_id)
            if existing is None or existing.user_id != user_id or existing.segment_ids != segment_ids:
                raise ValueError("This checkout reference was already used.")
            db.commit()
            return existing

        user = db.get(User, user_id)
        if user is None or user.role.upper() != UserRole.PASSENGER.value:
            raise ValueError("Passenger account not found.")
        now = datetime.utcnow()
        if len(segments) != len(segment_ids) or any(
            segment.status.lower() == "cancelled" or segment.departure_time <= now
            or segment.arrival_time <= segment.departure_time for segment in segments
        ):
            raise ValueError("A selected segment is unavailable.")
        minimum = timedelta(minutes=settings.default_connection_buffer_minutes)
        if any(
            left.destination.strip().casefold() != right.origin.strip().casefold()
            or right.departure_time < left.arrival_time + minimum
            for left, right in zip(segments, segments[1:])
        ):
            raise ValueError("The itinerary no longer has a valid connection.")
        total_cents = _cents(sum(Decimal(str(segment.price)) for segment in segments))
        if expected_total is not None and total_cents != _cents(expected_total):
            raise ValueError("The fare changed. Select the route again to review the new price.")
        counts = _seat_counts(db, set(segment_ids))
        for segment in segments:
            if counts[segment.id] >= _capacity(db, segment):
                raise ValueError(f"No seats available on {segment.segment_code}.")

        booking = Booking(
            user_id=user_id, segment_ids=segment_ids, total_price=total_cents / 100,
            qr_code_payload="", status="confirmed",
        )
        db.add(booking)
        db.flush()
        booking.qr_code_payload = f"LEZDEZHET:{booking.booking_reference}:{secrets.token_urlsafe(24)}"
        db.add(BookingSettlement(booking_id=booking.id, checkout_id=request_id, paid_cents=total_cents))
        db.commit()
        return booking
    except Exception:
        db.rollback()
        raise


def cancel_booking(db: Session, user_id: int, booking_id: int) -> int:
    try:
        booking = db.get(Booking, booking_id)
        if booking is None or booking.user_id != user_id:
            raise ValueError("Booking not found.")
        segments = _lock_segments(db, booking.segment_ids)
        db.refresh(booking)
        receipt = db.get(BookingSettlement, booking_id)
        if booking.status.lower() == "cancelled":
            db.commit()
            return (receipt.refund_cents or 0) if receipt else 0
        now = datetime.utcnow()
        departure = min((segment.departure_time for segment in segments), default=now)
        if booking.status.lower() not in ACTIVE or departure <= now:
            raise ValueError("Only upcoming bookings can be cancelled.")
        refund = 0
        if receipt:
            rate = settings.cancellation_policy.calculate_refund_rate(departure, now)
            refund = _cents(Decimal(receipt.paid_cents) * Decimal(str(rate)) / 100)
            receipt.refund_cents = refund
        booking.status = "cancelled"
        db.commit()
        return refund
    except Exception:
        db.rollback()
        raise


def assigned_segments(db: Session, operator_id: int) -> list[RouteSegment]:
    return list(db.scalars(
        select(RouteSegment).join(OperatorSegmentGrant, OperatorSegmentGrant.segment_id == RouteSegment.id)
        .where(OperatorSegmentGrant.user_id == operator_id)
        .order_by(RouteSegment.departure_time, RouteSegment.id)
    ))


def set_operator_segments(db: Session, token: str, user_id: int, segment_ids: list[int]) -> None:
    actor = session_user(db, token)
    user = db.get(User, user_id)
    if actor is None or actor.role != UserRole.ADMIN.value:
        raise PermissionError("Administrator access is required.")
    if user is None or user.role != UserRole.OPERATOR.value:
        raise ValueError("Assign departures to an operator account.")
    ids = set(segment_ids)
    existing = set(db.scalars(select(RouteSegment.id).where(RouteSegment.id.in_(ids))))
    if existing != ids:
        raise ValueError("An assigned departure no longer exists.")
    db.execute(delete(OperatorSegmentGrant).where(OperatorSegmentGrant.user_id == user_id))
    db.add_all(OperatorSegmentGrant(user_id=user_id, segment_id=segment_id) for segment_id in sorted(ids))
    db.commit()


def verify_pass(db: Session, token: str, segment_id: int, payload: str) -> bool:
    operator = session_user(db, token)
    if operator is None or operator.role != UserRole.OPERATOR.value:
        raise PermissionError("Operator access is required.")
    if db.get(OperatorSegmentGrant, (operator.id, segment_id)) is None:
        raise PermissionError("This departure is not assigned to your account.")
    segment = db.get(RouteSegment, segment_id)
    payload = payload.strip()
    if (segment is None or segment.status.lower() == "cancelled"
            or segment.arrival_time <= datetime.utcnow()
            or not payload.startswith("LEZDEZHET:") or len(payload) > 128):
        return False
    booking = db.scalar(select(Booking).where(
        Booking.qr_code_payload == payload, func.lower(Booking.status).in_(ACTIVE),
    ))
    return booking is not None and segment_id in booking.segment_ids
