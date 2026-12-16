from test_search_api import client, search_db
from test_rest_foundation import login
from test_driver import order


def test_rating_ownership_and_history(client, search_db):
    p, d = login(client, "passenger"), login(client, "driver")
    credentials = dict(email="review@example.test", password="another-test-password")
    client.post("/api/auth/register", json=dict(credentials, name="Other"))
    other = {"Authorization": "Bearer " + client.post("/api/auth/login", json=credentials).json()["token"]}

    def board():
        return client.get("/api/driver", headers=d).json()

    def trips():
        return client.get("/api/bookings", headers=p).json()

    def review(item, headers=p, **changes):
        payload = dict(stars=5, comment="  Отличная поездка  ")
        return client.post(f"/api/bookings/{item['id']}/review", headers=headers, json=payload | changes)

    for i, stars in enumerate([5, 4]):
        item = order(client, p)
        assert review(item).status_code == 409
        for state in ("accepted", "arrived", "riding", "completed"):
            assert client.post(f"/api/driver/{item['id']}/{state}", headers=d).is_success
            if state == "accepted":
                rating = trips()[0]["driver_rating"]
                assert rating == dict(count=i, average=5 if i else None)
            if state == "riding":
                assert review(item).status_code == 409
        assert review(item, other).status_code == 404
        assert review(item, d).status_code == 403
        for invalid in [dict(stars=0), dict(stars=6), dict(stars=True), dict(comment="x"*501), dict(driver_id=123)]:
            assert review(item, **invalid).status_code == 422
        assert review(item, stars=stars).status_code == 201
        assert review(item, stars=1).status_code == 409
        assert trips()[0]["review"] == dict(stars=stars, comment="Отличная поездка")

    search_db.dispose()
    data = board()
    assert data["rating"] == dict(count=2, average=4.5)
    assert [r["stars"] for r in data["reviews"]] == [4, 5]
    assert set(data["reviews"][0]) == {"stars", "comment", "date"}
    admin = login(client, "admin")
    assert client.get("/api/bookings", headers=admin).json()[0]["review"] is None
    cancelled = order(client, p)
    assert client.post(f"/api/bookings/{cancelled['id']}/cancel",headers=p).is_success
    assert review(cancelled).status_code == 409
