from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from test_search_api import client, search_db
from test_driver import order
from test_rest_foundation import login, checkout_payload

URL = "/api/notifications"


def test_taxi_notifications(client, search_db):
    p, d = login(client, "passenger"), login(client, "driver")
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=login(client,"admin")).status_code == 403
    ride = order(client, p)
    path = f"/api/driver/{ride['id']}/"
    def feed(h):
        return client.get(URL, headers=h).json()
    assert [v["kind"] for v in feed(d)["items"]] == ["offer"]
    assert client.post(path+"accepted", headers=d).is_success
    point = dict(lon=57.217321, lat=50.2817486, accuracy=12)
    for _ in range(2):
        assert client.post(path+"location", headers=d, json=point).is_success
    for step in ("arrived", "riding", "completed"):
        assert client.post(path+step, headers=d).is_success
    data = feed(p)
    assert [v["kind"] for v in data["items"]] == ["completed","riding","arrived","near","accepted","booked"]
    assert data["unread"] == 6
    page = client.get(URL+"?limit=2&offset=2", headers=p).json()
    assert page["items"] == data["items"][2:4] and page["more"]
    assert page["unread"] == 6
    ids = [v["id"] for v in data["items"]]
    assert client.post(URL+"/read", headers=d, json={"ids":ids}).is_success
    assert feed(p)["unread"] == 6
    assert client.post(URL+"/read", headers=p, json={"ids":ids}).is_success
    search_db.dispose()
    assert feed(p)["unread"] == 0 and len(feed(p)["items"]) == 6
    assert feed(d)["unread"] == 1


def test_cancellation_and_disruption(client, search_db):
    from app.models import Notification
    p, d = login(client, "passenger"), login(client, "driver")
    ride = order(client, p)
    client.post(f"/api/driver/{ride['id']}/accepted", headers=d)
    for _ in range(2):
        assert client.post(f"/api/bookings/{ride['id']}/cancel", headers=p).is_success
    def kinds(h):
        return [v["kind"] for v in client.get(URL, headers=h).json()["items"]]
    assert kinds(d) == ["cancelled", "offer"]
    assert kinds(p).count("refund") == 1
    payload = checkout_payload(client)
    for _ in range(2):
        item = client.post("/api/bookings", json=payload, headers=p).json()
    assert kinds(p).count("booked") == 2
    assert "transfer" not in kinds(p)
    with Session(search_db) as db:
        reminders = db.scalars(select(Notification).filter_by(kind="transfer")).all()
        assert len(reminders) == 2
        reminders[0].available_at = datetime.utcnow()
        db.commit()
    assert kinds(p)[0] == "transfer"
    first = payload["segment_ids"][0]
    assert client.post(f"/api/segments/{first}/disruption", headers=login(client,"operator"),
                       json={"delay_minutes":1}).is_success
    assert "delay" in kinds(p)
    assert client.post(f"/api/bookings/{item['id']}/cancel", headers=p).is_success
    with Session(search_db) as db:
        assert len(db.scalars(select(Notification).filter_by(kind="transfer")).all()) == 1


def test_inbox_owner_and_rollback(client, search_db, monkeypatch):
    from app.services import notifications
    passenger = login(client, "passenger")
    credentials = dict(email="second@example.test", password="another-user-315")
    client.post("/api/auth/register", json=dict(credentials, name="Test"))
    other = {"Authorization": "Bearer "+client.post("/api/auth/login", json=credentials).json()["token"]}
    payload = checkout_payload(client)
    with monkeypatch.context() as patch:
        original = notifications.booked
        def fail(*args):
            original(*args)
            args[0].flush()
            raise ValueError("simulate checkout rollback")
        patch.setattr(notifications, "booked", fail)
        assert client.post("/api/bookings", json=payload, headers=passenger).status_code == 400
    assert not client.get("/api/wallet", headers=passenger).json()["items"]
    assert client.get(URL, headers=passenger).json()["unread"] == 0
    assert client.post("/api/bookings", json=payload, headers=passenger).is_success
    item = client.get(URL, headers=passenger).json()["items"][0]
    assert client.get(URL, headers=other).json()["items"] == []
    assert not client.get("/api/wallet", headers=other).json()["items"]
    assert len(client.get("/api/wallet", headers=passenger).json()["items"]) == 1
    client.post(URL+"/read", headers=other, json={"ids":[item["id"]]})
    assert client.get(URL, headers=passenger).json()["unread"] == 1
