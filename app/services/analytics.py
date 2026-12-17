"""Aggregate demo sales by booking date in Aktobe. No passenger data in reports."""
from datetime import datetime, time, timedelta
from itertools import groupby

from sqlalchemy import select

from app.models import (Booking, BookingDiscount, BookingSegment, BookingSettlement,
                        LegPayment, OperatorSegmentGrant, RouteSegment)
from app.services.fares import fare_cents
from app.timeutils import AKTOBE_TZ, local_time, utc_from_local


def allocate(total, weights):
    """Round cumulative shares so the last cent is never lost."""
    denominator = sum(weights)
    if not denominator:
        weights = [1] * len(weights)
        denominator = len(weights)
    shares = []
    previous = cumulative = 0
    for weight in weights:
        cumulative += weight
        rounded = (total * cumulative + denominator // 2) // denominator
        shares.append(rounded - previous)
        previous = rounded
    return shares


def report(db, user, days):
    today = datetime.now(AKTOBE_TZ).date()
    start = today - timedelta(days=days - 1)
    daily = {(start + timedelta(days=i)).isoformat(): dict(trips=0, net_cents=0)
             for i in range(days)}
    leg, route, receipt = BookingSegment, RouteSegment, BookingSettlement
    query = (select(Booking.id, Booking.status, Booking.created_at,
                    receipt.paid_cents, receipt.refund_cents, BookingDiscount.tier,
                    route.id.label("segment"), route.transport_type, route.route_name,
                    route.price, LegPayment.amount_cents)
             .select_from(Booking)
             .join(receipt, receipt.booking_id == Booking.id)
             .join(leg, leg.booking_id == Booking.id)
             .join(route, route.id == leg.route_segment_id)
             .outerjoin(BookingDiscount, BookingDiscount.booking_id == Booking.id)
             .outerjoin(LegPayment, LegPayment.segment_link_id == leg.segment_link_id)
             .where(Booking.created_at >= utc_from_local(start, time.min),
                    Booking.created_at < utc_from_local(today + timedelta(days=1), time.min))
             .order_by(Booking.id, leg.segment_order))
    assigned = None
    if user.role == "OPERATOR":
        assigned = set(db.scalars(select(OperatorSegmentGrant.segment_id).filter_by(user_id=user.id)))
        # Read sibling prices only to apportion the receipt. Never return sibling data.
        relevant = select(leg.booking_id).where(leg.route_segment_id.in_(assigned)).correlate(None)
        query = query.where(Booking.id.in_(relevant))
    elif user.role != "ADMIN":
        raise PermissionError("Staff only.")

    routes = {}
    paid = refunds = trips = cancelled = legs = estimated = 0
    for _, group in groupby(db.execute(query), key=lambda row: row.id):
        rows = list(group)
        first = rows[0]
        weights = [r.amount_cents if r.amount_cents is not None else
                   fare_cents(r.price, r.transport_type, r.tier or "standard") for r in rows]
        charges = allocate(first.paid_cents, weights)
        returns = allocate(first.refund_cents or 0, charges)
        day = daily[local_time(first.created_at, "%Y-%m-%d")]
        day["trips"] += 1
        trips += 1
        void = first.status.lower() == "cancelled"
        cancelled += int(void)
        estimated += int(len(rows) > 1 and any(r.amount_cents is None for r in rows))
        for row, charge, refund in zip(rows, charges, returns):
            if assigned is not None and row.segment not in assigned:
                continue
            paid += charge
            refunds += refund
            day["net_cents"] += charge - refund
            if void:
                continue
            legs += 1
            key = (row.transport_type, row.route_name)
            route_data = routes.setdefault(key, dict(mode=key[0], name=key[1], legs=0, net_cents=0))
            route_data["legs"] += 1
            route_data["net_cents"] += charge - refund
    ranked = sorted(routes.values(), key=lambda r: (-r["legs"], -r["net_cents"], r["name"]))
    return dict(days=days, trips=trips, cancelled=cancelled, legs=legs, estimated=estimated,
                paid_cents=paid, refunded_cents=refunds, net_cents=paid-refunds,
                daily=[dict(date=d, **v) for d, v in daily.items()], routes=ranked[:10])
