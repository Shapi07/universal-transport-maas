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
    assert {row["destination"] for row in rows} == {"Атырау", "Астана"}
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
