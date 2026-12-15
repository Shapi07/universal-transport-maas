from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import init_db
from app.models import RouteStop, StopTime, Trip
from test_search_api import client, search_db


def test_city_patterns_and_seed(client, search_db):
    init_db(search_db)
    routes = client.get("/api/city/routes").json()
    assert [r["number"] for r in routes] == ["7","8","14","15","16","20","22","24","27","28","40","45","46","48","51","51А"]
    assert all(r["stops"][0] == r["stops"][-1] for r in routes if r["number"] != "51")
    stops = next(r["stops"] for r in routes if r["number"] == "24")
    assert stops.index("Железнодорожный вокзал") < stops.index("Орталык базар")
    with Session(search_db) as db:
        for table, count in [(RouteStop, sum(len(r["stops"]) for r in routes)), (Trip, 0), (StopTime, 0)]:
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
    assert direct["legs"][0]["number"] == "7"
    assert direct["legs"][0]["stops"] == ["Орталык базар", "Казахстан", "Байганина", "Железнодорожный вокзал"]
    assert direct["estimate_kzt"] == 80
    assert search("Актобе-2", "Аэропорт").status_code == 422
    assert search("Аэропорт", "Аэропорт").status_code == 422


def test_osm_map_and_transfer(client):
    from app.views.city_map import POINTS, PLATFORMS, map_data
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
        assert set(missing) == {
            name for i, name in enumerate(route["stops"])
            if f"{route['number']}/{i}" not in PLATFORMS
        }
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
        assert 57.02 < lon < 57.42 and 50.18 < lat < 50.38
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


def test_priorities_and_timing(client):
    def choose(priority):
        response = client.post("/api/city/journey", json=dict(
            start="ЖК Сункар", end="Пятак", priority=priority))
        assert response.status_code == 200
        trip = response.json()["journey"]
        assert trip["minutes"] == sum(trip[k] for k in ("ride_minutes", "walk_minutes", "wait_minutes"))
        assert trip["wait_minutes"] == 5*len(trip["legs"])
        return trip

    fast, cheap, easy = map(choose, ["fastest", "cheapest", "comfortable"])
    assert fast["minutes"] < cheap["minutes"] < easy["minutes"]
    assert cheap["estimate_kzt"] < fast["estimate_kzt"]
    assert len(easy["legs"]) == len(cheap["legs"]) == 2
    assert easy["walk_minutes"] < cheap["walk_minutes"]
    assert client.post("/api/city/journey", json=dict(start="ЖК Сункар", end="Пятак",
                       max_transfers=0)).json()["journey"] is None


def test_addresses_and_nearby(client):
    from app.services.mobility import addresses

    a = addresses("Абилкайыр Хана 10")[0]["pos"]
    assert a == addresses("Әбілқайыр Хан 10")[0]["pos"]
    assert not addresses("missingstreet 111")
    b = addresses("Әбілқайыр Хан 101А")[0]["pos"]
    data = client.post("/api/city/journey", json=dict(origin=a, destination=b)).json()
    for side in ("starts", "ends"):
        distances = [x["meters"] for x in data[side]]
        assert 0 < len(distances) <= 5
        assert sorted(distances) == distances and max(distances) <= 2000
    assert data["journey"]["approach_m"] and data["journey"]["exit_m"]
    for origin in ([0, 0], [50.3, 57.1], [57.2]):
        assert client.post("/api/city/journey", json=dict(origin=origin, end="Пятак")).status_code == 422
    assert client.post("/api/city/journey", json=dict(origin=[57.34, 50.39], end="Пятак")).json()["starts"] == []


def test_corrected_lines_and_upgrade(client, search_db):
    from app.models import Route, Trip
    with Session(search_db) as db:
        old = db.get(Route,"51")
        old.source = "https://busti.me/aktobe/bus-51/"
        db.add(Trip(number="51", source="estimate:51:2026-12-15T01:30:00"))
        db.commit()
    init_db(search_db)
    init_db(search_db)
    with Session(search_db) as db:
        assert db.scalar(select(Trip.source)).startswith("legacy:")
    routes = {r["number"]:r for r in client.get("/api/city/routes").json()}
    assert len(routes)==16
    direct, loop = routes["51"]["stops"], routes["51А"]["stops"]
    assert len(direct)==55 and len(loop)==84
    assert direct[0]=="Областная больница" and direct[-1]=="Кызылжарская средняя школа"
    assert loop[0]==loop[-1]=="4-микрорайон"
    assert loop.count("Керуен сити")==2
    assert direct[3]!=loop[45] and direct[28]!=loop[24]
    for n in ("51А","51а","51a","51A"):
        board=client.get("/api/city/arrivals",params={"number":n}).json()
        assert len(board["stops"])==84

def test_sady_platform_toward_brick_factory():
    from app.services.city import PLATFORMS
    assert PLATFORMS["51А/53"]["pos"] == [57.233993, 50.3088896]
    assert PLATFORMS["51А/29"]["pos"] == [57.234022, 50.308954]

def test_organization_results(client):
    def search(q):
        return client.post("/api/city/addresses", json={"q":q}).json()
    stores = search("Анвар")
    assert len(stores) >= 2 and stores[0]["label"].startswith("Анвар")
    assert stores[0]["kind"] == "shop"
    assert len({s["label"] for s in stores}) == len(stores)
    assert all(57.02 <= s["pos"][0] <= 57.42 and 50.18 <= s["pos"][1] <= 50.38 for s in stores)
    assert search("универ Жубанов")
    assert search("улица Абилкайыр Хана 10")[0]["pos"] == search("Әбілқайыр Хан 10")[0]["pos"]
