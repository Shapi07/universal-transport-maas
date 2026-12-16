from uuid import uuid4

import pytest

from test_search_api import client, search_db, params
from test_rest_foundation import login
from test_timetable import preview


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
    assert buy(expected_total=1).status_code == 400
    ticket = buy().json()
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


def test_only_bus_discounted(client, search_db):
    p = login(client,"passenger")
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
    journey = client.get("/api/routes",params=dict(params(),fare_tier="student")).json()["journeys"][0]
    body = dict(segment_ids=journey["segment_ids"],expected_total=journey["total_price"],
                fare_tier="student",checkout_id=str(uuid4()))
    ticket = client.post("/api/bookings",json=body,headers=p).json()
    bus = next(l for l in ticket["legs"] if l["route_segment"]["transport_type"] == "BUS")
    assert ticket["discount"]["saved_cents"] == bus["route_segment"]["price"] * 50
    assert ticket["total_price"] == journey["base_total"] - ticket["discount"]["saved_cents"]/100
