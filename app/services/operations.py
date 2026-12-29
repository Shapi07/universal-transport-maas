"""Authorization boundary for all operator mutations."""
import math

from app.config import UserRole
from app.models import OperatorSegmentGrant, SegmentCapacity
from app.services.auth import session_user
from app.services.audit import record
from app.services.booking import _capacity, _seat_counts


def require_segment_actor(db, token, segment_id):
    actor = session_user(db, token)
    if actor is None or actor.role not in (UserRole.ADMIN.value, UserRole.OPERATOR.value):
        raise PermissionError("Operator or administrator access is required.")
    if actor.role == UserRole.OPERATOR.value and db.get(OperatorSegmentGrant, (actor.id, segment_id)) is None:
        raise PermissionError("This departure is not assigned to your account.")
    return actor


def update_departure(db, token, segment_id, *, fare, capacity):
    try:
        actor = require_segment_actor(db, token, segment_id)
        if not math.isfinite(fare) or fare < 0 or type(capacity) is not int or capacity < 1:
            raise ValueError("Enter a nonnegative fare and a positive integer capacity.")
        from app.services.disruption_engine import lock_for_release, retry_waiting
        routes, waiting, candidates = lock_for_release(db, [segment_id])
        if not routes:
            raise ValueError("Departure not found.")
        if capacity < _seat_counts(db, {segment_id})[segment_id]:
            raise ValueError("Capacity cannot be lower than active reservations.")
        route = routes[0]
        old_capacity = _capacity(db, route)
        if route.price != fare:
            record(db, actor.id, "fare_changed", "route_segment", segment_id, f"{route.price} -> {fare}")
            route.price = fare
        seats = db.get(SegmentCapacity, segment_id)
        if seats is None or seats.seats != capacity:
            record(db, actor.id, "capacity_changed", "route_segment", segment_id, str(capacity))
            if seats is None:
                db.add(SegmentCapacity(segment_id=segment_id, seats=capacity))
            else:
                seats.seats = capacity
        if capacity > old_capacity:
            retry_waiting(db, actor.id, waiting, candidates)
        db.commit()
    except Exception:
        db.rollback()
        raise
