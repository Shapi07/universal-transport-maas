from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.models import Booking, RouteSegment
from test_rest_foundation import login, checkout_payload
from test_search_api import client, search_db

URL = "/api/analytics"


def test_reports(client, search_db):
    admin, passenger, operator = [login(client, r) for r in ("admin", "passenger", "operator")]
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=passenger).status_code == 403
    assert client.get(URL, headers=login(client, "driver")).status_code == 403
    assert client.get(URL+"?days=8", headers=admin).status_code == 422

    def report(headers=admin, days=7):
        return client.get(URL, headers=headers, params={"days":days}).json()

    assert len(report()["daily"]) == 7
    assert report()["trips"] == 0
    body = checkout_payload(client)
    ticket = client.post("/api/bookings", headers=passenger, json=body).json()
    data = report()
    assert data["trips"] == 1 and data["legs"] == 3
    assert data["net_cents"] == ticket["receipt"]["paid_cents"]
    assert sum(r["net_cents"] for r in data["routes"]) == data["net_cents"]
    assert data["daily"][-1]["trips"] == 1
    assert ticket["qr_code_payload"] not in str(data)
    uid = client.get("/api/auth/me", headers=operator).json()["id"]
    path = f"/api/admin/accounts/{uid}/segments"
    first = ticket["legs"][0]["route_segment"]
    assert client.put(path, headers=admin, json={"segment_ids":[first["id"]]}).is_success
    with Session(search_db) as db:
        db.get(RouteSegment, first["id"]).price += 55
        db.commit()
    scope = report(operator)
    assert scope["trips"] == scope["legs"] == len(scope["routes"]) == 1
    assert scope["net_cents"] == first["price"]*100
    assert scope["routes"][0]["name"] == first["route_name"]
    assert client.post(f"/api/bookings/{ticket['id']}/cancel", headers=admin).is_success
    assert report()["cancelled"] == 1 and report()["net_cents"] == 0
    assert report(operator)["refunded_cents"] == first["price"]*100
    assert not report()["routes"]
    assert client.put(path, headers=admin, json={"segment_ids":[]}).is_success
    assert report(operator)["trips"] == 0
    with Session(search_db) as db:
        db.get(Booking, ticket["id"]).created_at = datetime.utcnow()-timedelta(days=12)
        db.commit()
    assert report()["trips"] == 0 and report(days=30)["trips"] == 1


def test_legacy_and_rounding(client, search_db):
    from app.models import LegPayment
    from app.services.analytics import allocate
    from app.timeutils import AKTOBE_TZ, utc_from_local
    from datetime import time

    assert allocate(5, [1, 1, 1]) == [2, 1, 2]
    assert allocate(1, [0, 5, 0]) == [0, 1, 0]
    p, a = login(client, "passenger"), login(client, "admin")
    trip = client.post("/api/bookings", headers=p, json=checkout_payload(client)).json()
    with Session(search_db) as db:
        db.query(LegPayment).delete()
        start = datetime.now(AKTOBE_TZ).date() - timedelta(days=6)
        db.get(Booking, trip["id"]).created_at = utc_from_local(start, time.min)
        db.commit()
    data = client.get(URL, headers=a).json()
    assert data["estimated"] == 1 and data["daily"][0]["trips"] == 1
    assert sum(r["net_cents"] for r in data["routes"]) == trip["receipt"]["paid_cents"]
