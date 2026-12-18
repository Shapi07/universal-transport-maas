from uuid import uuid4

from test_rest_foundation import login
from test_search_api import client, search_db


def test_home_pickup(client):
    headers = login(client, "passenger")
    route = dict(start=dict(name="Дом", pos=[57.217321, 50.2817486]),
                 end=dict(name="Центр", pos=[57.17, 50.29]))
    quote = client.post("/api/taxi/quote", json=route).json()
    assert len(quote["path"]) > 2
    body = dict(**route, tariff="economy", entrance="3Б", checkout_id=str(uuid4()),
                expected_total=quote["fares"]["economy"])
    body["preferences"] = ["meet", "quiet"]
    response = client.post("/api/taxi/bookings", headers=headers, json=body)
    assert response.status_code == 201, response.text
    item = response.json()
    assert item["taxi_pickup"] == dict(entrance="3Б", pos=route["start"]["pos"])
    assert client.get("/api/bookings", headers=headers).json()[0]["taxi_pickup"] == item["taxi_pickup"]
    assert client.post("/api/taxi/bookings", headers=headers, json=body).json()["id"] == item["id"]
    assert client.post("/api/taxi/bookings", headers=headers, json={**body,"entrance":"x"*21}).status_code == 422
    assert item["taxi_preferences"] == ["meet", "quiet"]
    for choices, status in [(["quiet", "meet"], 201), (["quiet"], 400), (["invalid"], 422)]:
        retry = client.post("/api/taxi/bookings", headers=headers, json=dict(body, preferences=choices))
        assert retry.status_code == status
        if retry.is_success:
            assert retry.json()["id"] == item["id"]
