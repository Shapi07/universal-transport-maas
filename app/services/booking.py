"""Atomic simulated checkout, cancellation, and operator pass verification."""

from datetime import datetime, timedelta
from decimal import Decimal
from app.services.fares import cents as _cents, fare_cents, FareTier
from app.models import BookingDiscount, Benefit, LegPayment
import secrets
from uuid import uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.config import UserRole, settings
from app.models import CarRental, TaxiTracking, TaxiDispatch, ConnectionReceipt, TaxiRide, CityRide, Booking, BookingSegment, BookingSettlement, OperatorSegmentGrant, RouteSegment, SegmentCapacity, User
from app.services.auth import session_user
from app.services.audit import record
from app.services import notifications, wallet
from app.timeutils import departure_at
from app.services.walking_transfers import WalkingTransfers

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
    for route_id, count in db.execute(
        select(BookingSegment.route_segment_id, func.count()).join(Booking)
        .where(func.lower(Booking.status).in_(ACTIVE), BookingSegment.route_segment_id.in_(ids),
               BookingSegment.segment_status.notin_(["cancelled", "missed_connection"]))
        .group_by(BookingSegment.route_segment_id)
    ):
        counts[route_id] = count
    # Overlapping sections of the same bus share its seats.
    for ride in db.scalars(select(CityRide).where(CityRide.segment_id.in_(ids))):
        loads = [0] * ride.end_index
        for a, b in db.execute(
            select(CityRide.start_index, CityRide.end_index)
            .join(BookingSegment, BookingSegment.route_segment_id == CityRide.segment_id)
            .join(Booking, Booking.id == BookingSegment.booking_id)
            .where(CityRide.trip_id == ride.trip_id, func.lower(Booking.status).in_(ACTIVE),
                   BookingSegment.segment_status.notin_(["cancelled", "missed_connection"]))
        ):
            for i in range(max(a, ride.start_index), min(b, ride.end_index)):
                loads[i] += 1
        counts[ride.segment_id] = max(loads)
    return counts


def _capacity(db: Session, segment: RouteSegment) -> int:
    configured = db.get(SegmentCapacity, segment.id)
    return configured.seats if configured else DEFAULT_SEATS.get(segment.transport_type.lower(), 20)


def create_passenger_booking(
    db: Session, user_id: int, segment_ids: list[int], payment_method: str = "mock_credit_card",
    *, checkout_id: str | None = None, expected_total: float | None = None,
    heavy_luggage: bool = False, reduced_mobility: bool = False, city: bool = False, taxi: bool = False,
    rental: bool = False, connection_digest: str | None = None, fare_tier: FareTier = "standard",
) -> Booking:
    if not segment_ids or len(segment_ids) != len(set(segment_ids)):
        raise ValueError("Select existing, distinct segments to book.")
    if payment_method != "mock_credit_card":
        raise ValueError("Only simulated payment is available.")
    request_id = checkout_id or str(uuid4())
    try:
        segments = _lock_segments(db, segment_ids)
        if not rental and any(s.transport_type == "CAR" for s in segments):
            raise ValueError("Use car checkout.")
        if not taxi and db.scalar(select(TaxiRide.segment_id).where(TaxiRide.segment_id.in_(segment_ids))):
            raise ValueError("Use taxi checkout.")
        if not city and db.scalar(select(CityRide.segment_id).where(CityRide.segment_id.in_(segment_ids))):
            raise ValueError("Use city checkout for scheduled buses.")
        receipt = db.scalar(select(BookingSettlement).where(BookingSettlement.checkout_id == request_id))
        if receipt:
            existing = db.get(Booking, receipt.booking_id)
            if existing is None or existing.user_id != user_id or existing.segment_ids != segment_ids:
                raise ValueError("This checkout reference was already used.")
            saved = db.get(BookingDiscount, existing.id)
            applied = fare_tier if any(s.transport_type.upper() == "BUS" and s.price > 0 for s in segments) else "standard"
            if (saved.tier if saved else "standard") != applied:
                raise ValueError("Checkout reference already used for a different fare.")
            db.commit()
            return existing

        user = db.get(User, user_id)
        if user is None or user.role.upper() != UserRole.PASSENGER.value:
            raise ValueError("Passenger account not found.")
        now = datetime.utcnow()
        if len(segments) != len(segment_ids) or any(
            segment.status.lower() == "cancelled" or (not rental and departure_at(segment) <= now)
            or segment.arrival_time <= segment.departure_time for segment in segments
        ):
            raise ValueError("A selected segment is unavailable.")
        walking = WalkingTransfers(heavy_luggage=heavy_luggage, reduced_mobility=reduced_mobility)
        if any(
            (left.destination.strip().casefold() != right.origin.strip().casefold()
             and not (connection_digest and left.destination == "Железнодорожный вокзал"
                      and right.origin == "Aktobe Station"))
            or departure_at(right) < departure_at(left) + (left.arrival_time - left.departure_time)
            + timedelta(minutes=walking.minimum(left, right).minutes)
            for left, right in zip(segments, segments[1:])
        ):
            raise ValueError("The itinerary no longer has a valid connection.")
        base_cents = sum(_cents(s.price) for s in segments)
        charges = [fare_cents(s.price, s.transport_type, fare_tier) for s in segments]
        total_cents = sum(charges)
        if total_cents < base_cents:
            benefit = db.get(Benefit, user_id, with_for_update=True)
            if not benefit or benefit.tier != fare_tier or benefit.state() != "approved":
                raise PermissionError("An approved, current fare benefit is required.")
        if expected_total is not None and total_cents != _cents(expected_total):
            raise ValueError("The fare changed. Select the route again to review the new price.")
        counts = _seat_counts(db, set(segment_ids))
        for segment in segments:
            if counts[segment.id] >= _capacity(db, segment):
                raise ValueError(f"No seats available on {segment.segment_code}.")

        booking = Booking(
            user_id=user_id, segments_json="[]", total_price=total_cents / 100,
            legs=[BookingSegment(route_segment=segment, segment_order=index,
                  scheduled_pickup_time=departure_at(segment), segment_status="confirmed")
                  for index, segment in enumerate(segments)],
            qr_code_payload="", status="confirmed",
        )
        db.add(booking)
        db.flush()
        booking.qr_code_payload = f"LEZDEZHET:{booking.booking_reference}:{secrets.token_urlsafe(24)}"
        if base_cents > total_cents:
            db.add(BookingDiscount(booking_id=booking.id, tier=fare_tier, saved_cents=base_cents-total_cents))
        if connection_digest:
            db.add(ConnectionReceipt(booking_id=booking.id, digest=connection_digest))
        db.add_all(LegPayment(segment_link_id=leg.segment_link_id, amount_cents=charges[leg.segment_order])
                   for leg in booking.legs)
        wallet.charge(db, booking, total_cents)
        db.add(BookingSettlement(booking_id=booking.id, checkout_id=request_id, paid_cents=total_cents))
        notifications.booked(db, booking, taxi)
        db.commit()
        return booking
    except Exception:
        db.rollback()
        raise


