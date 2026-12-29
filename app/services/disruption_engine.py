"""Booking-specific connection recovery; published route times remain immutable."""
from datetime import datetime, timedelta

from sqlalchemy import func, select, tuple_

from app.models import TaxiRide, Booking, BookingSegment, DisruptionLog, RouteSegment
from app.services.audit import record
from app.services import notifications
from app.services.booking import ACTIVE, _lock_segments, _seat_counts, _capacity
from app.services.operations import require_segment_actor
from app.services.walking_transfers import WalkingTransfers
from app.timeutils import AKTOBE_TZ, departure_at, local_time


def _compatible(route, candidate):
    if route.operator_name != "Aktobe Intercity Demo":
        return True
    # Do not change coach class or move an intercity ticket to another day.
    return (candidate.operator_name == route.operator_name and candidate.route_name == route.route_name
            and local_time(candidate.departure_time)[:10] == local_time(route.departure_time)[:10])


def _replacement(db, booking, leg, ready, previous, walking):
    route = leg.route_segment
    candidates = list(db.scalars(select(RouteSegment).where(
        ~RouteSegment.id.in_(select(TaxiRide.segment_id)),
        RouteSegment.origin == route.origin, RouteSegment.destination == route.destination,
        func.lower(RouteSegment.transport_type) == route.transport_type.lower(),
        func.lower(RouteSegment.status) != "cancelled",
        RouteSegment.arrival_time > RouteSegment.departure_time,
    )))
    candidates.sort(key=lambda candidate: (departure_at(candidate), candidate.id))
    for candidate in candidates:
        if not _compatible(route, candidate):
            continue
        required = ready
        if previous:
            required = max(required, previous.arrival_time + timedelta(minutes=walking.minimum(previous.route_segment, candidate).minutes))
        if candidate.id in booking.segment_ids or departure_at(candidate) < required:
            continue
        if _seat_counts(db, {candidate.id})[candidate.id] < _capacity(db, candidate):
            return candidate
    return None


def _key(route):
    return route.origin, route.destination, route.transport_type.upper()


