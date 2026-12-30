from types import SimpleNamespace

import pytest

from app.services import walking_transfers as wt
from app.services.city import PATHS
from app.services.mobility import addresses, edge_seconds, distance


def test_gap_time_uses_road():
    path = PATHS["roads"]["51/36>38"]
    metres = sum(distance(a,b) for a,b in zip(path,path[1:]))
    assert sum(edge_seconds("51", i) for i in range(36,38)) == round(metres/5)+50


def test_local_address_variants():
    expected = addresses("Әбілқайыр Хан 101А")[0]
    for query in ("г. Актобе, пр-т Абилкайыр Хана, д. 101A", "Ақтөбе қ., Әбілқайыр Хан даңғылы 101А"):
        assert addresses(query)[0] == expected


@pytest.mark.parametrize("payload,source", [
    ({"type":"result","result":[{"total_duration":1200,"total_distance":1300}]}, "2GIS"),
    ({"type":"error"}, "OSRM"),
    ({"type":"result","result":[{"total_duration":True,"total_distance":-2}]}, "OSRM"),
    (None, "OSRM"),
])
def test_walking_provider(monkeypatch, payload, source):
    monkeypatch.setenv("DGIS_ROUTING_KEY","test")
    monkeypatch.setenv("WALK_PROVIDER","2gis")
    monkeypatch.delenv("OSRM_OFFLINE", raising=False)
    calls = []
    def post(url, **kw):
        calls.append(kw)
        if payload is None:
            raise wt.requests.Timeout()
        return SimpleNamespace(status_code=200, json=lambda: payload)
    monkeypatch.setattr(wt.requests,"post",post)
    monkeypatch.setattr(wt,"_route_osrm",lambda *_: (600,700))
    walk = wt.WalkingTransfers(heavy_luggage=True)
    args = (SimpleNamespace(destination="Central Market",route_name="A"),
            SimpleNamespace(origin="Aktobe Station",route_name="B",operator_name="demo"))
    result = walk.minimum(*args)
    assert result.source == source
    assert walk.minimum(*args) == result and len(calls)==1
    assert calls[0]["json"]["points"][0]["lon"] == 57.167
    assert calls[0]["json"]["transport"] == "walking"
    assert calls[0]["allow_redirects"] is False
    if source=="2GIS":
        assert result.minutes == 25
    monkeypatch.setenv("OSRM_OFFLINE","1")
    assert wt.WalkingTransfers().minimum(*args).source == "distance estimate"
    assert len(calls)==1

def test_taxi_snaps_to_departable_node(monkeypatch):
    from app.services import driving
    graph = [[57,50,[]], [57.0001,50,[[2,140]]], [57.002,50,[]]]
    monkeypatch.setattr(driving, "network", lambda: (graph,{(22800,20000):[0,1,2]}))
    assert driving.drive([57,50],[57.002,50]) == [graph[1][:2],graph[2][:2]]


def test_uncertain_fix_does_not_claim_arrival():
    from app.services.driver import approach
    assert approach([57,50], [57,50], "accepted", accuracy=120) is None

def test_no_key_no_2gis(monkeypatch):
    monkeypatch.setenv("WALK_PROVIDER", "2gis")
    monkeypatch.delenv("DGIS_ROUTING_KEY", raising=False)
    monkeypatch.setattr(wt.requests, "post", lambda *a, **kw: pytest.fail("unexpected 2GIS request"))
    assert wt._route_2gis((50, 57), (50.1, 57.1)) is None


def test_map_review():
    from scripts.audit_map import audit
    from app.services.city import PATTERNS
    issues = audit()
    assert not any(item["issue"] in {"invalid", "gap", "off_route"} for item in issues)
    assert len(PATTERNS) >= 16
    assert sum(item["issue"] == "missing" for item in issues) <= 29
    assert {item["key"] for item in issues if item["issue"] == "road"} <= {"46/43"}

def test_aktobe_directional_platforms():
    from app.services.city import PLATFORMS, PATHS
    for key in ("51/6", "51/38", "51/39", "51/41", "51/44", "51А/5", "51А/78"):
        assert PLATFORMS[key]["platform"]
    for a, b in (("51А/35", "51А/47"), ("51А/3", "51А/80"), ("51А/5", "51А/78")):
        assert PLATFORMS[a]["pos"] != PLATFORMS[b]["pos"]
    assert PLATFORMS["51/46"]["pos"] == PLATFORMS["51А/80"]["pos"]
    assert PLATFORMS["51/36"]["pos"][0] > 57.305
    assert "51/7" in PATHS["roads"]


def test_smart_address_and_branch_search():
    house = addresses("Әбілқайыр Хан 101А")[0]
    assert addresses("Актобе Абилкайр Хана 101а")[0] == house
    assert addresses("101А Абилкайыр Хана")[0] == house
    assert addresses("Абилкайыр Хана 999999") == []
    assert "Есет Батыр" in addresses("анвра есет 107")[0]["label"]
    assert addresses("анвар 107 есет")[0]["label"].endswith("107 к2")
    assert not addresses("анвар есет 1079")
