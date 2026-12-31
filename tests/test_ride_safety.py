from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from test_driver import order
from test_rest_foundation import login
from test_search_api import client, search_db


def test_safety_lifecycle(client, search_db):
    p,d = login(client,"passenger"),login(client,"driver")
    ride = order(client,p)["id"]
    link = f"/api/bookings/{ride}/share"
    def view(token):
        return client.post("/api/ride-status", json={"token":token})
    assert client.post(link,headers=d).status_code==403
    assert client.post(link).status_code==401
    vehicle = {"model":"Kia Rio","color":"White","plate":"TEST123"}
    assert client.put("/api/driver/vehicle",headers=p,json=vehicle).status_code==403
    assert client.put("/api/driver/vehicle",headers=d,json=vehicle).is_success
    first=client.post(link,headers=p).json()["token"]
    token=client.post(link,headers=p).json()["token"]
    assert view(first).status_code==404
    assert view(token).json()=={"state":"waiting","position":None}
    def move(state,body=None):
        assert client.post(f"/api/driver/{ride}/{state}",headers=d,json=body).is_success
    move("accepted")
    def board():
        return client.post(f"/api/bookings/{ride}/report", headers=p, json={"reason": "boarded"})
    assert board().status_code == 409
    assert client.put("/api/driver/vehicle",headers=d,json=vehicle).status_code==409
    assert client.get("/api/bookings",headers=p).json()[0]["taxi_tracking"]["vehicle"]==vehicle
    move("location",dict(lon=57.217321,lat=50.2817486,accuracy=8))
    assert view(token).json()["position"] is None
    move("arrived")
    assert board().is_success
    move("riding")
    move("location",dict(lon=57.217321,lat=50.2817486,accuracy=8))
    response=view(token)
    assert response.headers["cache-control"]=="no-store"
    assert response.json()=={"state":"riding","position":[57.217,50.282]}
    move("completed")
    assert board().status_code == 409
    assert view(token).json()=={"state":"completed","position":None}
    assert client.post(link,headers=p).status_code==404
    assert client.delete(link,headers=p).is_success
    assert view(token).status_code==404


def test_safety_expiry_and_cancellation(client,search_db):
    p=login(client,"passenger")
    ride=order(client,p,nanny=True)["id"]
    link=f"/api/bookings/{ride}/share"
    token=client.post(link,headers=p).json()["token"]
    from app.models import RideShare
    with Session(search_db) as db:
        row=db.get(RideShare,ride)
        assert row.digest!=token
        row.expires_at=datetime.utcnow()-timedelta(seconds=1)
        db.commit()
    assert client.post("/api/ride-status",json={"token":token}).status_code==404
    token=client.post(link,headers=p).json()["token"]
    assert client.post(f"/api/bookings/{ride}/cancel",headers=p,json={}).is_success
    assert client.post("/api/ride-status",json={"token":token}).status_code==404
