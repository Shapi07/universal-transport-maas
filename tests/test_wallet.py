from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from test_rest_foundation import login, checkout_payload
from test_search_api import client, search_db


def test_wallet(client, search_db):
    p = login(client, "passenger")
    admin = login(client, "admin")
    def read(**params):
        return client.get("/api/wallet", headers=p, params=params).json()

    assert client.get("/api/wallet", headers=admin).status_code == 403
    assert read()["balance_cents"] == 5_000_000
    data = {"amount": 1000, "request_id": str(uuid4())}
    def add(**changes):
        return client.post("/api/wallet/topup", headers=p, json=data | changes)
    assert add(amount=-1000).status_code == 422
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(add) for _ in range(2)]
        assert [r.result().status_code for r in results] == [200, 200]
    assert add(amount=5000).status_code == 400
    assert read()["balance_cents"] == 5_100_000
    body = checkout_payload(client)
    for _ in range(2):
        ticket = client.post("/api/bookings", headers=p, json=body).json()
    assert read()["balance_cents"] == 5_015_000
    for _ in range(2):
        assert client.post(f"/api/bookings/{ticket['id']}/cancel", headers=admin).status_code == 200
    search_db.dispose()
    history = read()
    assert history["balance_cents"] == 5_100_000
    assert [r["kind"] for r in history["items"]] == ["refund", "payment", "topup"]
    assert history["items"][0]["reference"] == ticket["booking_reference"]
    assert read(before=read(limit=1)["next"])["items"] == history["items"][1:]


def test_insufficient(client, search_db, monkeypatch):
    from app.services import wallet
    monkeypatch.setattr(wallet, "INITIAL_CENTS", 100)
    p = login(client, "passenger")
    body = dict(car_id="AK-01", expected_total=1200, checkout_id=str(uuid4()))
    assert client.post("/api/cars", headers=p, json=body).status_code == 402
    assert client.get("/api/cars", headers=p).json()[0]["available"]
    assert not client.get("/api/bookings", headers=p).json()
    assert not client.get("/api/wallet", headers=p).json()["items"]
