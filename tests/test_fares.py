from uuid import uuid4

import pytest

from test_search_api import client, search_db, params
from test_rest_foundation import login
from test_timetable import preview


def approve(client, passenger, tier):
    request = client.post("/api/benefit", headers=passenger, json={"tier": tier})
    assert request.status_code == 200
    row = request.json()
    admin = login(client, "admin")
    response = client.post(f"/api/admin/benefits/{row['user_id']}", headers=admin,
                           json={"revision": row["revision"], "action": "approve"})
    assert response.json()["status"] == "approved"


def test_review(client, search_db):
    p, a = login(client, "passenger"), login(client, "admin")
    assert client.get("/api/admin/benefits", headers=p).status_code == 403
    def apply():
        return client.post("/api/benefit", headers=p, json={"tier":"student"})
    first = apply().json()
    assert first["status"] == "pending"
    assert apply().status_code == 409
    path = f"/api/admin/benefits/{first['user_id']}"
    def decide(row, action, actor=a):
        return client.post(path, headers=actor, json={"revision":row["revision"],"action":action})
    assert decide(first,"approve",p).status_code == 403
    assert decide(first,"reject").json()["status"] == "rejected"
    second = apply().json()
    assert decide(first,"approve").status_code == 409
    active = decide(second,"approve").json()
    assert active["expires_at"]
    assert client.get("/api/benefit",headers=p).json()["status"] == "approved"
    assert decide(active,"revoke").json()["status"] == "revoked"
    assert client.get("/api/admin/audit",headers=a).json()[0]["action"] == "benefit_revoke"


@pytest.mark.parametrize("tier,total", [("student",80), ("social",0)])
def test_city_discount(client, search_db, tier, total):
    p = login(client, "passenger")
    query = dict(start="ЖК Сункар", end="Пятак", priority="cheapest", fare_tier=tier)
    trip = client.post("/api/city/journey", json=query).json()["journey"]
    assert trip["estimate_kzt"] == total
    assert trip["base_total"] == 80 * len(trip["legs"])
    assert all(leg["estimate_kzt"] == total/2 for leg in trip["legs"])
    body = dict(preview(client), fare_tier=tier, expected_total=total)
    schedule = client.post("/api/city/timetable", json=body).json()
    assert schedule["options"][0]["total"] == total
    def buy(**overrides):
        return client.post("/api/city/bookings", json=body | overrides, headers=p)
    assert buy(fare_tier="unknown").status_code == 422
    assert buy().status_code == 403
    approve(client,p,tier)
    assert buy(fare_tier="student" if tier=="social" else "social").status_code == 403
    assert buy(expected_total=1).status_code == 400
    ticket = buy().json()
    stats = client.get("/api/analytics", headers=login(client,"admin")).json()
    assert stats["net_cents"] == total * 100 and stats["trips"] == 1
    assert stats["legs"] == 2 and stats["estimated"] == 0
    assert ticket["total_price"] == total and ticket["qr_code_payload"]
    assert ticket["receipt"]["paid_cents"] == total * 100
    assert ticket["discount"] == {"tier":tier, "saved_cents":(160-total)*100}
    assert buy().json()["id"] == ticket["id"]
    assert buy(fare_tier="standard", expected_total=160).status_code == 400
    leg = ticket["legs"][0]
    assert leg["route_segment"]["price"] == 80
    result = client.post(f"/api/segments/{leg['route_segment_id']}/validate",
        headers=login(client,"operator"), json={"payload":ticket["qr_code_payload"]})
    assert result.json()["valid"]
    search_db.dispose()
    assert client.get("/api/bookings", headers=p).json()[0]["discount"] == ticket["discount"]
    refund = client.post(f"/api/bookings/{ticket['id']}/cancel",headers=p).json()
    assert 0 <= refund["refund_cents"] <= total*100
    ledger = client.get("/api/wallet", headers=p).json()
    assert ledger["balance_cents"] == ledger["initial_cents"] - total*100 + refund["refund_cents"]


def test_expired_benefit(client, search_db):
    from datetime import datetime, timedelta
    from sqlalchemy.orm import Session
    from app.models import Benefit

    p = login(client, "passenger")
    approve(client, p, "social")
    with Session(search_db) as db:
        db.query(Benefit).one().expires_at = datetime.utcnow() - timedelta(minutes=1)
        db.commit()
    assert client.get("/api/benefit", headers=p).json()["status"] == "expired"
    body = dict(preview(client), fare_tier="social", expected_total=0)
    assert client.post("/api/city/bookings", json=body, headers=p).status_code == 403
    approve(client, p, "student")


def test_only_bus_discounted(client, search_db):
    p = login(client,"passenger")
    approve(client,p,"social")
    train = client.get("/api/rail").json()[1]
    query = dict(start="ЖК Сункар",number=train["number"],day=train["day"],coach="coupe")
    normal = client.post("/api/connections",json=query).json()
    discounted = client.post("/api/connections",json=dict(query,fare_tier="social")).json()
    for option in discounted:
        original = next(o for o in normal if o["kind"] == option["kind"])
        assert option["total"] == sum(l["price"] for l in original["legs"] if l["mode"] != "BUS")
    mixed = next(o for o in discounted if o["kind"] == "mixed")
    request = dict(query,fare_tier="social",choice=mixed["choice"],checkout_id=str(uuid4()),expected_total=mixed["total"])
    ticket = client.post("/api/connections/bookings",json=request,headers=p).json()
    assert ticket["discount"]["saved_cents"] == 8000
    assert ticket["total_price"] == mixed["total"]


def test_demo_fares(client, search_db):
    p = login(client,"passenger")
    approve(client,p,"student")
    journey = client.get("/api/routes",params=dict(params(),fare_tier="student")).json()["journeys"][0]
    body = dict(segment_ids=journey["segment_ids"],expected_total=journey["total_price"],
                fare_tier="student",checkout_id=str(uuid4()))
    ticket = client.post("/api/bookings",json=body,headers=p).json()
    bus = next(l for l in ticket["legs"] if l["route_segment"]["transport_type"] == "BUS")
    assert ticket["discount"]["saved_cents"] == bus["route_segment"]["price"] * 50
    assert ticket["total_price"] == journey["base_total"] - ticket["discount"]["saved_cents"]/100
