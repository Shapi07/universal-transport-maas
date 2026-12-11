"""Unit tests for LezdeZheT Dynamic Disruption Recovery Engine."""

from datetime import datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from lezdezhet_prototype.backend.models import (
    Base,
    User,
    Booking,
    Route_Segment,
    Disruption_Log,
)
from lezdezhet_prototype.backend.services.disruption import (
    apply_segment_delay,
    simulate_train_delay_for_active_booking,
)


@pytest.fixture
def db_session():
    """In-memory SQLite database session fixture."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()

    # Seed User
    user = User(
        name="Test Passenger",
        email="test@lezdezhet.kz",
        role="Passenger",
    )
    session.add(user)
    session.flush()

    # Seed Active Multimodal Booking: Train + Taxi
    base_time = datetime(2026, 11, 5, 8, 30, 0)
    booking = Booking(
        user_id=user.id,
        status="Active",
        total_price=33.0,
        qr_hash="TEST-QR-HASH-778899",
        booking_reference="LZD-TEST-01",
    )
    session.add(booking)
    session.flush()

    train = Route_Segment(
        booking_id=booking.id,
        transport_type="Train",
        origin="Astana Nurly Zhol",
        destination="Karaganda Station",
        departure_time=base_time,  # 08:30
        arrival_time=base_time + timedelta(hours=3),  # 11:30
        price=25.0,
        status="Scheduled",
        vehicle_info="Talgo #702",
    )
    taxi = Route_Segment(
        booking_id=booking.id,
        transport_type="Taxi",
        origin="Karaganda Station",
        destination="City Hotel",
        departure_time=base_time + timedelta(hours=3, minutes=15),  # 11:45
        arrival_time=base_time + timedelta(hours=3, minutes=45),  # 12:15
        price=8.0,
        status="Scheduled",
        vehicle_info="EcoCab #42",
    )
    session.add_all([train, taxi])
    session.commit()

    yield session
    session.close()


def test_train_delay_shifts_connecting_taxi(db_session):
    """Test that a +30 min train delay dynamically shifts the connecting taxi departure

    and marks it Rescheduled, preserving the 15-minute transfer window.
    """
    train = db_session.query(Route_Segment).filter(Route_Segment.transport_type == "Train").first()
    taxi = db_session.query(Route_Segment).filter(Route_Segment.transport_type == "Taxi").first()
    booking = db_session.query(Booking).first()

    old_train_arr = train.arrival_time
    old_taxi_dep = taxi.departure_time
    old_taxi_arr = taxi.arrival_time
    old_total_price = booking.total_price

    delay_minutes = 30
    reason = "Signal Failure at Astana Junction"

    result = apply_segment_delay(
        db=db_session,
        segment_id=train.id,
        delay_minutes=delay_minutes,
        reason=reason,
    )

    assert result["success"] is True
    assert result["delay_minutes"] == 30
    assert len(result["rescheduled_segments"]) == 1

    # Verify primary train segment
    db_session.refresh(train)
    assert train.status == "Delayed"
    assert train.arrival_time == old_train_arr + timedelta(minutes=30)

    # Verify downstream connecting taxi
    db_session.refresh(taxi)
    assert taxi.status == "Rescheduled"
    assert taxi.departure_time == old_taxi_dep + timedelta(minutes=30)
    assert taxi.arrival_time == old_taxi_arr + timedelta(minutes=30)

    # Crucial Rule: Master ticket total price MUST NOT change!
    db_session.refresh(booking)
    assert booking.total_price == old_total_price
    assert result["price_preserved"] is True

    # Verify Disruption_Log created
    log = db_session.query(Disruption_Log).filter(Disruption_Log.segment_id == train.id).first()
    assert log is not None
    assert log.delay_minutes == 30
    assert log.reason == reason


def test_bus_delay_shifts_connecting_carshare(db_session):
    """Test that a bus delay shifts connecting CarShare reservation pickup."""
    user = db_session.query(User).first()
    base_time = datetime(2026, 11, 5, 9, 0, 0)

    carshare_booking = Booking(
        user_id=user.id,
        status="Active",
        total_price=15.0,
        qr_hash="CSH-TEST-HASH-1234",
        booking_reference="LZD-CSH-99",
    )
    db_session.add(carshare_booking)
    db_session.flush()

    bus = Route_Segment(
        booking_id=carshare_booking.id,
        transport_type="Bus",
        origin="Almaty 2",
        destination="Medeu",
        departure_time=base_time,  # 09:00
        arrival_time=base_time + timedelta(minutes=45),  # 09:45
        price=2.5,
        status="Scheduled",
    )
    carshare = Route_Segment(
        booking_id=carshare_booking.id,
        transport_type="CarShare",
        origin="Medeu Lot",
        destination="Shymbulak",
        departure_time=base_time + timedelta(minutes=60),  # 10:00
        arrival_time=base_time + timedelta(minutes=90),  # 10:30
        price=12.5,
        status="Scheduled",
        vehicle_info="VW Polo #774-ABC",
    )
    db_session.add_all([bus, carshare])
    db_session.commit()

    # Apply 20 min delay on Bus
    result = apply_segment_delay(
        db=db_session,
        segment_id=bus.id,
        delay_minutes=20,
        reason="Heavy Traffic on Dostyk Ave",
    )

    assert result["success"] is True
    db_session.refresh(bus)
    db_session.refresh(carshare)
    db_session.refresh(carshare_booking)

    assert bus.status == "Delayed"
    assert bus.arrival_time == base_time + timedelta(minutes=65)  # 10:05
    assert carshare.status == "Rescheduled"
    assert carshare.departure_time == base_time + timedelta(minutes=80)  # 10:20
    assert carshare_booking.total_price == 15.0  # Zero extra charge!


def test_invalid_delay_inputs(db_session):
    """Test validation: negative delay, zero delay, non-existent segment."""
    train = db_session.query(Route_Segment).first()

    with pytest.raises(ValueError, match="greater than 0"):
        apply_segment_delay(db_session, segment_id=train.id, delay_minutes=0, reason="Zero delay")

    with pytest.raises(ValueError, match="greater than 0"):
        apply_segment_delay(db_session, segment_id=train.id, delay_minutes=-15, reason="Negative delay")

    with pytest.raises(ValueError, match="not found"):
        apply_segment_delay(db_session, segment_id=99999, delay_minutes=20, reason="Fake ID")


def test_independent_bookings_not_affected(db_session):
    """Test that delaying a segment in booking A leaves booking B untouched."""
    user = db_session.query(User).first()
    base_time = datetime(2026, 11, 5, 14, 0, 0)

    # Booking B
    booking_b = Booking(
        user_id=user.id,
        status="Active",
        total_price=20.0,
        qr_hash="BOOKING-B-HASH",
        booking_reference="LZD-B",
    )
    db_session.add(booking_b)
    db_session.flush()

    taxi_b = Route_Segment(
        booking_id=booking_b.id,
        transport_type="Taxi",
        origin="Station X",
        destination="Station Y",
        departure_time=base_time,
        arrival_time=base_time + timedelta(minutes=30),
        price=20.0,
        status="Scheduled",
    )
    db_session.add(taxi_b)
    db_session.commit()

    # Delay train in Booking A
    train_a = db_session.query(Route_Segment).filter(Route_Segment.transport_type == "Train").first()
    apply_segment_delay(db_session, segment_id=train_a.id, delay_minutes=40, reason="Maintenance")

    db_session.refresh(taxi_b)
    assert taxi_b.status == "Scheduled"
    assert taxi_b.departure_time == base_time


def test_simulate_train_delay_for_active_booking(db_session):
    """Test the 1-click Admin Disruption Simulator algorithm."""
    res = simulate_train_delay_for_active_booking(db_session, delay_minutes=30)
    assert res["success"] is True
    assert res["delay_minutes"] == 30
    assert len(res["before_snapshot"]) >= 2
    assert len(res["after_snapshot"]) >= 2
    assert res["price_preserved"] is True
