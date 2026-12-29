"""M2 relational, bootstrap, authorization, recovery, and audit regressions."""
from datetime import datetime, timedelta
import json

import pytest
from sqlalchemy import create_engine, select, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import init_db, seed_db, migrate_booking_segments, DEMO_PASSWORD
from app.models import (Base, User, UserCredential, RouteSegment, Booking, BookingSegment,
                        BookingSettlement, SegmentCapacity, OperatorSegmentGrant, AuditLog)
from app.services.auth import register_passenger, sign_in, update_account
from app.config import UserRole
from app.services.booking import create_passenger_booking, cancel_booking, verify_pass, set_operator_segments
from app.services.operations import update_departure
from app.services.disruption_engine import handle_segment_delay
from app.timeutils import local_time


@pytest.fixture
def foundation(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'foundation.db'}")
    init_db(engine)
    with Session(engine) as db:
        users = {role: db.scalar(select(User).where(User.email == f"{'testadmin' if role == 'admin' else role}@demo.lezdezhet.test"))
                 for role in ("passenger", "operator", "admin")}
        tokens = {role: sign_in(db, user.email, DEMO_PASSWORD) for role, user in users.items()}
        routes = list(db.scalars(select(RouteSegment).order_by(RouteSegment.id)))
        yield db, users, tokens, routes
    engine.dispose()