def cancel_booking(db: Session, user_id: int, booking_id: int, *, admin_token: str | None = None,
                   support_refund: bool = False) -> int:
    try:
        actor = session_user(db, admin_token) if admin_token else db.get(User, user_id)
        if admin_token and (actor is None or actor.role != UserRole.ADMIN.value):
            raise PermissionError("Administrator access is required.")
        booking = db.get(Booking, booking_id)
        if actor is None or booking is None or (not admin_token and booking.user_id != user_id):
            raise ValueError("Booking not found.")
        from app.services.disruption_engine import lock_for_release, retry_waiting
        _, waiting, candidates = lock_for_release(db, booking.segment_ids)
        db.refresh(booking)
        receipt = db.get(BookingSettlement, booking_id)
        if support_refund and (not admin_token or not receipt or receipt.paid_cents <= 0
                               or receipt.refund_cents is not None or booking.status.lower() not in ACTIVE):
            raise ValueError("Refund unavailable.")
        if booking.status.lower() == "cancelled":
            db.commit()
            return (receipt.refund_cents or 0) if receipt else 0
        now = datetime.utcnow()
        departure = min((leg.scheduled_pickup_time for leg in booking.legs), default=now)
        car = db.get(CarRental, booking.segment_ids[0]) if booking.legs[0].route_segment.transport_type == "CAR" else None
        if car:
            if car.state != "reserved" or car.expires_at <= now:
                raise ValueError("Only an unused reservation can be refunded.")
            car.state, car.active_car = "cancelled", None
        dispatch = None
        if len(booking.legs) == 1 and booking.legs[0].route_segment.transport_type == "TAXI":
            dispatch = db.get(TaxiDispatch, booking.segment_ids[0], with_for_update=True)
        if booking.status.lower() not in ACTIVE or (departure <= now and not admin_token and not dispatch and not car):
            raise ValueError("Only upcoming bookings can be cancelled.")
        if dispatch:
            if dispatch.state in ("riding", "completed") and (not admin_token or support_refund):
                raise ValueError("This taxi ride has already started.")
            dispatch.state = "cancelled"
            notifications.close_chat(db, booking)
            tracking = db.get(TaxiTracking, dispatch.segment_id)
            if tracking:
                tracking.clear_position()
        refund = 0
        if receipt:
            rate = 1 if admin_token or dispatch or car else settings.cancellation_policy.calculate_refund_rate(departure, now)
            refund = _cents(Decimal(receipt.paid_cents) * Decimal(str(rate)) / 100)
            receipt.refund_cents = refund
            wallet.refund(db, booking, refund)
        booking.status = "cancelled"
        for leg in booking.legs:
            leg.segment_status = "cancelled"
        record(db, actor.id, "forced_refund" if admin_token else "passenger_refund", "booking", booking.id,
               f"simulated_refund_cents={refund}")
        notifications.schedule(db, booking)
        notifications.notify(db, booking, "refund", f"{refund / 100:g}")
        if dispatch and dispatch.driver_id:
            notifications.notify(db, booking, "cancelled", driver=dispatch.driver_id)
        retry_waiting(db, actor.id, waiting, candidates)
        if not support_refund:  # Support commits the decision and refund together.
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
    record(db, actor.id, "departure_assignments_changed", "user", user_id, str(sorted(ids)))
    db.commit()


def verify_pass(db: Session, token: str, segment_id: int, payload: str) -> bool:
    operator = session_user(db, token)
    if operator is None or operator.role != UserRole.OPERATOR.value:
        raise PermissionError("Operator access is required.")
    if db.get(OperatorSegmentGrant, (operator.id, segment_id)) is None:
        raise PermissionError("This departure is not assigned to your account.")
    segment = db.get(RouteSegment, segment_id)
    payload = payload.strip()
    booking = None
    valid = False
    if segment is not None and segment.status.lower() != "cancelled" and payload.startswith("LEZDEZHET:") and len(payload) <= 128:
        booking = db.scalar(select(Booking).where(
            Booking.qr_code_payload == payload, func.lower(Booking.status).in_(ACTIVE)))
        if booking:
            valid = any(leg.route_segment_id == segment_id and leg.segment_status not in ("cancelled", "missed_connection")
                        and leg.arrival_time > datetime.utcnow() for leg in booking.legs)
    record(db, operator.id, "qr_validation", "route_segment", segment_id,
           f"valid={valid}; booking_id={booking.id if booking else 'unknown'}")
    db.commit()
    return valid