def lock_for_release(db, released_ids):
    """Lock in checkout order, including possible replacements only when someone is waiting."""
    today = datetime.now(AKTOBE_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    midnight = today.replace(tzinfo=None) - today.utcoffset()
    key = tuple_(RouteSegment.origin, RouteSegment.destination, func.upper(RouteSegment.transport_type))
    released = select(RouteSegment.origin, RouteSegment.destination, func.upper(RouteSegment.transport_type)).where(
        RouteSegment.id.in_(released_ids), func.upper(RouteSegment.transport_type).in_(("BUS", "TRAIN", "TAXI")),
        ~RouteSegment.id.in_(select(TaxiRide.segment_id)),
    )
    waiting = select(BookingSegment.booking_id).join(Booking).join(RouteSegment, BookingSegment.route_segment_id == RouteSegment.id).where(
        func.lower(Booking.status).in_(ACTIVE), BookingSegment.segment_status == "missed_connection",
        BookingSegment.scheduled_pickup_time >= midnight, key.in_(released),
    )
    ids = list(db.scalars(waiting.distinct()))
    if not ids:
        return _lock_segments(db, released_ids), [], []
    affected = select(RouteSegment.origin, RouteSegment.destination, func.upper(RouteSegment.transport_type)).join(
        BookingSegment, BookingSegment.route_segment_id == RouteSegment.id
    ).where(BookingSegment.booking_id.in_(ids), BookingSegment.segment_status == "missed_connection")
    candidates = set(db.scalars(select(RouteSegment.id).where(
        key.in_(affected), ~RouteSegment.id.in_(select(TaxiRide.segment_id)),
        RouteSegment.arrival_time > RouteSegment.departure_time,
        RouteSegment.arrival_time > midnight,
    )))
    locked = _lock_segments(db, sorted(candidates.union(released_ids)))
    return ([r for r in locked if r.id in released_ids], ids,
            [r for r in locked if r.id in candidates and r.status.lower() != "cancelled"])


def _plan_connections(db, ticket, candidates, walking, now):
    """Try later services too if the earliest option breaks a subsequent transfer."""
    legs = ticket.legs
    reserved = set(ticket.segment_ids)

    def plan(index, previous, arrival):
        if index == len(legs):
            return []
        leg = legs[index]
        route = leg.route_segment
        if leg.segment_status != "missed_connection":
            return plan(index + 1, route, leg.arrival_time)
        for candidate in candidates:
            if _key(candidate) != _key(route) or not _compatible(route, candidate):
                continue
            if candidate.id in reserved and candidate.id != route.id:
                continue
            ready = max(now, leg.scheduled_pickup_time)
            if previous:
                buffer = walking.minimum(previous, candidate).minutes
                ready = max(ready, arrival + timedelta(minutes=buffer))
            pickup = departure_at(candidate)
            if candidate.id == route.id and route.transport_type.upper() == "TAXI":
                pickup = max(ready, pickup)
            if pickup < ready or local_time(pickup)[:10] != local_time(leg.scheduled_pickup_time)[:10]:
                continue
            if _seat_counts(db, {candidate.id})[candidate.id] >= _capacity(db, candidate):
                continue
            if candidate.id != route.id:
                reserved.add(candidate.id)
            end = pickup + (candidate.arrival_time - candidate.departure_time)
            tail = plan(index + 1, candidate, end)
            if tail is not None:
                return [(leg, candidate, pickup), *tail]
            if candidate.id != route.id:
                reserved.remove(candidate.id)
        return None

    return plan(0, None, None)


def retry_waiting(db, actor_id, ids, candidates):
    """Plan a complete suffix before claiming any seat. The caller owns the transaction."""
    if not ids or not candidates:
        return
    db.flush()
    now = datetime.utcnow()
    walking = WalkingTransfers()
    candidates.sort(key=lambda r: (departure_at(r), r.id))
    rows = db.scalars(select(Booking).where(
        Booking.id.in_(ids), func.lower(Booking.status).in_(ACTIVE),
        Booking.legs.any(BookingSegment.segment_status == "missed_connection"),
    ).order_by(Booking.created_at, Booking.id).execution_options(populate_existing=True))
    for ticket in rows:
        plan = _plan_connections(db, ticket, candidates, walking, now)
        if not plan:
            continue
        for leg, candidate, pickup in plan:
            leg.route_segment = candidate
            leg.route_segment_id = candidate.id
            leg.scheduled_pickup_time = pickup
            leg.segment_status = "rescheduled"
        ticket.status = "rescheduled"
        db.flush()
        notifications.schedule(db, ticket)
        notifications.notify(db, ticket, "recovered", local_time(plan[0][2]))
        record(db, actor_id, "connection_recovered", "booking", ticket.id,
               f"segments={len(plan)}; penalty_kzt=0")


def handle_segment_delay(db, segment_id, delay_minutes, reason="Technical disruption reported", *, token=None, cancelled=False):
    """Apply incremental delay or cancellation with authorization and atomic audit."""
    try:
        actor = require_segment_actor(db, token, segment_id)
        if (not cancelled and (type(delay_minutes) is not int or not 1 <= delay_minutes <= 180)) or not reason.strip():
            return {"success": False, "message": "Enter a reason and a delay from 1 to 180 minutes.",
                    "impacted_bookings_count": 0, "rescheduled_taxis_count": 0, "impacted_details": []}
        # Lock in stable order: recovery may reserve an alternative departure.
        routes = _lock_segments(db, list(db.scalars(select(RouteSegment.id).order_by(RouteSegment.id))))
        route = next((item for item in routes if item.id == segment_id), None)
        if route is None:
            return {"success": False, "message": "Departure not found.", "impacted_bookings_count": 0,
                    "rescheduled_taxis_count": 0, "impacted_details": []}
        if route.status.lower() == "cancelled":
            raise ValueError("This departure is already cancelled.")
        route.status = "cancelled" if cancelled else "delayed"
        if not cancelled:
            route.delay_minutes += delay_minutes
        db.flush()
        bookings = list(db.scalars(select(Booking).where(
            func.lower(Booking.status).in_(ACTIVE), Booking.legs.any(BookingSegment.route_segment_id == segment_id))))
        details = []
        taxi_count = 0
        walking = WalkingTransfers()
        for booking in bookings:
            legs = list(booking.legs)
            index = next(i for i, leg in enumerate(legs) if leg.route_segment_id == segment_id)
            changed = legs[index]
            if cancelled and changed.route_segment.transport_type == "TAXI":
                notifications.close_chat(db, booking)
            upstream_missing = any(leg.segment_status == "missed_connection" for leg in legs[:index])
            if not cancelled:
                changed.scheduled_pickup_time += timedelta(minutes=delay_minutes)
                changed.segment_status = "missed_connection" if upstream_missing else "delayed"
            else:
                changed.segment_status = "missed_connection"
            unresolved = upstream_missing
            taxis = []
            for i in range(index if cancelled else index + 1, len(legs)):
                leg = legs[i]
                previous = legs[i-1] if i else None
                if unresolved:
                    leg.segment_status = "missed_connection"
                    continue
                ready = (previous.arrival_time + timedelta(minutes=walking.minimum(previous.route_segment, leg.route_segment).minutes)
                         if previous else max(datetime.utcnow(), leg.scheduled_pickup_time))
                unavailable = leg.route_segment.status.lower() == "cancelled"
                if not unavailable and leg.scheduled_pickup_time >= ready and leg.segment_status != "missed_connection":
                    continue
                old_pickup = leg.scheduled_pickup_time
                if leg.route_segment.transport_type.lower() == "taxi" and not unavailable:
                    leg.scheduled_pickup_time = ready
                    leg.segment_status = "rescheduled"
                    taxis.append({"taxi_code": leg.route_segment.segment_code,
                                  "old_pickup": local_time(old_pickup), "new_pickup": local_time(ready)})
                    taxi_count += 1
                else:
                    replacement = _replacement(db, booking, leg, ready, previous, walking)
                    if replacement is None:
                        leg.segment_status = "missed_connection"
                        unresolved = True
                    else:
                        leg.route_segment = replacement
                        leg.route_segment_id = replacement.id
                        leg.scheduled_pickup_time = departure_at(replacement)
                        leg.segment_status = "rescheduled"
                db.flush()
            booking.status = "rescheduled"
            db.flush()
            notifications.changed(db, booking, segment_id, cancelled, delay_minutes, taxis, unresolved)
            details.append({"booking_id": booking.id, "booking_reference": booking.booking_reference,
                "passenger_name": booking.user.name, "passenger_phone": "N/A", "taxis_rescheduled": taxis,
                "rescheduled_reason": "Connection requires assistance; 0 KZT penalty." if unresolved
                    else "Connecting taxi or onward service rescheduled at no cost.",
                "requires_assistance": unresolved, "penalty_kzt": 0})
        log = DisruptionLog(segment_id=segment_id, delay_minutes=0 if cancelled else delay_minutes,
                            reason=("CANCELLED: " if cancelled else "") + reason,
                            affected_bookings_count=len(bookings))
        db.add(log)
        record(db, actor.id, "departure_cancelled" if cancelled else "delay_reported", "route_segment", segment_id, reason)
        db.commit()
        return {"success": True, "segment_id": segment_id, "segment_code": route.segment_code,
                "delay_minutes": 0 if cancelled else delay_minutes, "reason": reason,
                "impacted_bookings_count": len(bookings), "rescheduled_taxis_count": taxi_count,
                "impacted_details": details, "log_id": log.id,
                "message": f"Updated {len(bookings)} booking(s). Rebooking penalty: 0 KZT."}
    except Exception:
        db.rollback()
        raise


def get_active_disruptions(db):
    return [{"id": log.id, "segment_id": log.segment_id, "segment_code": log.segment.segment_code,
             "delay_minutes": log.delay_minutes, "reason": log.reason,
             "impacted_bookings": log.affected_bookings_count,
             "timestamp": local_time(log.timestamp) + " Asia/Aqtobe"}
            for log in db.scalars(select(DisruptionLog).order_by(DisruptionLog.timestamp.desc()).limit(50))]
