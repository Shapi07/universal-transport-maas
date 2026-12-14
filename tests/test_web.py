from test_search_api import client, search_db


def test_map_and_address(client):
    result = client.get("/api/city/map")
    assert result.status_code == 200
    data = result.json()
    assert data["points"]["46/0"]["name"] == "ЖК Сункар"
    assert len(data["roads"]) >= 250
    found = client.post("/api/city/addresses", json={"q": "Абилкайыр Хана 101А"})
    assert found.json()[0]["pos"][0] > 57
    assert client.post("/api/city/addresses", json={"q": ""}).status_code == 422


def test_taxi(client):
    from uuid import uuid4
    from test_rest_foundation import login
    headers = login(client, "passenger")
    route = {"start": {"name": "ЖК Сункар"}, "end": {"name": "Аэропорт"}}
    url = "/api/taxi/"
    result = client.post(url+"quote", json=route)
    assert result.status_code == 200, result.text
    quote = result.json()
    assert quote["km"] > 0 and quote["fares"]["comfort"] > quote["fares"]["economy"]
    for end in [route["start"], {"name": "GPS", "pos": [0, 0]}, {"name": "unknown"}]:
        assert client.post(url+"quote", json={**route, "end": end}).status_code == 400
    body = dict(route, tariff="comfort", expected_total=quote["fares"]["comfort"], checkout_id=str(uuid4()))
    def buy(**changes):
        return client.post(url+"bookings", json={**body, **changes}, headers=headers)
    assert buy(expected_total=1).status_code == 400
    old = client.get("/api/segments").json()
    ticket = buy().json()
    assert ticket["qr_code_payload"] and ticket["receipt"]["paid_cents"] == body["expected_total"]*100
    assert buy().json()["id"] == ticket["id"]
    assert buy(tariff="economy", expected_total=quote["fares"]["economy"]).status_code == 400
    assert client.get("/api/segments").json() == old
    assert client.post(f"/api/bookings/{ticket['id']}/cancel", headers=headers).status_code == 200


def test_rail_checkout(client):
    from uuid import uuid4
    from test_rest_foundation import login
    from datetime import datetime
    headers = login(client, "passenger")
    def board():
        return client.get("/api/rail").json()
    rows = board()
    assert {row["destination"] for row in rows} == {"Атырау", "Астана", "Алматы-1", "Уральск"}
    row = rows[0]
    assert datetime.fromisoformat(row["arrival"]).date() > datetime.fromisoformat(row["departure"]).date()
    fare = row["classes"]["coupe"]
    body = dict(number=row["number"], day=row["day"], coach="coupe",
                expected_total=fare["price"], checkout_id=str(uuid4()))
    def buy(**overrides):
        return client.post("/api/rail/bookings", json={**body, **overrides}, headers=headers)
    assert buy(expected_total=2).status_code == 400
    assert buy(day="2000-01-01").status_code == 400
    assert buy(coach="unknown").status_code == 422
    ticket = buy().json()
    assert ticket["qr_code_payload"] and "Купе" in ticket["legs"][0]["route_segment"]["route_name"]
    assert buy().json()["id"] == ticket["id"]
    assert board()[0]["classes"]["coupe"]["left"] == fare["left"]-1
    assert board()[0]["classes"]["open"] == row["classes"]["open"]
    assert client.post(f"/api/bookings/{ticket['id']}/cancel", headers=headers).status_code == 200
    assert board()[0]["classes"] == row["classes"]


