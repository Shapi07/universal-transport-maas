"""Directional city patterns. Named stops represent hubs, not individual platforms."""
import json
from math import ceil
from pathlib import Path

from sqlalchemy import delete, select, update

from app.models import Fare, Route, RouteStop, Stop, Trip

FARE_SOURCE = "https://bizmedia.kz/2026-10-05-do-150-tenge-mozhet-podorozhat-proezd-v-obshhestvennom-transporte-astany/"


def seed_city(db):
    patterns = PATTERNS
    stops = {s.name: s for s in db.scalars(select(Stop))}
    for number, pattern in patterns.items():
        current = db.get(Route, number)
        upgrade = number == "51" and current and current.source == "https://busti.me/aktobe/bus-51/"
        if current and not upgrade:
            continue
        names = pattern["stops"]
        if len(names) < 3 or (not pattern.get("one_way") and names[0] != names[-1]):
            raise ValueError(f"Incomplete pattern {number}")
        if upgrade:
            # Preserve existing booked rides and stop times, isolating their old run IDs.
            db.execute(update(Trip).where(Trip.number == number, Trip.source.like("estimate:51:%"))
                       .values(source="legacy:" + Trip.source))
            db.execute(delete(RouteStop).where(RouteStop.number == number))
            current.source = pattern["source"]
            current.checked = pattern["checked"]
        else:
            db.add(Route(number=number, source=pattern["source"], checked=pattern.get("checked", "2026-12-13")))
        for name in names:
            if name not in stops:
                stops[name] = Stop(name=name)
                db.add(stops[name])
        db.flush()
        if not current:
            db.add(Fare(number=number, estimate_kzt=80, source=FARE_SOURCE))
        db.add_all(RouteStop(number=number, position=i, stop_id=stops[name].id)
                   for i, name in enumerate(names))


def network(db):
    routes = {r.number: dict(number=r.number, source=r.source, checked=r.checked,
                             estimate_kzt=f.estimate_kzt, fare_source=f.source, stops=[])
              for r, f in db.execute(select(Route, Fare).join(Fare))}
    rows = select(RouteStop.number, Stop.name).join(Stop).order_by(RouteStop.number, RouteStop.position)
    for number, name in db.execute(rows):
        routes[number]["stops"].append(name)
    return sorted(routes.values(),
                  key=lambda r: (int(r["number"].rstrip("аАaA")), r["number"]))


DATA = Path(__file__).parents[1]
PATTERNS = json.loads((DATA / "aktobe.json").read_bytes())
PATHS = json.loads((DATA / "city_paths.json").read_bytes())
PLATFORMS = json.loads((DATA / "city_points.json").read_bytes())


def transfer_walks(legs):
    result = []
    for before, after in zip(legs, legs[1:]):
        end = before["start_index"] + len(before["stops"]) - 1
        key = f"{before['number']}/{end}>{after['number']}/{after['start_index']}"
        walk = PATHS["walks"].get(key)
        meters = walk["meters"] if walk else None
        result.append(dict(stop=after["stops"][0], meters=meters,
                           minutes=ceil(meters / 75) if meters is not None else None,
                           path=walk["path"] if walk else []))
    return result


def plan(routes, origin, destination, max_transfers):
    # One ride ends at the listed terminus. Never assume through-service there.
    def rides(start):
        for route in routes:
            stops = route["stops"]
            for i, name in enumerate(stops[:-1]):
                if name != start:
                    continue
                for j in range(i + 1, len(stops)):
                    if stops[j] == start:
                        break
                    yield dict(number=route["number"], stops=stops[i:j+1], start_index=i,
                               estimate_kzt=route["estimate_kzt"])

    frontier = {origin: []}
    seen = {origin}
    for _ in range(max_transfers + 1):
        following = {}
        for start, path in frontier.items():
            for leg in rides(start):
                end = leg["stops"][-1]
                if end in seen:
                    continue
                candidate = path + [leg]
                if end not in following or sum(len(x["stops"]) for x in candidate) < sum(
                        len(x["stops"]) for x in following[end]):
                    following[end] = candidate
        if destination in following:
            legs = following[destination]
            return dict(legs=legs, walks=transfer_walks(legs), estimate_kzt=sum(x["estimate_kzt"] for x in legs))
        seen.update(following)
        frontier = following
    return None
