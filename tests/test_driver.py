from uuid import uuid4

from test_rest_foundation import login
from test_search_api import client, search_db


def order(client, passenger):
    route = dict(start=dict(name="Дом", pos=[57.217321, 50.2817486]),
                 end=dict(name="Центр", pos=[57.17, 50.29]))
    fare = client.post("/api/taxi/quote", json=route).json()["fares"]["economy"]
    r = client.post("/api/taxi/bookings",headers=passenger,json=dict(**route,
        entrance="7", tariff="economy",checkout_id=str(uuid4()),expected_total=fare))
    assert r.status_code == 201, r.text
    return r.json()


def test_driver_flow(client):
    p = login(client,"passenger")
    d = login(client,"driver")
    url = "/api/driver"
    assert client.get(url,headers=p).status_code == 403
    first = order(client,p)
    second = order(client,p)
    def move(item,state,headers=d):
        return client.post(f"{url}/{item['id']}/{state}",headers=headers)
    assert first["taxi_status"] == "waiting"
    rows = client.get(url,headers=d).json()["offers"]
    assert len(rows)==2 and "entrance" not in rows[0] and "pos" not in rows[0]
    assert move(first,"accepted",p).status_code == 403
    assert move(first,"completed").status_code == 400
    assert move(first,"accepted").json()["active"]["entrance"] == "7"
    assert move(second,"accepted").status_code == 400
    assert move(first,"arrived").status_code == 200
    assert move(first,"riding").status_code == 200
    assert client.post(f"/api/bookings/{first['id']}/cancel",headers=p,json={}).status_code == 400
    board = move(first,"completed").json()
    assert board["earnings"] == first["total_price"] and board["active"] is None
    assert move(first,"completed").status_code == 400
    assert client.get("/api/bookings",headers=p).json()[-1]["taxi_status"]=="completed"
    assert move(second,"accepted").status_code==200
    assert client.post(f"/api/bookings/{second['id']}/cancel",headers=p,json={}).status_code==200
    assert move(second,"arrived").status_code==400
    assert client.get(url,headers=d).json()["active"] is None

def test_competing_drivers(client, search_db):
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy.orm import Session
    from app.services.auth import _create_account
    from app.database import DEMO_PASSWORD
    from app.config import UserRole
    with Session(search_db) as db:
        _create_account(db,"Second","second@demo.lezdezhet.test",DEMO_PASSWORD,UserRole.DRIVER)
    drivers = [login(client,"driver"), login(client,"second")]
    ride = order(client,login(client,"passenger"))
    path = f"/api/driver/{ride['id']}/"
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda h: client.post(path+"accepted",headers=h).status_code,drivers))
    assert sorted(results)==[200,400]
    other = drivers[results.index(400)]
    assert client.get("/api/driver",headers=other).json()["active"] is None
    assert client.post(path+"arrived",headers=other).status_code==403


def test_expired_request_refundable(client, search_db):
    from datetime import datetime, timedelta
    from sqlalchemy.orm import Session
    from app.models import Booking, RouteSegment
    p, d = login(client, "passenger"), login(client, "driver")
    ride = order(client, p)
    with Session(search_db) as db:
        b = db.get(Booking, ride["id"])
        past = datetime.utcnow() - timedelta(minutes=15)
        b.legs[0].scheduled_pickup_time = past
        db.get(RouteSegment, b.segment_ids[0]).departure_time = past
        db.commit()
    assert client.get("/api/driver", headers=d).json()["offers"] == []
    assert client.get("/api/bookings", headers=p).json()[0]["taxi_status"] == "expired"
    assert client.post(f"/api/bookings/{ride['id']}/cancel",headers=p,json={}).status_code == 200
    receipt = client.get("/api/bookings",headers=p).json()[0]["receipt"]
    assert receipt["refund_cents"] == receipt["paid_cents"]
