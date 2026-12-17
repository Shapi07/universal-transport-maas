"""End-to-end REST authorization, transactions, recovery and local latency."""
from time import perf_counter
from uuid import uuid4
import pytest
from sqlalchemy import event
from app.database import DEMO_PASSWORD
from app.models import BookingSettlement
from test_search_api import client, search_db, params


def login(client, role):
    result = client.post("/api/auth/login", json={"email": f"{'testadmin' if role == 'admin' else role}@demo.lezdezhet.test", "password": DEMO_PASSWORD})
    assert result.status_code == 200
    return {"Authorization": "Bearer " + result.json()["token"]}


def checkout_payload(client):
    journey = client.get("/api/routes", params=params()).json()["journeys"][0]
    return {"segment_ids": journey["segment_ids"], "expected_total": journey["total_price"], "checkout_id": str(uuid4())}


def test_rest_booking_recovery_refund_and_audit(client):
    passenger, operator, admin = [login(client, role) for role in ("passenger", "operator", "admin")]
    payload = checkout_payload(client)
    before = client.get("/api/segments").json()
    result = client.post("/api/bookings", headers=passenger, json=payload)
    assert result.status_code == 201, result.text
    item = result.json()
    assert len(item["legs"]) == 3
    assert "segments_json" not in item
    assert item["receipt"]["paid_cents"] == 85000
    assert client.post("/api/bookings", headers=passenger, json=payload).json()["id"] == item["id"]
    first = payload["segment_ids"][0]
    assert client.post(f"/api/segments/{first}/validate", headers=operator,
                       json={"payload": item["qr_code_payload"]}).json()["valid"]
    assert client.post(f"/api/segments/{first}/disruption", headers=operator,
                       json={"delay_minutes": 25}).status_code == 200
    changed = client.get("/api/bookings", headers=passenger).json()[0]
    assert changed["legs"][0]["scheduled_pickup_time"] != item["legs"][0]["scheduled_pickup_time"]
    assert changed["status"].lower() == "rescheduled"
    after = client.get("/api/segments").json()
    assert [(r["departure_time"], r["arrival_time"]) for r in before] == [(r["departure_time"], r["arrival_time"]) for r in after]
    refund = client.post(f'/api/bookings/{item["id"]}/cancel', headers=admin)
    assert refund.json()["refund_cents"] == 85000
    assert client.patch(f"/api/segments/{first}", headers=operator, json={"fare": 121, "capacity": 55}).status_code == 200
    actions = {row["action"] for row in client.get("/api/admin/audit", headers=admin).json()}
    assert {"forced_refund", "qr_validation", "fare_changed", "capacity_changed"} <= actions


def test_rest_scoping_and_untrusted_identity(client):
    passenger, operator, admin = [login(client, role) for role in ("passenger", "operator", "admin")]
    assert client.get("/api/bookings").status_code == 401
    assert client.get("/api/admin/accounts", headers=passenger).status_code == 403
    accounts = client.get("/api/admin/accounts", headers=admin).json()
    operator_id = next(a["user"]["id"] for a in accounts if a["user"]["role"] == "OPERATOR")
    first = client.get("/api/segments").json()[0]["id"]
    assert client.put(f"/api/admin/accounts/{operator_id}/segments", headers=admin, json={"segment_ids": []}).status_code == 200
    for method, suffix, body in [("PATCH", "", {"fare": 1, "capacity": 2}),
                                 ("POST", "/disruption", {"delay_minutes": 15}),
                                 ("POST", "/validate", {"payload": "fake"})]:
        assert client.request(method, f"/api/segments/{first}{suffix}", headers=operator, json=body).status_code == 403
    payload = checkout_payload(client)
    assert client.post("/api/bookings", headers=passenger, json={**payload, "user_id": operator_id}).status_code == 422
    own = client.post("/api/bookings", headers=passenger, json=payload).json()
    register = client.post("/api/auth/register", json={"name": "Other", "email": "other@example.test", "password": "another-test-password"})
    assert register.status_code == 201
    token = client.post("/api/auth/login", json={"email": "other@example.test", "password": "another-test-password"}).json()["token"]
    other = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/bookings", headers=other).json() == []
    assert client.post(f'/api/bookings/{own["id"]}/cancel', headers=other).status_code in (400, 403)
    passenger_id = client.get("/api/auth/me", headers=passenger).json()["id"]
    assert client.patch(f"/api/admin/accounts/{passenger_id}", headers=admin, json={"role": "OPERATOR", "suspended": True}).status_code == 200
    assert client.get("/api/auth/me", headers=passenger).status_code == 401
    actions = {row["action"] for row in client.get("/api/admin/audit", headers=admin).json()}
    assert {"role_changed", "suspension_changed"} <= actions


