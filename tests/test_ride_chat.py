from uuid import uuid4

from sqlalchemy.orm import Session

from app.config import UserRole
from app.database import DEMO_PASSWORD
from app.services.auth import _create_account
from test_driver import order
from test_rest_foundation import login
from test_search_api import client, search_db


def test_chat_access_and_cancel(client, search_db):
    p, d = login(client, "passenger"), login(client, "driver")
    with Session(search_db) as db:
        _create_account(db, "Other", "other@demo.lezdezhet.test", DEMO_PASSWORD, UserRole.PASSENGER)
        _create_account(db, "Other", "otherdriver@demo.lezdezhet.test", DEMO_PASSWORD, UserRole.DRIVER)
    ride = order(client, p)["id"]
    url = f"/api/bookings/{ride}/chat"
    data = {"text": "Привет", "nonce": str(uuid4())}
    assert client.get(url).status_code == 401
    assert client.post(url, headers=p, json=data).status_code == 404
    assert client.post(f"/api/driver/{ride}/accepted", headers=d).is_success
    for role in ("other", "otherdriver", "admin"):
        h = login(client, role)
        assert client.get(url, headers=h).status_code in (403,404)
        assert client.post(url, headers=h, json=data).status_code in (403,404)
        assert client.post(url+"/read", headers=h, json={"through":1}).status_code in (403,404)
    assert client.post(url, headers=p, json=data).is_success
    assert client.post(f"/api/bookings/{ride}/cancel", headers=p, json={}).is_success
    assert client.get(url, headers=d).status_code == 404
    from app.models import RideMessage
    with Session(search_db) as db:
        assert not db.query(RideMessage).count()


def test_chat_delivery_read_and_close(client, search_db):
    p, d = login(client, "passenger"), login(client, "driver")
    ride = order(client, p)["id"]
    url = f"/api/bookings/{ride}/chat"
    def advance(state):
        assert client.post(f"/api/driver/{ride}/{state}", headers=d).is_success
    advance("accepted")
    def messages(actor):
        r = client.get(url, headers=actor)
        assert r.headers["cache-control"] == "no-store"
        return r.json()
    for bad in ("  ", "a"*501, "a\x00b"):
        assert client.post(url, headers=p, json={"text":bad,"nonce":str(uuid4())}).status_code == 422
    data = {"text":"  Қазір шығамын 👋  ", "nonce":str(uuid4())}
    for _ in range(2):
        assert client.post(url, headers=p, json=data).is_success
    row, = messages(d)
    assert row["text"] == data["text"].strip() and not row["mine"] and not row["read"]
    inbox = client.get("/api/notifications",headers=d).json()["items"]
    assert [n["detail"] for n in inbox if n["kind"]=="chat"] == [""]
    assert client.post(url+"/read",headers=p,json={"through":row["id"]}).is_success
    assert not messages(p)[0]["read"]
    assert client.post(url+"/read",headers=d,json={"through":row["id"]}).is_success
    assert messages(p)[0]["read"]
    advance("arrived")
    assert client.post(url,headers=d,json={"text":"I'm here","nonce":str(uuid4())}).is_success
    advance("riding")
    assert [m["mine"] for m in messages(p)] == [True,False]
    advance("completed")
    assert client.get(url,headers=p).status_code==404
    assert client.post(url,headers=d,json=data).status_code==404
    from app.models import RideMessage
    with Session(search_db) as db:
        assert not db.query(RideMessage).count()


def test_nanny_chat_and_receipt_boundary(client, search_db):
    p,d,a = [login(client,role) for role in ("passenger","driver","admin")]
    uid = client.get("/api/auth/me", headers=d).json()["id"]
    assert client.put(f"/api/admin/accounts/{uid}/nanny",headers=a,json={"approved":True}).is_success
    ride = order(client,p,nanny=True)["id"]
    assert client.post(f"/api/driver/{ride}/accepted",headers=d).is_success
    url = f"/api/bookings/{ride}/chat"
    ids = []
    for text in ("Жду", "Я у входа"):
        ids.append(client.post(url,headers=d,json={"text":text,"nonce":str(uuid4())}).json()["id"])
    assert client.post(url+"/read",headers=p,json={"through":ids[0]}).is_success
    assert [r["read"] for r in client.get(url,headers=d).json()] == [True,False]
    assert any(n["kind"]=="chat" and not n["read"] for n in client.get("/api/notifications",headers=p).json()["items"])
    assert client.post(url+"/read",headers=p,json={"through":ids[1]}).is_success
    assert not any(n["kind"]=="chat" and not n["read"] for n in client.get("/api/notifications",headers=p).json()["items"])
