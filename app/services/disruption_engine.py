"""Booking-specific connection recovery; published route times remain immutable."""
from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.models import TaxiRide, Booking, BookingSegment, DisruptionLog, RouteSegment
from app.services.audit import record
from app.services import notifications
from app.services.booking import ACTIVE, _lock_segments, _seat_counts, _capacity
from app.services.operations import require_segment_actor
from app.services.walking_transfers import WalkingTransfers
from app.timeutils import departure_at, local_time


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
        if route.operator_name == "Aktobe Intercity Demo":
            # Never silently change the coach class or move a passenger to another day.
            if (candidate.operator_name != route.operator_name or candidate.route_name != route.route_name
                    or local_time(candidate.departure_time)[:10] != local_time(route.departure_time)[:10]):
                continue
        required = ready
        if previous:
            required = max(required, previous.arrival_time + timedelta(minutes=walking.minimum(previous.route_segment, candidate).minutes))
        if candidate.id in booking.segment_ids or departure_at(candidate) < required:
            continue
        if _seat_counts(db, {candidate.id})[candidate.id] < _capacity(db, candidate):
            return candidate
    return None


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
