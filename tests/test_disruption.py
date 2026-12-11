"""Unit tests for Dynamic Disruption Recovery and Multimodal Routing Engine."""

import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, User, RouteSegment, Booking, BookingSegment, DisruptionLog
from app.services.auth import create_administrator, sign_in
from app.services.disruption_engine import handle_segment_delay
from app.services.routing_engine import find_multimodal_routes, create_passenger_booking


@pytest.fixture
def test_db():
    """In-memory SQLite database session fixture."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()

    # Seed test users
    alice = User(name="Alice Test", email="alice@test.com", role="passenger")
    session.add(alice)
    session.flush()

    # Seed 3-leg journey: Bus -> Train -> Taxi
    base_time = datetime(2026, 10, 22, 8, 0, 0)

    bus = RouteSegment(
        route_name="BUS-TEST-1",
        transport_type="bus",
        operator_name="MetroBus Test",
        origin="Station A",
        destination="Station B",
        departure_time=base_time,
        arrival_time=base_time + timedelta(minutes=30),  # 08:00 -> 08:30
        price=3.0,
        status="scheduled",
    )
    train = RouteSegment(
        route_name="TRN-TEST-1",
        transport_type="train",
        operator_name="MetroRail Test",
        origin="Station B",
        destination="Station C",
        departure_time=base_time + timedelta(minutes=40),  # 08:40 -> 09:15
        arrival_time=base_time + timedelta(minutes=75),
        price=12.0,
        status="scheduled",
    )
    taxi = RouteSegment(
        route_name="TXI-TEST-1",
        transport_type="taxi",
        operator_name="SwiftCab Test",
        origin="Station C",
        destination="Station D",
        departure_time=base_time + timedelta(minutes=85),  # 09:25 -> 09:50
        arrival_time=base_time + timedelta(minutes=110),
        price=15.0,
        status="scheduled",
    )
    session.add_all([bus, train, taxi])
    session.flush()

    # Create active booking for Alice
    seg_ids = [bus.id, train.id, taxi.id]
    booking = Booking(
        user_id=alice.id,
        segments_json="[]",
        legs=[BookingSegment(route_segment=route, segment_order=i, scheduled_pickup_time=route.departure_time)
              for i, route in enumerate([bus, train, taxi])],
        qr_code_payload="test-pass",
        total_price=30.0,
        status="confirmed",
    )
    session.add(booking)
    session.commit()

    create_administrator(session, "Dispatcher", "dispatch@example.test", "test-password-123")
    session.info["token"] = sign_in(session, "dispatch@example.test", "test-password-123")
    yield session

    session.close()


def test_handle_segment_delay_recovers_taxi_connection(test_db):
    """Test that train delay automatically shifts connecting taxi pickup without fees."""
    train = test_db.query(RouteSegment).filter(RouteSegment.route_name == "TRN-TEST-1").first()
    taxi = test_db.query(RouteSegment).filter(RouteSegment.route_name == "TXI-TEST-1").first()
    booking = test_db.query(Booking).one()

    old_train_arr = train.arrival_time
    old_taxi_pickup = taxi.departure_time
    old_taxi_arr = taxi.arrival_time

    delay_minutes = 25
    result = handle_segment_delay(
        db=test_db,
        segment_id=train.id,
        delay_minutes=delay_minutes,
        reason="Signal Failure on Line B",
        token=test_db.info["token"],
    )

    assert result["success"] is True
    assert result["delay_minutes"] == delay_minutes
    assert result["impacted_bookings_count"] == 1
    assert result["rescheduled_taxis_count"] == 1

    # Verify delayed train times
    test_db.refresh(train)
    assert train.status == "delayed"
    assert train.delay_minutes == delay_minutes
    assert train.arrival_time == old_train_arr
    assert booking.legs[1].arrival_time == old_train_arr + timedelta(minutes=delay_minutes)

    # Verify taxi rescheduled pickup time
    test_db.refresh(taxi)
    assert taxi.status == "scheduled"
    assert booking.legs[2].segment_status == "rescheduled"
    assert taxi.departure_time == old_taxi_pickup
    assert booking.legs[2].scheduled_pickup_time == old_taxi_pickup + timedelta(minutes=delay_minutes)
    assert taxi.arrival_time == old_taxi_arr
    assert booking.legs[2].arrival_time == old_taxi_arr + timedelta(minutes=delay_minutes)

    # Verify booking status
    test_db.refresh(booking)
    assert booking.status == "rescheduled"
    assert "Connecting taxi" in result["impacted_details"][0]["rescheduled_reason"]
    assert "rescheduled at no cost" in result["impacted_details"][0]["rescheduled_reason"]

    # Verify DisruptionLog audit
    log = test_db.query(DisruptionLog).filter(DisruptionLog.segment_id == train.id).first()
    assert log is not None
    assert log.delay_minutes == delay_minutes
    assert log.impacted_bookings_count == 1


def test_handle_segment_delay_invalid_inputs(test_db):
    """Test edge cases: zero delay and non-existent segment."""
    res_zero = handle_segment_delay(test_db, segment_id=1, delay_minutes=0, token=test_db.info["token"])
    assert res_zero["success"] is False

    res_neg = handle_segment_delay(test_db, segment_id=1, delay_minutes=-10, token=test_db.info["token"])
    assert res_neg["success"] is False

    res_nonexistent = handle_segment_delay(test_db, segment_id=9999, delay_minutes=20, token=test_db.info["token"])
    assert res_nonexistent["success"] is False


def test_multimodal_routing_engine(test_db):
    """Test that routing engine finds multimodal combined routes."""
    journeys = find_multimodal_routes(
        db=test_db,
        origin="Station A",
        destination="Station D",
        earliest_departure=datetime(2026, 10, 22, 7, 0, 0),
    )

    assert len(journeys) >= 1
    best_journey = journeys[0]
    assert best_journey["origin"] == "Station A"
    assert best_journey["destination"] == "Station D"
    assert len(best_journey["segments"]) == 3
    assert best_journey["total_price"] == 30.0
    assert best_journey["transfers_count"] == 2


def test_booking_persists_pass_for_selected_segments(test_db):
    passenger = test_db.query(User).filter_by(email="alice@test.com").one()
    segments = test_db.query(RouteSegment).order_by(RouteSegment.departure_time).all()
    shift = datetime.utcnow() + timedelta(days=1) - segments[0].departure_time
    for segment in segments:
        segment.departure_time += shift
        segment.arrival_time += shift
    test_db.commit()
    segment_ids = [segment.id for segment in segments]
    created = create_passenger_booking(test_db, passenger.id, segment_ids)
    assert created.segment_ids == segment_ids
    assert created.total_price == 30
    assert created.booking_reference in created.qr_code_payload

    count = test_db.query(Booking).count()
    with pytest.raises(ValueError):
        create_passenger_booking(test_db, passenger.id, [*segment_ids, 9999])
    assert test_db.query(Booking).count() == count


def test_search_respects_transfer_limit_buffer_and_taxi_filter(test_db):
    taxi = test_db.query(RouteSegment).filter_by(route_name="TXI-TEST-1").one()
    taxi.transport_type = "TAXI"
    test_db.flush()
    query = dict(db=test_db, origin=" station a ", destination="STATION D",
                 earliest_departure=datetime(2026, 10, 22, 7, 0, 0))

    assert len(find_multimodal_routes(**query, max_transfers=2)) == 1
    assert find_multimodal_routes(**query, max_transfers=1) == []
    assert find_multimodal_routes(**query, allow_taxi_feeder=False) == []

    taxi.departure_time -= timedelta(minutes=1)
    test_db.flush()
    assert find_multimodal_routes(**query) == []

    taxi.departure_time += timedelta(minutes=1)
    taxi.status = "CANCELLED"
    test_db.flush()
    assert find_multimodal_routes(**query) == []


def test_2gis_walking_time_filters_routes_and_respects_luggage(test_db, tmp_path, monkeypatch):
    import json
    from unittest.mock import Mock

    from app.services.walking_transfers import ROUTING_URL

    points = tmp_path / "transfer-points.json"
    points.write_text(json.dumps({
        "Station B": {"BUS-TEST-1": [50.28, 57.20], "TRN-TEST-1": [50.281, 57.20]},
    }), encoding="utf8")
    monkeypatch.setenv("DGIS_TRANSFER_POINTS_FILE", str(points))
    monkeypatch.setenv("DGIS_API_KEY", "test-key")
    response = Mock()
    response.json.return_value = {"status": "OK", "result": [{"total_duration": 540}]}
    post = Mock(return_value=response)
    monkeypatch.setattr("app.services.walking_transfers.requests.post", post)
    query = dict(db=test_db, origin="Station A", destination="Station D",
                 earliest_departure=datetime(2026, 10, 22, 7, 0, 0))

    journey, = find_multimodal_routes(**query)
    assert journey["segments"][1]["transfer_source"] == "2GIS"
    assert journey["segments"][1]["minimum_transfer_minutes"] == 10
    assert journey["segments"][2]["transfer_source"] == "timetable estimate"
    post.assert_called_once()
    assert post.call_args.args == (ROUTING_URL,)
    assert post.call_args.kwargs["params"] == {"key": "test-key"}
    assert post.call_args.kwargs["json"]["transport"] == "walking"
    assert post.call_args.kwargs["json"]["points"] == [
        {"lat": 50.28, "lon": 57.20, "type": "walking"},
        {"lat": 50.281, "lon": 57.20, "type": "walking"},
    ]
    assert find_multimodal_routes(**query, heavy_luggage=True) == []
    assert find_multimodal_routes(**query, reduced_mobility=True) == []

    response.json.return_value = {"status": "OK", "result": [{"total_duration": 601}]}
    assert find_multimodal_routes(**query) == []

    import requests
    post.side_effect = requests.Timeout()
    journey, = find_multimodal_routes(**query)
    assert journey["segments"][1]["transfer_source"] == "distance estimate"
    assert journey["segments"][1]["minimum_transfer_minutes"] == 10

    post.side_effect = None
    for invalid in [None, {}, {"status": "ERROR"}, {"status": "OK", "result": []},
                    {"status": "OK", "result": [{"total_duration": float("nan")},
                                                {"total_duration": -1}, {"total_duration": True}]}]:
        response.json.return_value = invalid
        journey, = find_multimodal_routes(**query)
        assert journey["segments"][1]["transfer_source"] == "distance estimate"

    monkeypatch.delenv("DGIS_API_KEY")
    post.reset_mock()
    journey, = find_multimodal_routes(**query)
    assert journey["segments"][1]["transfer_source"] == "distance estimate"
    post.assert_not_called()