def test_multimodal_pass(client, search_db):
    from uuid import uuid4
    from test_rest_foundation import login
    from sqlalchemy.orm import Session
    from app.models import RouteSegment
    from datetime import datetime
    passenger = login(client, "passenger")
    operator = login(client, "operator")
    train = client.get("/api/rail").json()[1]
    query = dict(start="ЖК Сункар", number=train["number"], day=train["day"], coach="coupe")
    def count():
        with Session(search_db) as db:
            return db.query(RouteSegment).count()
    before = count()
    result = client.post("/api/connections", json=query)
    assert result.status_code == 200, result.text
    options = result.json()
    assert {o["kind"] for o in options} == {"bus", "taxi", "mixed"}
    assert count() == before
    costs = {o["kind"]: o["total"] for o in options}
    assert costs["mixed"] < costs["taxi"]
    assert options[0]["total"] == min(o["total"] for o in options)
    for item in options:
        assert item["total"] == sum(l["price"] for l in item["legs"])
        for a, b in zip(item["legs"], item["legs"][1:]):
            gap = datetime.fromisoformat(b["departure"]) - datetime.fromisoformat(a["arrival"])
            assert gap.total_seconds() >= (30 if b["mode"] == "TRAIN" else 10)*60
    for item in sorted(options, key=lambda o: -len(o["legs"])):
        request = dict(query, choice=item["choice"], checkout_id=str(uuid4()), expected_total=item["total"])
        def buy(**updates):
            return client.post("/api/connections/bookings", headers=passenger, json={**request, **updates})
        n = count()
        assert buy(expected_total=1).status_code == 400
        assert buy(choice="forged").status_code == 400
        assert count() == n
        result = buy()
        assert result.status_code == 201, result.text
        ticket = result.json()
        assert buy().json()["id"] == ticket["id"]
        assert len(ticket["legs"]) == len(item["legs"])
        assert ticket["receipt"]["paid_cents"] == item["total"] * 100
        def validate(leg):
            return client.post(f"/api/segments/{leg['route_segment_id']}/validate",
                               headers=operator, json={"payload": ticket["qr_code_payload"]}).json()["valid"]
        assert all(validate(l) for l in ticket["legs"])
        assert client.post(f"/api/bookings/{ticket['id']}/cancel", headers=passenger).status_code == 200
        assert not any(validate(l) for l in ticket["legs"])
        if item["kind"] == "bus":
            from app.models import SegmentCapacity
            with Session(search_db) as db:
                db.get(SegmentCapacity, ticket["legs"][0]["route_segment_id"]).seats = 0
                db.commit()
            fresh = client.post("/api/connections", json=query).json()
            fallback = next(o for o in fresh if o["kind"] == "bus")
            assert fallback["choice"] != item["choice"]
            assert buy(checkout_id=str(uuid4())).status_code == 400


def test_intercity_disruption_keeps_boarding_margin(client):
    from uuid import uuid4
    from datetime import datetime
    from test_rest_foundation import login
    passenger, operator = login(client, "passenger"), login(client, "operator")
    train = client.get("/api/rail").json()[0]
    query = dict(start="ЖК Сункар", number=train["number"], day=train["day"], coach="open")
    plans = client.post("/api/connections", json=query).json()
    plan = next(p for p in plans if p["kind"] == "mixed")
    ticket = client.post("/api/connections/bookings", headers=passenger,
                         json=dict(query, choice=plan["choice"], expected_total=plan["total"],
                                   checkout_id=str(uuid4()))).json()
    bus, cab, rail = ticket["legs"]
    wait = datetime.fromisoformat(cab["scheduled_pickup_time"]) - datetime.fromisoformat(bus["arrival_time"])
    delay = int(wait.total_seconds()/60) - 5
    response = client.post(f"/api/segments/{bus['route_segment_id']}/disruption",
                           headers=operator, json={"delay_minutes": delay})
    assert response.status_code == 200
    updated = client.get("/api/bookings", headers=passenger).json()[0]
    assert updated["legs"][1]["segment_status"] == "rescheduled"
    assert updated["legs"][2]["segment_status"] == "missed_connection"
    assert updated["total_price"] == ticket["total_price"]
    assert response.json()["impacted_details"][0]["requires_assistance"]


def test_weekly_board_and_station_margin(client):
    from datetime import datetime, timedelta
    from uuid import uuid4
    from test_rest_foundation import login
    rows = client.get("/api/rail").json()
    assert len(rows) == 28 and len({r["day"] for r in rows}) == 7
    user = login(client, "passenger")
    for n in ("034Т", "007Р"):
        row = next(r for r in reversed(rows) if r["number"] == n)
        assert row["arrival"][:10] > row["day"]
        query = dict(day=row["day"], number=n, coach="open", start="ЖК Сункар", boarding_minutes=60)
        plans = client.post("/api/connections", json=query).json()
        assert {p["kind"] for p in plans} == {"bus", "mixed", "taxi"}
        for option in plans:
            legs = option["legs"]
            assert datetime.fromisoformat(legs[-1]["departure"]) - datetime.fromisoformat(legs[-2]["arrival"]) >= timedelta(hours=1)
        mixed = next(p for p in plans if p["kind"] == "mixed")
        bus, cab, train = mixed["legs"]
        assert datetime.fromisoformat(cab["departure"]) - datetime.fromisoformat(bus["arrival"]) == timedelta(minutes=10)
        body = dict(**query, choice=mixed["choice"], expected_total=mixed["total"], checkout_id=str(uuid4()))
        assert client.post("/api/connections/bookings",headers=user,json={**body,"boarding_minutes":30}).status_code == 400
        paid = client.post("/api/connections/bookings",headers=user,json=body)
        assert paid.status_code == 201, paid.text
        assert len(paid.json()["legs"]) == 3 and paid.json()["qr_code_payload"]
    assert client.post("/api/connections",json={**query,"boarding_minutes":5}).status_code == 422
