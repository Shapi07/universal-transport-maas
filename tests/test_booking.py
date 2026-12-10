"""Functional checks for the simulated checkout and single journey pass."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import UserRole
from app.models import Base, Booking, BookingSettlement, RouteSegment, SegmentCapacity
from app.services.auth import create_administrator, register_passenger, sign_in, update_account
from app.services.booking import cancel_booking, create_passenger_booking, set_operator_segments, verify_pass


@pytest.fixture
def booking_data(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'checkout.db').as_posix()}")
    Base.metadata.create_all(engine)
    departure = datetime.utcnow() + timedelta(days=2)
    with Session(engine) as db:
        password = "local-test-password"
        passenger = register_passenger(db, "Passenger", "p@example.test", password).id
        other = register_passenger(db, "Other", "q@example.test", password).id
        operator = register_passenger(db, "Operator", "o@example.test", password).id
        create_administrator(db, "Admin", "a@example.test", password)
        admin_token = sign_in(db, "a@example.test", password)
        update_account(db, admin_token, operator, UserRole.OPERATOR, False)
        segments = [
            RouteSegment(
                route_name=f"Route {index}", transport_type="BUS", operator_name="Demo",
                origin=origin, destination=destination, price=2.50, status="ON_TIME",
                departure_time=departure + timedelta(minutes=30 * index),
                arrival_time=departure + timedelta(minutes=30 * index + 15),
            ) for index, (origin, destination) in enumerate([("A", "B"), ("B", "C"), ("C", "D")])
        ]
        db.add_all(segments)
        db.flush()
        ids = [segment.id for segment in segments]
        db.add_all(SegmentCapacity(segment_id=key, seats=1) for key in ids)
        db.commit()
        set_operator_segments(db, admin_token, operator, ids[:2])
        token = sign_in(db, "o@example.test", password)
    yield engine, passenger, other, ids, token
    engine.dispose()


def test_checkout_is_idempotent_and_cancellation_releases_inventory(booking_data):
    engine, passenger, other, ids, operator = booking_data
    with Session(engine) as db:
        with pytest.raises(ValueError, match="fare changed"):
            create_passenger_booking(db, passenger, ids[:2], expected_total=4)
        assert db.scalar(select(Booking)) is None
        booking = create_passenger_booking(db, passenger, ids[:2], checkout_id="checkout", expected_total=5)
        payload = booking.qr_code_payload
        assert create_passenger_booking(db, passenger, ids[:2], checkout_id="checkout").id == booking.id
        assert db.query(BookingSettlement).count() == 1
        assert all(verify_pass(db, operator, segment_id, payload) for segment_id in ids[:2])
        assert not verify_pass(db, operator, ids[0], payload + "x")
        with pytest.raises(PermissionError):
            verify_pass(db, operator, ids[2], payload)

        with pytest.raises(ValueError, match="No seats"):
            create_passenger_booking(db, other, ids[1:])
        assert db.query(Booking).count() == 1
        assert create_passenger_booking(db, other, ids[2:]).id != booking.id
        with pytest.raises(ValueError, match="Booking not found"):
            cancel_booking(db, other, booking.id)
        assert cancel_booking(db, passenger, booking.id) == 500
        assert cancel_booking(db, passenger, booking.id) == 500
        assert not verify_pass(db, operator, ids[0], payload)
        assert create_passenger_booking(db, other, ids[:2]).id != booking.id


def test_concurrent_checkouts_compete_for_last_seat(booking_data):
    engine, first, second, ids, _ = booking_data

    def book(user_id):
        with Session(engine) as db:
            try:
                create_passenger_booking(db, user_id, ids[:2])
            except ValueError as error:
                assert "No seats" in str(error)
                return False
            return True

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(book, [first, second])) == [False, True]
    with Session(engine) as db:
        assert db.query(Booking).count() == db.query(BookingSettlement).count() == 1
