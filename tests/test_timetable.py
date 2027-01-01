from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CityRide, StopTime, Trip
from app.services.booking import _seat_counts
from app.services.timetable import SERVICE, departures
from app.timeutils import AKTOBE_TZ, local_time
from test_rest_foundation import login
from test_search_api import client, search_db


def preview(client):
    trip = client.post("/api/city/journey", json=dict(start="ЖК Сункар", end="Пятак",
                       priority="cheapest")).json()["journey"]
    rides = [dict(number=l["number"], start_index=l["start_index"],
                  end_index=l["start_index"]+len(l["stops"])-1) for l in trip["legs"]]
    response = client.post("/api/city/timetable", json=dict(rides=rides))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["estimated"] and len(data["options"]) == 3
    assert set(data["rules"]) == set(SERVICE)
    first = data["options"][0]
    a, b = first["legs"]
    assert len(a["times"]) == len(trip["legs"][0]["stops"])
    assert datetime.fromisoformat(b["times"][0]) - datetime.fromisoformat(a["times"][-1]) >= timedelta(minutes=10)
    assert a["times"][0] > local_time(datetime.utcnow())
    return dict(rides=rides, departures=[leg["run"] for leg in first["legs"]],
                expected_total=first["total"], checkout_id=str(uuid4()))


def test_service_windows_and_positions(client):
    today = datetime.now(AKTOBE_TZ).date()
    for n in SERVICE:
        board = client.get("/api/city/arrivals", params={"number": n}).json()
        assert board["estimated"] and board["timezone"] == "Asia/Aqtobe"
        for row in board["stops"]:
            assert len(row["times"]) == 3 and row["times"] == sorted(set(row["times"]))
        runs = departures(n, today)
        assert local_time(runs[0], "%H:%M") == "06:30"
        assert local_time(runs[-1], "%H:%M") == SERVICE[n][0]
    assert client.post("/api/city/timetable", json={"rides":[dict(number="8", start_index=1, end_index=999)]}).status_code == 400


def test_city_pass(client, search_db):
    passenger, operator = login(client, "passenger"), login(client, "operator")
    body = preview(client)
    url = "/api/city/bookings"
    assert client.post(url, headers=operator, json=body).status_code == 403
    assert client.post(url, headers=passenger, json=dict(body, expected_total=1)).status_code == 400
    with Session(search_db) as db:
        assert not db.scalar(select(func.count()).select_from(Trip))
    result = client.post(url, headers=passenger, json=body)
    assert result.status_code == 201, result.text
    ticket = result.json()
    assert ticket["receipt"]["paid_cents"] == 16000
    assert client.post(url, headers=passenger, json=body).json()["id"] == ticket["id"]
    assert len(ticket["legs"]) == 2
    qr = {"payload": ticket["qr_code_payload"]}
    for leg in ticket["legs"]:
        verify = f"/api/segments/{leg['route_segment']['id']}/validate"
        assert client.post(verify, headers=operator, json=qr).json()["valid"]
    with Session(search_db) as db:
        assert db.scalar(select(func.count()).select_from(Trip)) == 2
        assert db.scalar(select(func.count()).select_from(StopTime)) == 107
    smaller = dict(body, rides=[dict(body["rides"][0], start_index=1)],
                   departures=body["departures"][:1], expected_total=80, checkout_id=str(uuid4()))
    assert client.post(url, headers=passenger, json=smaller).status_code == 201
    with Session(search_db) as db:
        counts = _seat_counts(db, set(db.scalars(select(CityRide.segment_id))))
        assert sorted(counts.values()) == [1, 2, 2]
    pickup = datetime.fromisoformat(ticket["legs"][0]["scheduled_pickup_time"]).replace(tzinfo=None)
    hours = (pickup - datetime.utcnow()).total_seconds()/3600
    refund = 16000 if hours >= 24 else 8000 if hours >= 2 else 0
    assert client.post(f"/api/bookings/{ticket['id']}/cancel", headers=passenger).json()["refund_cents"] == refund
    for leg in ticket["legs"]:
        verify = f"/api/segments/{leg['route_segment_id']}/validate"
        assert not client.post(verify, headers=operator, json=qr).json()["valid"]


