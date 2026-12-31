from uuid import uuid4

from test_rest_foundation import login
from test_search_api import client, search_db


def order(client, passenger, *, nanny=False, **options):
    route = dict(start=dict(name="Дом", pos=[57.217321, 50.2817486]),
                 end=dict(name="Центр", pos=[57.17, 50.29]))
    fare = client.post("/api/taxi/quote", json=route).json()["fares"]["economy"]
    r = client.post("/api/taxi/bookings",headers=passenger,json=dict(**route,
        nanny=nanny, entrance="7", dropoff_entrance="2Б", tariff="economy",checkout_id=str(uuid4()),expected_total=fare, **options))
    assert r.status_code == 201, r.text
    return r.json()


def test_nanny(client, search_db):
    p, d, a = [login(client, role) for role in ("passenger","driver","admin")]
    uid = client.get("/api/auth/me", headers=d).json()["id"]
    path = f"/api/admin/accounts/{uid}/nanny"
    def grant(value, actor=a):
        return client.put(path, headers=actor, json={"approved":value})
    assert grant(True, d).status_code == 403
    options = ["seat", "handoff", "meet", "quiet", "luggage"]
    trip = order(client, p, nanny=True, preferences=options)
    assert trip["taxi_preferences"] == sorted(options)
    assert trip["nanny"]
    accept = f"/api/driver/{trip['id']}/accepted"
    assert not client.get("/api/driver",headers=d).json()["offers"]
    assert not client.get("/api/notifications",headers=d).json()["items"]
    assert client.post(accept,headers=d).status_code == 403
    assert grant(True).status_code == 200
    offer = client.get("/api/driver",headers=d).json()["offers"][0]
    assert offer["nanny"] and offer["preferences"] == sorted(options)
    assert grant(False).status_code == 200
    assert client.post(accept,headers=d).status_code == 403
    assert grant(True).status_code == 200
    assert client.post(accept,headers=d).json()["active"]["nanny"]
    assert grant(False).status_code == 409
    fix = {"lon":57.2,"lat":50.28,"accuracy":7}
    assert client.post(f"/api/driver/{trip['id']}/location",headers=d,json=fix).status_code == 200
    booking = client.get("/api/bookings",headers=p).json()[0]
    assert booking["taxi_tracking"]["position"]["pos"] == [57.2,50.28]


def test_driver_flow(client, search_db):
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
    from app.models import TaxiTracking
    from sqlalchemy.orm import Session
    location = f"/api/driver/{first['id']}/location"
    point = dict(lon=57.2, lat=50.28, accuracy=7)
    assert client.post(location, headers=d, json=point).status_code == 200
    board = move(first,"completed").json()
    assert client.post(location, headers=d, json=point).status_code == 403
    with Session(search_db) as db:
        assert not db.query(TaxiTracking).filter(TaxiTracking.longitude.isnot(None)).count()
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
    assert client.post(path+"location", headers=other,json=dict(lon=57.2,lat=50.3,accuracy=8)).status_code==403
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


def test_driver_location_lifecycle(client, search_db):
    from datetime import datetime, timedelta
    from sqlalchemy.orm import Session
    from app.models import TaxiTracking

    p, d = login(client, "passenger"), login(client, "driver")
    item = order(client, p)
    url = f"/api/driver/{item['id']}/"
    point = {"lon": 57.18, "lat": 50.28, "accuracy": 10}
    def read():
        return client.get("/api/bookings", headers=p).json()[0]["taxi_tracking"]
    def send(data):
        return client.post(url+"location", headers=d, json=data)
    assert send(point).status_code == 403
    active = client.post(url+"accepted", headers=d).json()["active"]
    assert active["dropoff_entrance"] == "2Б"
    assert client.post(url+"location", headers=p, json=point).status_code == 403
    assert send(dict(point, lon=0)).status_code == 422
    assert send(point).status_code == 200
    pos = read()["position"]
    assert pos["pos"] == [57.18, 50.28]
    assert pos == client.get("/api/driver", headers=d).json()["active"]["position"]
    assert pos["eta"]["target"] == "pickup" and pos["eta"]["minutes"] > 0
    assert pos["eta"]["meters"] > 1000
    assert send(dict(point, accuracy=500)).is_success
    assert read()["position"]["eta"] is None
    assert send(dict(point, lon=57.217321, lat=50.2817486)).is_success
    assert read()["position"]["eta"]["minutes"] == 0
    assert client.get("/api/bookings", headers=login(client,"admin")).json()[0]["taxi_tracking"] is None
    with Session(search_db) as db:
        row = db.query(TaxiTracking).one()
        row.updated_at = datetime.utcnow()-timedelta(minutes=2)
        db.commit()
    assert read()["position"] is None
    assert client.get("/api/driver", headers=d).json()["active"]["position"] is None
    assert send(point).status_code == 200
    assert send({}).status_code == 200
    assert read()["position"] is None
    assert send(point).status_code == 200
    assert client.post(f"/api/bookings/{item['id']}/cancel", headers=p, json={}).status_code==200
    assert read() is None
    assert send(point).status_code == 403
    with Session(search_db) as db:
        assert db.query(TaxiTracking).one().longitude is None


