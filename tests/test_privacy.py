"""Role boundaries, validation errors and private response policy."""
from test_driver import order
from test_rest_foundation import login, checkout_payload
from test_search_api import client, search_db


def test_private_responses(client):
    me = client.get("/api/auth/me", headers=login(client, "passenger")).json()
    assert me["session_expires_at"] > 0 and "token_digest" not in me
    secret = "not-a-real-password-" * 10
    bad = client.post("/api/auth/login", json={"email": "bad", "password": secret})
    assert bad.status_code == 422 and secret not in bad.text
    for response in (bad, client.get("/api/admin/accounts"),
                     client.get("/api/auth/me", headers=login(client, "passenger"))):
        assert "no-store" in response.headers["cache-control"]
        assert response.headers["x-content-type-options"] == "nosniff"


def test_ticket_secret_stays_with_owner(client):
    passenger = login(client, "passenger")
    item = client.post("/api/bookings", headers=passenger, json=checkout_payload(client)).json()
    assert item["qr_code_payload"]
    admin = client.get("/api/bookings", headers=login(client, "admin")).json()[0]
    assert admin["qr_code_payload"] == ""
    assert admin["booking_reference"] == item["booking_reference"]
    segment = item["legs"][0]["route_segment_id"]
    report = client.post(f"/api/segments/{segment}/disruption", headers=login(client, "operator"),
                         json={"delay_minutes": 10}).json()["impacted_details"][0]
    assert not {"passenger_name", "passenger_phone", "booking_reference"} & report.keys()


def test_personal_taxi_privacy(client):
    credentials = dict(email="rider@example.test", password="test-rider-password")
    client.post("/api/auth/register", json=dict(credentials, name="Rider")).raise_for_status()
    token = client.post("/api/auth/login", json=credentials).json()["token"]
    rider = {"Authorization": "Bearer " + token}
    assert client.get("/api/taxi/availability", headers=rider).json() == {"eligible": False}
    trip = order(client, rider)
    driver = login(client, "driver")
    assert not client.get("/api/driver", headers=driver).json()["offers"]
    assert not client.get("/api/notifications", headers=driver).json()["items"]
    assert client.post(f"/api/driver/{trip['id']}/accepted", headers=driver).status_code == 403
    origin = trip["legs"][0]["route_segment"]["origin"]
    assert origin
    for path, role in (("/api/operator/segments", "operator"), ("/api/bookings", "admin")):
        data = client.get(path, headers=login(client, role))
        assert data.is_success and origin not in data.text
    assert client.get("/api/bookings", headers=rider).json()[0]["taxi_pickup"]


def test_login_cooldown_isolated_and_expires(client, monkeypatch):
    from app.services import attempts
    clock = [1000]
    monkeypatch.setattr(attempts, "monotonic", lambda: clock[0])
    def invalid(email):
        return client.post("/api/auth/login", json=dict(email=email, password="wrong"))
    for _ in range(8):
        assert invalid("Example@example.test").status_code == 401
    blocked = invalid("example@example.test")
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) == 60
    assert invalid("other@example.test").status_code == 401
    clock[0] += 61
    assert invalid("example@example.test").status_code == 401
