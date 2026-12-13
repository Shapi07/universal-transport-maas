from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import init_db
from app.models import RouteStop, StopTime, Trip
from test_search_api import client, search_db


def test_city_patterns_and_seed(client, search_db):
    init_db(search_db)
    routes = client.get("/api/city/routes").json()
    assert [r["number"] for r in routes] == ["8", "15", "22", "24", "46"]
    assert all(r["stops"][0] == r["stops"][-1] for r in routes)
    stops = routes[3]["stops"]
    assert stops.index("Железнодорожный вокзал") < stops.index("Орталык базар")
    with Session(search_db) as db:
        for table, count in [(RouteStop, 262), (Trip, 0), (StopTime, 0)]:
            assert db.scalar(select(func.count()).select_from(table)) == count


def test_city_transfer_and_direction(client):
    def search(a, b, limit=2):
        return client.get("/api/city/plan", params=dict(origin=a, destination=b, max_transfers=limit))
    assert search("ЖК Сункар", "Аэропорт", 0).json()["journey"] is None
    trip = search("ЖК Сункар", "Аэропорт").json()["journey"]
    assert [leg["number"] for leg in trip["legs"]] == ["46", "8"]
    assert trip["estimate_kzt"] == 160
    assert trip["legs"][0]["stops"][-1] == trip["legs"][1]["stops"][0]
    direct = search("Орталык базар", "Железнодорожный вокзал", 0).json()["journey"]
    assert direct["legs"][0]["number"] == "15"
    assert direct["estimate_kzt"] == 80
    assert search("Актобе-2", "Аэропорт").status_code == 422
    assert search("Аэропорт", "Аэропорт").status_code == 422


def test_osm_map_and_transfer(client):
    from app.views.city_map import POINTS, map_data
    from app.services.city import plan

    routes = client.get("/api/city/routes").json()
    assert POINTS.keys() <= {s for r in routes for s in r["stops"]}
    for point in POINTS.values():
        assert 50.22 < point["lat"] < 50.38 and 57.10 < point["lon"] < 57.26
        assert point["osm"].startswith(("node/", "way/"))
    for route in routes:
        markers, links, missing = map_data([route])
        assert links and markers
        assert set(missing) == set(route["stops"]) - POINTS.keys()
    trip = plan(routes, "ЖК Сункар", "Аэропорт", 1)
    markers, links, missing = map_data(trip["legs"])
    changes = [m for m in markers if m["transfer"]]
    assert len(changes) == 1 and changes[0]["name"] == "Автовокзал Сапар"
    assert changes[0]["numbers"] == ["46", "8"]
    assert markers[-1]["name"] == "Аэропорт"
    assert map_data([dict(number="8", stops=["Мечеть", "?", "Аэропорт"])])[1] == []