def test_driver_eta_states(client, search_db, monkeypatch):
    from app.services import driver
    passenger, driver_auth = login(client, "passenger"), login(client, "driver")
    item = order(client, passenger)
    url = f"/api/driver/{item['id']}/"
    def transition(state):
        return client.post(url + state, headers=driver_auth).json()["active"]
    transition("accepted")
    point = {"lon": 57.18, "lat": 50.28, "accuracy": 10}
    def send(**extra):
        return client.post(url+"location", headers=driver_auth, json={**point, **extra})
    assert send(age_ms=20000).status_code == 422
    assert send().is_success
    assert send(age_ms=14000, lon=57.19).json()["ignored"]
    def view():
        return client.get("/api/bookings", headers=passenger).json()[0]["taxi_tracking"]
    eta = view()["position"]["eta"]
    assert eta["source"] == "road" and len(eta["path"]) > 1
    monkeypatch.setattr(driver, "drive", lambda a,b: [])
    fallback = view()["position"]["eta"]
    assert fallback["source"] == "estimate" and not fallback["path"]
    assert transition("arrived")["position"]["eta"] is None
    assert view()["position"]["eta"] is None
    destination = transition("riding")["position"]
    assert destination["eta"]["target"] == "destination"
    assert destination == view()["position"]
    assert transition("completed") is None
    assert view() is None


def test_pause_and_preferences(client):
    p, d = login(client, "passenger"), login(client, "driver")
    def pause(value):
        return client.put("/api/driver/shift", headers=d, json={"paused": value})
    def available(nanny=False):
        return client.get("/api/taxi/availability", headers=p, params={"nanny": nanny}).json()
    assert available() == {"eligible": True}
    assert available(True) == {"eligible": False}
    assert client.put("/api/driver/shift", headers=p, json={"paused": True}).status_code == 403
    assert pause(True).json()["paused"]
    assert pause(True).json()["paused"]
    assert available() == {"eligible": False}
    ride = order(client, p, preferences=["quiet", "luggage"])
    assert set(ride["taxi_preferences"]) == {"quiet", "luggage"}
    assert not client.get("/api/notifications", headers=d).json()["items"]
    assert not client.get("/api/driver", headers=d).json()["offers"]
    path = f"/api/driver/{ride['id']}/"
    assert client.post(path + "accepted", headers=d).status_code == 409
    offer = pause(False).json()["offers"][0]
    assert offer["preferences"] == ride["taxi_preferences"]
    assert offer["minutes"] > 0 and "pos" not in offer and "origin" not in offer
    assert client.post(path + "accepted", headers=d).json()["active"]["preferences"] == offer["preferences"]
    assert available() == {"eligible": False}
    assert pause(True).json()["active"]["id"] == ride["id"]
    for state in ("arrived", "riding", "completed"):
        result = client.post(path + state, headers=d)
        assert result.is_success
    assert result.json()["paused"] and not result.json()["active"]
    assert available() == {"eligible": False}
    pause(False)
    assert available() == {"eligible": True}
    assert client.get("/api/bookings", headers=login(client, "admin")).json()[0]["taxi_preferences"] == []


def test_child_preferences_require_nanny(client):
    passenger = login(client, "passenger")
    for option in ("seat", "handoff"):
        response = client.post("/api/taxi/bookings", headers=passenger, json=dict(
            start=dict(name="Home"), end=dict(name="Park"), tariff="economy",
            checkout_id=str(uuid4()), expected_total=100, preferences=[option]))
        assert response.status_code == 422


def test_nanny_pin_and_safety_report(client, search_db):
    p, d, a = [login(client, role) for role in ("passenger", "driver", "admin")]
    uid = client.get("/api/auth/me", headers=d).json()["id"]
    assert client.put(f"/api/admin/accounts/{uid}/nanny", headers=a, json={"approved": True}).is_success
    ride = order(client, p, nanny=True)["id"]
    url = f"/api/bookings/{ride}"
    def move(state, pin=None):
        return client.post(f"/api/driver/{ride}/{state}", headers=d, json={"pin": pin} if pin else {})
    def code(actor=p):
        return client.post(url + "/pin", headers=actor)
    assert move("accepted").is_success
    assert code().status_code == 404
    assert move("arrived").is_success
    assert move("riding").status_code == 409
    assert code(d).status_code == 403
    first = code().json()["pin"]
    assert len(first) == 6 and first.isdigit()
    assert code().json()["pin"] == first
    assert move("riding", first).is_success
    second = code().json()["pin"]
    assert second != first
    for _ in range(4):
        assert move("completed", first).status_code == 409
    assert move("completed", first).status_code == 429
    assert move("completed", second).status_code == 429
    assert code().json()["pin"] == second
    from sqlalchemy.orm import Session
    from app.models import NannyPin
    with Session(search_db) as db:
        db.query(NannyPin).one().blocked_until = None
        db.commit()
    assert move("completed", second).is_success
    assert code().status_code == 404
    for _ in range(2):
        assert client.post(url + "/report", headers=p, json={"reason": "vehicle"}).is_success
    assert client.post(url + "/report", headers=d, json={"reason": "vehicle"}).status_code == 403
    log = client.get("/api/admin/audit", headers=a).json()
    assert sum(e["action"] == "safety_vehicle" and e["target_id"] == ride for e in log) == 1
    assert all(not e["details"] for e in log if e["action"].startswith("nanny_pin"))
