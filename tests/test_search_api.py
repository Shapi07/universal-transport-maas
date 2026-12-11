"""Search contract, local-day boundaries and sorting without external requests."""
from datetime import datetime, timedelta, time
from time import perf_counter

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import api
from app.database import init_db, get_db
from app.models import RouteSegment, SegmentCapacity
from app.services.routing_engine import find_multimodal_routes
from app.timeutils import AKTOBE_TZ, utc_from_local


@pytest.fixture
def search_db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'search.db'}", connect_args={"check_same_thread": False})
    init_db(engine)
    monkeypatch.delenv("OSRM_TRANSFER_POINTS_FILE", raising=False)
    monkeypatch.delenv("TRANSFER_POINTS_FILE", raising=False)
    yield engine
    engine.dispose()


@pytest.fixture
def client(search_db, monkeypatch):
    monkeypatch.setattr(api, "init_db", lambda: None)
    def session():
        with Session(search_db) as db:
            yield db
    api.app.dependency_overrides[get_db] = session
    with TestClient(api.app) as client:
        yield client
    api.app.dependency_overrides.clear()


def params():
    return {"origin": "Central Market", "destination": "11th Microdistrict",
            "departure_date": str(datetime.now(AKTOBE_TZ).date() + timedelta(days=1))}


def test_search_api_contract_and_local_time(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Central Market" in client.get("/api/stops").json()
    response = client.get("/api/routes", params=params())
    assert response.status_code == 200
    result = response.json()
    assert result["timezone"] == "Asia/Aqtobe"
    journey, = result["journeys"]
    assert journey["total_price"] == 850
    assert journey["transfers_count"] == 2
    assert journey["departure_time"].endswith("03:00:00Z")
    assert journey["segments"][0]["departure_str"].endswith("08:00")
    assert journey["segments"][1]["transfer_source"] == "timetable estimate"
    assert client.get("/api/routes", params={**params(), "departure_time": "08:01"}).json()["journeys"] == []
    assert client.get("/api/routes", params={**params(), "include_taxi": "false"}).json()["journeys"] == []
    assert client.get("/api/routes", params={**params(), "reduced_mobility": "true"}).json()["journeys"] == []


@pytest.mark.parametrize("extra", [{"max_transfers": 3}, {"sort_by": "random"}, {"origin": " "},
    {"destination": "Central Market"}, {"departure_time": "12:00Z"}, {"unknown": "value"},
    {"departure_date": "9999-12-31"}])
def test_search_api_validation(client, extra):
    assert client.get("/api/routes", params={**params(), **extra}).status_code == 422


def test_day_boundary_delayed_departure_and_midnight_transfer(search_db):
    day = datetime.now(AKTOBE_TZ).date() + timedelta(days=2)
    with Session(search_db) as db:
        start = utc_from_local(day, time(23, 40))
        first = RouteSegment(transport_type="BUS", route_name="Night bus", operator_name="Synthetic",
            origin="Night A", destination="Night B", departure_time=start,
            arrival_time=start+timedelta(minutes=10), price=120, status="ON_TIME", delay_minutes=0)
        second = RouteSegment(transport_type="TRAIN", route_name="Night train", operator_name="Synthetic",
            origin="Night B", destination="Night C", departure_time=start+timedelta(minutes=25),
            arrival_time=start+timedelta(minutes=40), price=330, status="ON_TIME", delay_minutes=0)
        db.add_all([first, second]); db.commit()
        args = dict(db=db, origin="Night A", destination="Night C",
                    earliest_departure=utc_from_local(day, time(0)), latest_departure=utc_from_local(day+timedelta(days=1), time(0)))
        journey, = find_multimodal_routes(**args)
        assert journey["arrival_str"].startswith((day+timedelta(days=1)).strftime("%d.%m"))
        first.delay_minutes = 10
        db.commit()
        assert find_multimodal_routes(**args) == []
        first.delay_minutes = 30
        second.delay_minutes = 40
        db.commit()
        assert find_multimodal_routes(**args) == []  # first departure shifted into next local day
        args.update(earliest_departure=utc_from_local(day+timedelta(days=1), time(0)),
                    latest_departure=utc_from_local(day+timedelta(days=2), time(0)))
        assert len(find_multimodal_routes(**args)) == 1
        second.status = "CANCELLED"; db.commit()
        assert find_multimodal_routes(**args) == []


def test_sorting_and_full_departure_exclusion(search_db):
    start = datetime.utcnow() + timedelta(days=3)
    with Session(search_db) as db:
        for name, minutes, fare in [("Fast", 10, 300), ("Cheap", 30, 120)]:
            db.add(RouteSegment(transport_type="BUS", route_name=name, operator_name="Synthetic",
                origin="Sort A", destination="Sort B", departure_time=start,
                arrival_time=start+timedelta(minutes=minutes), price=fare, status="ON_TIME"))
        db.commit()
        args=dict(db=db, origin="Sort A", destination="Sort B", earliest_departure=start)
        assert find_multimodal_routes(**args)[0]["total_price"] == 300
        cheap = find_multimodal_routes(**args, sort_by="price")[0]
        assert cheap["total_price"] == 120
        db.add(SegmentCapacity(segment_id=cheap["segment_ids"][0], seats=0)); db.commit()
        assert len(find_multimodal_routes(**args)) == 1


def test_search_performance_on_seed(search_db):
    with Session(search_db) as db:
        start = perf_counter()
        result = find_multimodal_routes(db, "Central Market", "11th Microdistrict")
        elapsed = perf_counter() - start
        assert result
        # Small local seed smoke check, not a 100-session load test.
        assert elapsed < 0.2, f"Seed search took {elapsed:.3f}s"