def test_seed_repairs_missing_data_without_resetting_existing_accounts(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        existing = register_passenger(db, "Existing", "existing@example.test", "existing-password")
        existing_id = existing.id
    init_db(engine)
    init_db(engine)
    with Session(engine) as db:
        assert db.get(User, existing_id).name == "Existing"
        assert db.query(User).count() == 5
        assert db.query(RouteSegment).count() == db.query(SegmentCapacity).count() == db.query(OperatorSegmentGrant).count() == 6
        assert db.query(UserCredential).count() == 5
        for role in ("passenger", "operator", "admin", "driver"):
            assert sign_in(db, f"{'testadmin' if role == 'admin' else role}@demo.lezdezhet.test", DEMO_PASSWORD)
        passenger = db.scalar(select(User).where(User.email == "passenger@demo.lezdezhet.test"))
        db.get(UserCredential, passenger.id).suspended = True
        route = db.scalar(select(RouteSegment).order_by(RouteSegment.id))
        route.price = 199
        route_time = route.departure_time
        seats = db.get(SegmentCapacity, route.id)
        db.delete(seats)
        db.commit()
        seed_db(db)
        assert route.price == 199 and route.departure_time == route_time
        assert db.get(SegmentCapacity, route.id)
        assert db.get(UserCredential, passenger.id).suspended
        assert not sign_in(db, passenger.email, DEMO_PASSWORD)
    engine.dispose()


def test_relational_integrity_and_legacy_backfill(foundation):
    db, users, _, routes = foundation
    old = Booking(user_id=users["passenger"].id, total_price=450, status="confirmed",
                  segments_json=json.dumps([route.id for route in routes[:2]]), qr_code_payload="legacy-token")
    db.add(old)
    db.commit()
    migrate_booking_segments(db)
    db.commit()
    migrate_booking_segments(db)
    assert old.segment_ids == [route.id for route in routes[:2]]
    assert [leg.segment_order for leg in old.legs] == [0, 1]
    assert db.query(BookingSegment).count() == 2
    for booking_id, route_id, order in [(old.id, routes[2].id, 0), (old.id, 99999, 2), (99999, routes[2].id, 0)]:
        db.add(BookingSegment(booking_id=booking_id, route_segment_id=route_id, segment_order=order,
                              scheduled_pickup_time=routes[0].departure_time))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    db.delete(old)
    db.commit()
    assert db.query(BookingSegment).count() == 0


def test_legacy_migration_rejects_dangling_leg(foundation):
    db, users, _, _ = foundation
    db.add(Booking(user_id=users["passenger"].id, total_price=1, status="confirmed",
                   segments_json="[99999]", qr_code_payload="legacy"))
    db.commit()
    with pytest.raises(ValueError, match="missing route"):
        migrate_booking_segments(db)
    db.rollback()
    assert db.query(BookingSegment).count() == 0


def test_operator_scoping_audit_and_suspension(foundation):
    db, users, tokens, routes = foundation
    set_operator_segments(db, tokens["admin"], users["operator"].id, [routes[0].id])
    for action in [
        lambda: update_departure(db, tokens["operator"], routes[1].id, fare=1, capacity=2),
        lambda: handle_segment_delay(db, routes[1].id, 20, token=tokens["operator"]),
        lambda: handle_segment_delay(db, routes[1].id, 0, token=tokens["operator"], cancelled=True),
        lambda: handle_segment_delay(db, routes[0].id, 20, token=tokens["passenger"]),
        lambda: handle_segment_delay(db, routes[0].id, 20),
    ]:
        with pytest.raises(PermissionError): action()
    assert routes[1].price == 330 and routes[1].delay_minutes == 0
    update_departure(db, tokens["operator"], routes[0].id, fare=150, capacity=36)
    actions = {log.action for log in db.scalars(select(AuditLog))}
    assert {"fare_changed", "capacity_changed"} <= actions
    update_account(db, tokens["admin"], users["operator"].id, UserRole.OPERATOR, True)
    with pytest.raises(PermissionError):
        update_departure(db, tokens["operator"], routes[0].id, fare=1, capacity=2)
    assert db.scalar(select(AuditLog).where(AuditLog.action == "suspension_changed"))


def test_booking_specific_recovery_preserves_shared_timetable(foundation):
    db, users, tokens, routes = foundation
    passenger = users["passenger"]
    booking = create_passenger_booking(db, passenger.id, [r.id for r in routes[:3]])
    separate = create_passenger_booking(db, passenger.id, [routes[2].id])
    timetable = [(r.departure_time, r.arrival_time) for r in routes]
    old_pickup = booking.legs[2].scheduled_pickup_time
    payload = booking.qr_code_payload
    result = handle_segment_delay(db, routes[1].id, 25, token=tokens["operator"])
    assert result["success"] and result["impacted_bookings_count"] == 1
    assert booking.legs[2].scheduled_pickup_time == old_pickup + timedelta(minutes=25)
    assert separate.legs[0].scheduled_pickup_time == old_pickup
    assert [(r.departure_time, r.arrival_time) for r in routes] == timetable
    assert booking.total_price == 850 and booking.qr_code_payload == payload
    assert result["impacted_details"][0]["penalty_kzt"] == 0
    assert verify_pass(db, tokens["operator"], routes[2].id, payload)
    assert not verify_pass(db, tokens["operator"], routes[2].id, payload + "bad")
    assert db.query(AuditLog).filter_by(action="qr_validation").count() == 2


def test_missed_train_is_flagged_without_false_confirmation(foundation):
    db, users, tokens, routes = foundation
    booking = create_passenger_booking(db, users["passenger"].id, [r.id for r in routes[:3]])
    result = handle_segment_delay(db, routes[0].id, 25, token=tokens["operator"])
    assert result["impacted_details"][0]["requires_assistance"]
    assert [leg.segment_status for leg in booking.legs] == ["delayed", "missed_connection", "missed_connection"]
    assert not verify_pass(db, tokens["operator"], routes[1].id, booking.qr_code_payload)


@pytest.mark.parametrize("mode", ["BUS", "TRAIN", "TAXI"])
def test_cancelled_leg_reaccommodates_available_same_mode(foundation, mode):
    db, users, tokens, routes = foundation
    original = next(route for route in routes if route.transport_type == mode)
    alternative = RouteSegment(transport_type=mode, route_name="Replacement", operator_name="Demo",
        origin=original.origin, destination=original.destination,
        departure_time=original.departure_time + timedelta(minutes=30),
        arrival_time=original.arrival_time + timedelta(minutes=30), price=999, status="ON_TIME")
    db.add(alternative)
    db.commit()
    booking = create_passenger_booking(db, users["passenger"].id, [original.id])
    result = handle_segment_delay(db, original.id, 0, "Cancelled", token=tokens["operator"], cancelled=True)
    assert not result["impacted_details"][0]["requires_assistance"]
    assert booking.legs[0].route_segment_id == alternative.id
    assert booking.legs[0].segment_status == "rescheduled"
    assert booking.total_price == original.price
    assert db.scalar(select(AuditLog).where(AuditLog.action == "departure_cancelled"))


def test_refund_audits_and_forced_refund_permission(foundation):
    db, users, tokens, routes = foundation
    booking = create_passenger_booking(db, users["passenger"].id, [routes[0].id])
    with pytest.raises(PermissionError):
        cancel_booking(db, users["passenger"].id, booking.id, admin_token=tokens["operator"])
    assert cancel_booking(db, users["admin"].id, booking.id, admin_token=tokens["admin"]) == 12000
    assert cancel_booking(db, users["admin"].id, booking.id, admin_token=tokens["admin"]) == 12000
    log = db.query(AuditLog).filter_by(action="forced_refund").one()
    assert log.actor_id == users["admin"].id and log.target_id == booking.id
    second = create_passenger_booking(db, users["passenger"].id, [routes[0].id])
    cancel_booking(db, users["passenger"].id, second.id)
    assert db.query(AuditLog).filter_by(action="passenger_refund").one().actor_id == users["passenger"].id


def test_checkout_rolls_back_after_receipt_insert_failure(foundation):
    db, users, _, routes = foundation
    def fail(*_):
        raise RuntimeError("receipt insert failed")
    event.listen(BookingSettlement, "before_insert", fail)
    try:
        with pytest.raises(RuntimeError, match="receipt insert"):
            create_passenger_booking(db, users["passenger"].id, [r.id for r in routes[:3]])
    finally:
        event.remove(BookingSettlement, "before_insert", fail)
    assert db.query(Booking).count() == db.query(BookingSegment).count() == db.query(BookingSettlement).count() == 0


def test_aktobe_time_crosses_date_boundary():
    assert local_time(datetime(2026, 12, 10, 22, 30)) == "2026-12-11 03:30"


def test_startup_does_not_restore_revoked_demo_assignments(foundation):
    db, users, tokens, routes = foundation
    operator_id = users["operator"].id
    set_operator_segments(db, tokens["admin"], operator_id, [routes[0].id])
    init_db(db.get_bind())
    db.expire_all()
    assert list(db.scalars(select(OperatorSegmentGrant.segment_id).where(OperatorSegmentGrant.user_id == operator_id))) == [routes[0].id]


def test_recovery_does_not_overbook_replacement_train(foundation):
    db, users, tokens, routes = foundation
    train = routes[1]
    replacement = RouteSegment(transport_type="TRAIN", route_name="Later train", operator_name="Demo",
        origin=train.origin, destination=train.destination, departure_time=train.departure_time+timedelta(minutes=30),
        arrival_time=train.arrival_time+timedelta(minutes=30), price=999, status="ON_TIME")
    db.add(replacement)
    db.flush()
    db.add(SegmentCapacity(segment_id=replacement.id, seats=1))
    db.commit()
    bookings = [create_passenger_booking(db, users["passenger"].id, [r.id for r in routes[:3]]) for _ in range(2)]
    handle_segment_delay(db, routes[0].id, 25, token=tokens["operator"])
    assert sum(booking.legs[1].route_segment_id == replacement.id for booking in bookings) == 1
    assert sum(booking.legs[1].segment_status == "missed_connection" for booking in bookings) == 1
    assert all(booking.total_price == 850 for booking in bookings)


def test_checkout_revalidates_mobility_buffer(foundation):
    db, users, _, routes = foundation
    with pytest.raises(ValueError, match="valid connection"):
        create_passenger_booking(db, users["passenger"].id, [r.id for r in routes[:3]], reduced_mobility=True)
    assert db.query(Booking).count() == 0


@pytest.mark.parametrize("release", ["refund", "capacity"])
def test_automatic_recovery_when_one_seat_opens(foundation, release):
    from app.models import Notification

    db, users, tokens, routes = foundation
    train = routes[1]
    later = RouteSegment(transport_type="TRAIN", route_name="Relief", operator_name="Demo",
        origin=train.origin, destination=train.destination,
        departure_time=train.departure_time + timedelta(minutes=40),
        arrival_time=train.arrival_time + timedelta(minutes=40), price=999, status="ON_TIME")
    db.add(later)
    db.flush()
    db.add(SegmentCapacity(segment_id=later.id, seats=1))
    db.commit()
    owner = users["passenger"].id
    occupied = create_passenger_booking(db, owner, [later.id])
    first, second = [create_passenger_booking(db, owner, [r.id for r in routes[:3]]) for _ in range(2)]
    qr, pickup = first.qr_code_payload, first.legs[-1].scheduled_pickup_time
    handle_segment_delay(db, routes[0].id, 25, token=tokens["operator"])
    assert all(b.legs[1].segment_status == "missed_connection" for b in (first, second))
    if release == "refund":
        cancel_booking(db, owner, occupied.id)
        cancel_booking(db, owner, occupied.id)
    else:
        update_departure(db, tokens["admin"], later.id, fare=999, capacity=2)
        update_departure(db, tokens["admin"], later.id, fare=999, capacity=2)
    assert first.legs[1].route_segment_id == later.id
    assert first.legs[2].scheduled_pickup_time > pickup
    assert first.legs[2].segment_status == "rescheduled"
    assert first.qr_code_payload == qr and first.total_price == 850
    assert second.legs[1].segment_status == "missed_connection"
    assert db.query(Notification).filter_by(booking_id=first.id, kind="recovered").count() == 1
    assert db.query(AuditLog).filter_by(action="connection_recovered", target_id=first.id).count() == 1


def test_recovery_waits_for_the_whole_trip(foundation):
    db, users, tokens, routes = foundation
    owner = users["passenger"].id
    train, taxi = routes[1:3]
    ticket = create_passenger_booking(db, owner, [r.id for r in routes[:3]])
    handle_segment_delay(db, routes[0].id, 25, token=tokens["operator"])
    update_departure(db, tokens["admin"], taxi.id, fare=400, capacity=1)
    occupied = create_passenger_booking(db, owner, [taxi.id])
    later = RouteSegment(transport_type="TRAIN", route_name="Later", operator_name="Demo",
        origin=train.origin, destination=train.destination,
        departure_time=train.departure_time + timedelta(minutes=40),
        arrival_time=train.arrival_time + timedelta(minutes=40), price=999, status="ON_TIME")
    db.add(later)
    db.flush()
    db.add(SegmentCapacity(segment_id=later.id, seats=1))
    db.commit()
    update_departure(db, tokens["admin"], later.id, fare=999, capacity=2)
    assert ticket.legs[1].route_segment_id == train.id
    assert all(l.segment_status == "missed_connection" for l in ticket.legs[1:])
    cancel_booking(db, owner, occupied.id)
    assert ticket.legs[1].route_segment_id == later.id
    assert all(l.segment_status == "rescheduled" for l in ticket.legs[1:])
    assert verify_pass(db, tokens["operator"], taxi.id, ticket.qr_code_payload)
