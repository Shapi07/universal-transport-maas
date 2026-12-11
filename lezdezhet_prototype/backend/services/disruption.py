"""Dynamic Disruption Recovery Engine for LezdeZheT MaaS platform.

Handles schedule perturbations by dynamically propagating delays to downstream
connecting segments (Taxi, CarShare, etc.) within the same multimodal booking,
guaranteeing transfer feasibility while keeping the master ticket price strictly invariant.
"""

from datetime import timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from ..models import Route_Segment, Disruption_Log, Booking


def apply_segment_delay(
    db: Session,
    segment_id: int,
    delay_minutes: int,
    reason: str,
) -> Dict[str, Any]:
    """Applies a schedule delay to a primary segment and automatically reschedules

    downstream connecting segments in the same multimodal booking.

    Args:
        db: SQLAlchemy database session.
        segment_id: Primary segment ID that suffered the delay.
        delay_minutes: Length of delay in minutes (must be > 0).
        reason: Explanation of the disruption (e.g. 'Signal Failure').

    Returns:
        Dictionary with detailed results of primary update, rescheduled segments,
        and price verification.

    Raises:
        ValueError: If delay_minutes <= 0 or segment is not found.
    """
    if delay_minutes <= 0:
        raise ValueError(f"Delay minutes must be greater than 0, got {delay_minutes}")

    # 1. Fetch primary segment
    segment = db.query(Route_Segment).filter(Route_Segment.id == segment_id).first()
    if not segment:
        raise ValueError(f"Route_Segment with ID {segment_id} not found")

    # Record snapshot before update
    orig_primary_departure = segment.departure_time
    orig_primary_arrival = segment.arrival_time

    # 2. Create Disruption_Log entry
    disruption_log = Disruption_Log(
        segment_id=segment.id,
        delay_minutes=delay_minutes,
        reason=reason,
    )
    db.add(disruption_log)
    db.flush()

    # 3. Update primary segment times and status
    delta = timedelta(minutes=delay_minutes)
    segment.departure_time = orig_primary_departure + delta
    segment.arrival_time = orig_primary_arrival + delta
    segment.status = "Delayed"

    rescheduled_segments: List[Route_Segment] = []
    booking: Optional[Booking] = None
    original_booking_price: Optional[float] = None

    # 4. Find and reschedule downstream connecting segments in the same Booking
    if segment.booking_id:
        booking = db.query(Booking).filter(Booking.id == segment.booking_id).first()
        if booking:
            original_booking_price = booking.total_price

            # Downstream segments: all other segments in this booking that depart
            # at or after the primary segment's original arrival (or departure)
            downstream_candidates = (
                db.query(Route_Segment)
                .filter(
                    Route_Segment.booking_id == booking.id,
                    Route_Segment.id != segment.id,
                    Route_Segment.departure_time >= orig_primary_departure,
                )
                .order_by(Route_Segment.departure_time.asc())
                .all()
            )

            for downstream_seg in downstream_candidates:
                # Downstream connecting segment (e.g. Taxi, CarShare, or connecting leg)
                downstream_seg.departure_time = downstream_seg.departure_time + delta
                downstream_seg.arrival_time = downstream_seg.arrival_time + delta
                downstream_seg.status = "Rescheduled"
                rescheduled_segments.append(downstream_seg)

            # Crucial Rule Invariant: Total booking price MUST NOT change!
            # No penalties or additional fees may be charged.
            assert booking.total_price == original_booking_price, "Price invariant violated!"

    db.commit()
    db.refresh(segment)
    db.refresh(disruption_log)
    for r_seg in rescheduled_segments:
        db.refresh(r_seg)

    return {
        "success": True,
        "message": (
            f"Successfully logged {delay_minutes}m delay for segment #{segment.id} ({segment.transport_type}). "
            f"Rescheduled {len(rescheduled_segments)} downstream connection(s) at zero extra cost."
        ),
        "delay_minutes": delay_minutes,
        "reason": reason,
        "disruption_log_id": disruption_log.id,
        "primary_segment": segment,
        "rescheduled_segments": rescheduled_segments,
        "booking_id": booking.id if booking else None,
        "booking_total_price": booking.total_price if booking else None,
        "price_preserved": (booking.total_price == original_booking_price) if booking else True,
    }


def simulate_train_delay_for_active_booking(
    db: Session,
    delay_minutes: int = 30,
    reason: str = "Signal Failure & Track Congestion at Junction",
) -> Dict[str, Any]:
    """Finds an active Train segment with connecting Taxi or CarShare in an active booking

    and applies the dynamic disruption recovery algorithm.

    Used by the 1-click Admin Disruption Simulator button.
    """
    # Look for an active booking containing a Train segment and a downstream Taxi/CarShare
    bookings = db.query(Booking).filter(Booking.status == "Active").all()
    target_train_segment = None

    for b in bookings:
        segments = sorted(b.segments, key=lambda s: s.departure_time)
        train_seg = None
        has_downstream_connection = False
        for s in segments:
            if s.transport_type == "Train":
                train_seg = s
            elif train_seg and s.transport_type in ("Taxi", "CarShare", "Bus"):
                has_downstream_connection = True
                break
        if train_seg and has_downstream_connection:
            target_train_segment = train_seg
            break

    # If no connected train found, find any train segment or first segment
    if not target_train_segment:
        target_train_segment = (
            db.query(Route_Segment)
            .filter(Route_Segment.transport_type == "Train")
            .first()
        )

    if not target_train_segment:
        raise ValueError("No active train segment found in database to simulate delay.")

    # Capture before snapshot
    booking = target_train_segment.booking
    before_snapshot = []
    if booking:
        for s in sorted(booking.segments, key=lambda x: x.departure_time):
            before_snapshot.append({
                "id": s.id,
                "transport_type": s.transport_type,
                "origin": s.origin,
                "destination": s.destination,
                "departure_time": s.departure_time.isoformat(),
                "arrival_time": s.arrival_time.isoformat(),
                "status": s.status,
                "price": s.price,
                "vehicle_info": s.vehicle_info,
            })

    result = apply_segment_delay(
        db=db,
        segment_id=target_train_segment.id,
        delay_minutes=delay_minutes,
        reason=reason,
    )

    # Capture after snapshot
    after_snapshot = []
    if booking:
        db.refresh(booking)
        for s in sorted(booking.segments, key=lambda x: x.departure_time):
            after_snapshot.append({
                "id": s.id,
                "transport_type": s.transport_type,
                "origin": s.origin,
                "destination": s.destination,
                "departure_time": s.departure_time.isoformat(),
                "arrival_time": s.arrival_time.isoformat(),
                "status": s.status,
                "price": s.price,
                "vehicle_info": s.vehicle_info,
            })

    result["before_snapshot"] = before_snapshot
    result["after_snapshot"] = after_snapshot
    return result
