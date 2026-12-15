from uuid import uuid4

from app.database import init_db
from test_rest_foundation import login, checkout_payload
from test_search_api import client, search_db


def test_restart_and_favorites(client, search_db):
    user = {"name":"Test", "email":f"{uuid4()}@example.test", "password":"Demo1!"+str(uuid4())}
    assert client.post("/api/auth/register",json=user).status_code == 201
    def sign_in():
        data = client.post("/api/auth/login",json={k:user[k] for k in ("email","password")}).json()
        return {"Authorization":"Bearer "+data["token"]}
    h = sign_in()
    url = "/api/favorites"
    home = {"name":"Дом", "pos":[57.2,50.3]}
    assert client.put(url+"/home",headers=h,json=home).status_code == 200
    assert client.put(url+"/work",headers=h,json={"name":"Аэропорт"}).status_code == 200
    assert client.put(url+"/work",headers=h,json={"name":"X","pos":[0,0]}).status_code == 422
    assert client.get(url).status_code == 401
    assert client.get(url,headers=login(client,"admin")).status_code == 403
    assert client.get(url,headers=login(client,"passenger")).status_code == 403
    ticket = client.post("/api/bookings",headers=h,json=checkout_payload(client)).json()
    search_db.dispose()
    init_db(search_db)
    h = sign_in()
    assert client.get(url,headers=h).json() == {"home":home, "work":{"name":"Аэропорт"}}
    assert client.get("/api/bookings",headers=h).json()[0]["qr_code_payload"] == ticket["qr_code_payload"]
    assert client.delete(url+"/home",headers=h).status_code == 200
    assert list(client.get(url,headers=h).json()) == ["work"]


def test_postgres_url():
    from app.database import build_engine
    db = build_engine("postgres://test:dummy@example.invalid/db?channel_binding=require")
    assert db.url.drivername == "postgresql+psycopg"
    assert db.url.query["sslmode"] == "require"
    assert db.url.query["channel_binding"] == "require"
    assert "dummy" not in repr(db)
    db.dispose()
