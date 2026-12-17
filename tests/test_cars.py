from uuid import uuid4
from test_rest_foundation import login
from test_search_api import client, search_db


def test_car_key(client, search_db):
    p, admin = login(client, "passenger"), login(client, "admin")
    def fleet():
        return client.get("/api/cars", headers=p).json()
    cars = fleet()
    assert len(cars) == len({c["id"] for c in cars}) == 15
    assert len({tuple(c["pos"]) for c in cars}) == 15
    assert all(57 < c["pos"][0] < 57.4 and 50.2 < c["pos"][1] < 50.4 and c["seats"] >= 4 for c in cars)
    car = cars[0]
    payload = dict(car_id=car["id"], expected_total=car["price"], checkout_id=str(uuid4()))
    def rent(**changes):
        return client.post("/api/cars", headers=p, json=payload | changes)
    assert rent(expected_total=0).status_code == 400
    ticket = rent().json()
    assert ticket["car"]["state"] == "reserved"
    assert rent().json()["id"] == ticket["id"]
    assert rent(checkout_id=str(uuid4())).status_code == 409
    assert not fleet()[0]["available"]
    url = f"/api/cars/{ticket['id']}/"
    def act(action, headers=p, key=ticket["qr_code_payload"]):
        return client.post(url+action, headers=headers, json={"key":key})
    assert act("unlock", admin).status_code == 403
    assert act("unlock", key="wrong").status_code == 403
    assert act("unlock").json()["car"]["state"] == "unlocked"
    assert client.post(f"/api/bookings/{ticket['id']}/cancel",headers=p).status_code == 400
    assert act("lock").json()["car"]["state"] == "locked"
    assert act("finish").json()["status"] == "completed"
    assert act("unlock").status_code == 400
    assert fleet()[0]["available"]
    other = rent(checkout_id=str(uuid4())).json()
    assert client.post(f"/api/bookings/{other['id']}/cancel",headers=p).json()["refund_cents"] == car["price"]*100
    assert fleet()[0]["available"]
    ledger = client.get("/api/wallet", headers=p).json()
    assert [item["amount_cents"] for item in ledger["items"]] == [120000, -120000, -120000]
    assert client.post(f"/api/cars/{other['id']}/unlock", headers=p,
                       json={"key":other["qr_code_payload"]}).status_code == 400



def test_expired_key(client, search_db):
    from datetime import datetime, timedelta
    from app.models import CarRental
    from sqlalchemy.orm import Session
    p = login(client, "passenger")
    car = client.get("/api/cars", headers=p).json()[0]
    def buy():
        return client.post("/api/cars", headers=p, json=dict(car_id=car["id"],
            expected_total=car["price"], checkout_id=str(uuid4())))
    ticket = buy().json()
    with Session(search_db) as db:
        db.query(CarRental).one().expires_at = datetime.utcnow() - timedelta(minutes=1)
        db.commit()
    assert client.get("/api/bookings",headers=p).json()[0]["car"]["state"] == "expired"
    assert buy().status_code == 201
    assert client.post(f"/api/cars/{ticket['id']}/unlock",headers=p,
                       json={"key":ticket["qr_code_payload"]}).status_code == 400