def test_all_city_lines_issue_valid_passes(client):
    passenger, operator = login(client, "passenger"), login(client, "operator")
    routes = client.get("/api/city/routes").json()
    assert len(routes) == 16 and {r["number"] for r in routes} == set(SERVICE)
    for route in routes:
        number = route["number"]
        end = {"51":54,"51А":41}.get(number,1)
        rides = [dict(number=number, start_index=1 if number=='51' else 0, end_index=end)]
        options = client.post("/api/city/timetable", json={"rides": rides}).json()["options"]
        assert len(options) == 3
        body = dict(rides=rides, departures=[options[0]["legs"][0]["run"]],
                    expected_total=options[0]["total"], checkout_id=str(uuid4()))
        result = client.post("/api/city/bookings", headers=passenger, json=body)
        assert result.status_code == 201, (number, result.text)
        ticket = result.json()
        leg = ticket["legs"][0]["route_segment"]
        assert leg["destination"] == route["stops"][end]
        qr = {"payload": ticket["qr_code_payload"]}
        verify = f"/api/segments/{leg['id']}/validate"
        assert client.post(verify, headers=operator, json=qr).json()["valid"]
        assert client.post(f"/api/bookings/{ticket['id']}/cancel", headers=passenger).status_code == 200
        assert not client.post(verify, headers=operator, json=qr).json()["valid"]


def test_user_supplied_directions(client):
    for n,a,b in [("51","Областная больница","Кызылжарская средняя школа"),
                  ("51А","4-микрорайон","Кирпичный завод"),
                  ("51А","Кирпичный завод","4-микрорайон")]:
        result=client.post("/api/city/journey",json=dict(start=a,end=b,max_transfers=0))
        leg,=result.json()["journey"]["legs"]
        assert leg["number"]==n and leg["stops"][0]==a and leg["stops"][-1]==b
    reverse=client.post("/api/city/journey",json=dict(start="Кызылжарская средняя школа",
        end="Областная больница",max_transfers=0))
    assert reverse.json()["journey"] is None


def test_long_walk_limit(client):
    rides = [dict(number="46", start_index=0, end_index=2)]
    for minutes, status in [(55, 200), (56, 422)]:
        response = client.post("/api/city/timetable", json=dict(
            rides=rides, approach_minutes=minutes, exit_minutes=minutes))
        assert response.status_code == status, response.text


def test_comfort_and_backup(client):
    data = preview(client)
    body = {"rides": data["rides"], "extra_transfer_minutes": 5}
    options = client.post("/api/city/timetable", json=body).json()["options"]
    for option in options:
        first, second = option["legs"]
        change, = option["transfers"]
        gap = datetime.fromisoformat(second["times"][0]) - datetime.fromisoformat(first["times"][-1])
        assert gap.total_seconds() / 60 == change["gap_minutes"]
        assert change["gap_minutes"] >= change["required_minutes"] >= 15
        if change["next_departure"]:
            assert change["next_departure"] > second["times"][0]
    selected = options[0]
    purchase = dict(body, departures=[leg["run"] for leg in selected["legs"]],
                    checkout_id=str(uuid4()), expected_total=selected["total"])
    result = client.post("/api/city/bookings", headers=login(client, "passenger"), json=purchase)
    assert result.status_code == 201, result.text
    assert len(result.json()["legs"]) == 2 and result.json()["qr_code_payload"]
    body["extra_transfer_minutes"] = -1
    assert client.post("/api/city/timetable", json=body).status_code == 422


def test_last_service_and_next_day():
    from app.services.timetable import arrivals
    today = datetime.now(AKTOBE_TZ).date()
    last = departures("51", today)[-1]
    route = {"number": "51", "stops": ["A", "B"]}
    board = arrivals(route, last - timedelta(seconds=30))["stops"][0]
    assert board["last_runs"] == [local_time(last)]
    assert board["times"][1] == local_time(departures("51", today + timedelta(days=1))[0])
    assert local_time(last) not in arrivals(route, last)["stops"][0]["times"]
