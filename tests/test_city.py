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
    import json
    from pathlib import Path
    original = json.loads((Path(__file__).parents[1] / "app/aktobe_osm.json").read_bytes())
    assert original.keys() <= POINTS <= {s for r in routes for s in r["stops"]}
    for point in original.values():
        assert 50.22 < point["lat"] < 50.38 and 57.10 < point["lon"] < 57.26
        assert point["osm"].startswith(("node/", "way/"))
    for route in routes:
        markers, links, missing = map_data([route])
        assert links and markers
        assert set(missing) == set(route["stops"]) - POINTS
    trip = plan(routes, "ЖК Сункар", "Аэропорт", 1)
    markers, links, missing = map_data(trip["legs"])
    changes = [m for m in markers if m["transfer"]]
    assert len(changes) == 1 and changes[0]["name"] == "Автовокзал Сапар"
    assert changes[0]["numbers"] == ["46", "8"]
    assert markers[-1]["name"] == "Аэропорт"
    assert map_data([dict(number="8", stops=["Мечеть", "?", "Аэропорт"])])[1] == []

def test_directional_road_and_walk_data(client):
    from app.services.city import PATHS, PLATFORMS, transfer_walks
    from app.views.city_map import map_data

    routes = client.get("/api/city/routes").json()
    for key, point in PLATFORMS.items():
        number, index = key.split("/")
        route = next(r for r in routes if r["number"] == number)
        assert route["stops"][int(index)] == point["name"]
        assert point["source"].startswith("https://")
        lon, lat = point["pos"]
        assert 57.1 < lon < 57.26 and 50.22 < lat < 50.38
    assert len(PATHS["roads"]) >= 250
    for route in routes:
        assert any(len(link["path"]) > 2 for link in map_data([route])[1])
    legs = [dict(number="46", start_index=16, stops=["Керуен сити", "Автовокзал Сапар"]),
            dict(number="8", start_index=47, stops=["Автовокзал Сапар", "Шыгыс"])]
    walk, = transfer_walks(legs)
    assert walk["meters"] > 100 and walk["minutes"] >= 2 and len(walk["path"]) > 2
    legs[1]["start_index"] = 16
    assert transfer_walks(legs)[0]["meters"] == 0
    legs[1]["start_index"] = 999
    assert transfer_walks(legs)[0]["meters"] is None