def test_rest_checkout_atomic_rollback(client):
    passenger = login(client, "passenger")
    def fail(*args):
        raise RuntimeError("injected receipt failure")
    event.listen(BookingSettlement, "before_insert", fail)
    try:
        with pytest.raises(RuntimeError, match="injected receipt failure"):
            client.post("/api/bookings", headers=passenger, json=checkout_payload(client))
    finally:
        event.remove(BookingSettlement, "before_insert", fail)
    assert client.get("/api/bookings", headers=passenger).json() == []
    assert client.post("/api/bookings", headers=passenger, json=checkout_payload(client)).status_code == 201


def test_core_rest_latency_under_200ms(client, monkeypatch):
    # Local seeded database; excludes password hashing and external routing/network.
    monkeypatch.setenv("OSRM_OFFLINE", "1")
    passenger, admin = login(client, "passenger"), login(client, "admin")
    payload = checkout_payload(client)
    operations = [("GET", "/api/routes", {"params": params()}),
                  ("GET", "/api/bookings", {"headers": passenger}),
                  ("POST", "/api/bookings", {"headers": passenger, "json": payload}),
                  ("GET", "/api/admin/audit", {"headers": admin})]
    measurements = []
    for method, path, kwargs in operations:
        start = perf_counter()
        response = client.request(method, path, **kwargs)
        elapsed = perf_counter() - start
        assert response.status_code in (200, 201), response.text
        measurements.append((path, elapsed))
    item = client.get("/api/bookings", headers=passenger).json()[0]
    operator = login(client, "operator")
    first = payload["segment_ids"][0]
    for path, headers, body in [
        (f"/api/segments/{first}/validate", operator, {"payload": item["qr_code_payload"]}),
        (f"/api/segments/{first}/disruption", operator, {"delay_minutes": 5}),
        (f'/api/bookings/{item["id"]}/cancel', passenger, None),
    ]:
        start = perf_counter()
        response = client.post(path, headers=headers, json=body)
        measurements.append((path, perf_counter() - start))
        assert response.status_code == 200, response.text
    print("Core REST latency (ms):", [(path, round(elapsed * 1000, 2)) for path, elapsed in measurements])
    assert all(elapsed < .2 for _, elapsed in measurements), measurements


def test_admin_directory(client, monkeypatch):
    from app.services import accounts
    admin = login(client, "admin")
    passenger = login(client, "passenger")
    path = "/api/admin/accounts"
    assert client.get(path, headers=login(client, "operator")).status_code == 403

    def row(email):
        return next(r for r in client.get(path, headers=admin).json() if r["user"]["email"] == email)

    email = f"{uuid4()}@example.test"
    credentials = dict(email=email, password="Example123!" + str(uuid4()))
    assert client.post("/api/auth/register", json=dict(name="Test", **credentials)).status_code == 201
    assert row(email)["last_login"] is None
    assert client.post("/api/auth/login", json=credentials).status_code == 200
    result = row(email)
    assert result["registered_at"] and result["last_login"] and result["provider"] == "email"
    assert "password_hash" not in str(result)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client")
    monkeypatch.setattr(accounts, "google_claims", lambda *args: dict(
        sub="private-google-sub", email="google@example.test", email_verified=True))
    assert client.post("/api/auth/google", json={"credential":"signed"}).json()["token"]
    google = row("google@example.test")
    assert google["provider"] == "google" and google["last_login"]
    assert "private-google-sub" not in str(google)
    before = row("passenger@demo.lezdezhet.test")
    assert before["provider"] == "demo"
    assert client.post("/api/bookings", headers=passenger, json=checkout_payload(client)).is_success
    assert row("passenger@demo.lezdezhet.test")["booking_count"] == before["booking_count"] + 1
