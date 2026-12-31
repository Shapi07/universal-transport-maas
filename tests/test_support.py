from sqlalchemy.orm import Session
from app.models import WalletEntry
from test_driver import order
from test_rest_foundation import login
from test_search_api import client, search_db


def test_support_refund(client, search_db):
    p, a, d = [login(client, role) for role in ("passenger", "admin", "driver")]
    ride = order(client, p)["id"]
    body = {"booking_id": ride, "category": "refund", "text": "Wrong destination"}
    ticket = client.post("/api/support", headers=p, json=body)
    assert ticket.status_code == 201
    path = "/api/support/" + str(ticket.json()["id"])
    assert client.post("/api/support", headers=p, json=body).status_code == 409
    assert client.get("/api/support", headers=d).status_code == 403
    assert client.post(path, headers=p, json={"action": "refund"}).status_code == 403
    assert client.post(path, headers=a, json={"action": "reply", "text": "Checking"}).is_success
    assert client.get("/api/support", headers=p).json()[0]["status"] == "review"
    assert client.post(path, headers=p, json={"text": "Thanks"}).is_success
    result = client.post(path, headers=a, json={"action": "refund"})
    assert result.json()["status"] == "refunded"
    assert result.json()["refund_cents"] > 0
    assert client.post(path, headers=a, json={"action": "refund"}).status_code == 409
    with Session(search_db) as db:
        assert db.query(WalletEntry).filter_by(booking_id=ride, kind="refund").one().amount_cents == result.json()["refund_cents"]
    assert client.get("/api/bookings", headers=p).json()[0]["status"] == "cancelled"


def test_support_privacy_and_resolution(client, search_db):
    p, a = login(client, "passenger"), login(client, "admin")
    ride = order(client, p)["id"]
    from app.services.auth import _create_account
    from app.config import UserRole
    from app.database import DEMO_PASSWORD
    with Session(search_db) as db:
        _create_account(db, "Other", "other@example.test", DEMO_PASSWORD, UserRole.PASSENGER)
        db.commit()
    token = client.post("/api/auth/login", json={"email": "other@example.test", "password": DEMO_PASSWORD}).json()["token"]
    other = {"Authorization": "Bearer " + token}
    body = {"category": "complaint", "text": "Question", "booking_id": ride}
    assert client.post("/api/support", headers=other, json=body).status_code == 404
    ticket = client.post("/api/support", headers=p, json=body).json()
    path = "/api/support/" + str(ticket["id"])
    assert client.get("/api/support", headers=other).json() == []
    assert client.post(path, headers=other, json={"text": "Hi"}).status_code == 404
    assert client.post(path, headers=a, json={"action": "refund"}).status_code == 409
    assert client.post(path, headers=a, json={"action": "resolve", "text": "Resolved"}).is_success
    assert client.get("/api/support", headers=p).json()[0]["messages"][-1]["text"] == "Resolved"
    assert client.post(path, headers=p, json={"text": "More"}).status_code == 409


def test_cancelled_trip_cannot_be_refunded_twice(client):
    p, a = login(client, "passenger"), login(client, "admin")
    ride = order(client, p)["id"]
    ticket = client.post("/api/support", headers=p, json={
        "booking_id": ride, "category": "refund", "text": "Cancel please"}).json()
    assert client.post(f"/api/bookings/{ride}/cancel", headers=p).is_success
    path = "/api/support/" + str(ticket["id"])
    assert client.post(path, headers=a, json={"action": "refund"}).status_code == 409
    assert client.post(path, headers=a, json={"action": "reject", "text": "Already refunded"}).json()["status"] == "rejected"


def test_ride_report_opens_one_ticket(client):
    p, a, d = [login(client, role) for role in ("passenger", "admin", "driver")]
    ride = order(client, p)["id"]
    assert client.post(f"/api/driver/{ride}/accepted", headers=d).is_success
    for _ in range(2):
        assert client.post(f"/api/bookings/{ride}/report", headers=p, json={"reason": "vehicle"}).is_success
    ticket, = client.get("/api/support", headers=a).json()
    assert ticket["booking_id"] == ride and ticket["category"] == "vehicle"
