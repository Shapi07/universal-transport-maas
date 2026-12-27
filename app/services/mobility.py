"""Aktobe address index, nearby stops and estimated journey ranking."""
import gzip
import json
import re
from functools import lru_cache
from math import ceil, hypot

from app.services.city import DATA, PATHS, PLATFORMS, transfer_walks

# One boarding includes a typical wait. No live timetable is available.
WAIT = 5
UNKNOWN_WALK = 5


def normalized(value):
    value = value.casefold().translate(str.maketrans("әғқңөұүһіё", "агкноуухие"))
    return re.findall(r"[а-яa-z]+|\d+", value)


@lru_cache(maxsize=1)
def address_index():
    data = json.loads(gzip.decompress((DATA / "addresses.json.gz").read_bytes()))
    return [(street, alias, normalized(street + " " + alias), houses)
            for street, (alias, houses) in data.items()]


@lru_cache(maxsize=1)
def place_index():
    data = json.loads((DATA / "places.json").read_bytes())
    return [(label, pos, kind, set(normalized(label.split(" · ")[0] + " " + aliases)))
            for label, (aliases, pos, kind) in data.items()]


def addresses(query):
    houses = house_search(query)
    words = [w for w in normalized(query) if w != "актобе"]
    if not words or len("".join(words)) < 2:
        return houses
    matches = [(len(set(words) - tokens), len(tokens), label, pos, kind)
               for label, pos, kind, tokens in place_index()
               if all(any(t == word if word.isdigit() else t.startswith(word)
                          for t in tokens) for word in words)]
    places = [dict(label=label, pos=pos, kind=kind)
              for _, _, label, pos, kind in sorted(matches)[:15]]
    return (houses[:5] + places + houses[5:])[:30]


def house_search(query):
    query = re.sub(r"пр[-–]т\b", "проспект", query.casefold())
    query = re.sub(r"^(?:г[.]?\s+)?(?:актобе|ақтөбе)(?:\s+қ[.]?)?(?=,|\s)", "", query)
    query = re.sub(r"(?<=\d)\s*([abcekmhoptxy])\b",
                   lambda m: m[1].translate(str.maketrans("abcekmhoptxy", "авсекмнортху")), query)
    words = [w for w in normalized(query) if w not in {"ул", "улица", "дом", "д", "проспект", "актобе"}]
    if not words:
        return []
    found = []
    for street, alias, tokens, houses in address_index():
        rest = []
        for i, word in enumerate(words):
            if not any(word == t if word.isdigit() else t.startswith(word) for t in tokens):
                rest = words[i:]
                break
        if rest and not rest[0].isdigit():
            continue
        for house, pos in houses.items():
            if rest and normalized(house) != rest:
                continue
            label = street if alias == street else f"{street} / {alias}"
            found.append(dict(label=f"{label}, {house}", pos=pos))
            if len(found) == 30:
                return found
    return found


def distance(a, b):
    return hypot((a[0]-b[0])*71100, (a[1]-b[1])*111200)


def nearby(point, routes):
    stops = {}
    for route in routes:
        for i, name in enumerate(route["stops"]):
            p = PLATFORMS.get(f"{route['number']}/{i}")
            if not p or p["name"] != name:
                continue
            meters = round(distance(point, p["pos"]))
            if meters <= 2000 and (name not in stops or meters < stops[name]["meters"]):
                stops[name] = dict(name=name, meters=meters, estimate=p.get("estimate", False))
    return sorted(stops.values(), key=lambda x: x["meters"])[:5]


def _gap_times():
    # An indexed bridge spans stops without coordinates. Preserve total driving
    # time and split it evenly until the individual platforms are surveyed.
    times = {}
    for key, path in PATHS["roads"].items():
        if ">" not in key:
            continue
        number, span = key.split("/")
        start, end = map(int, span.split(">"))
        seconds = round(sum(distance(a, b) for a, b in zip(path, path[1:])) / 5)
        base, extra = divmod(seconds, end - start)
        for i in range(start, end):
            times[number, i] = base + (i - start < extra) + 25
    return times


GAP_TIMES = _gap_times()


def edge_seconds(number, i):
    if (number, i) in GAP_TIMES:
        return GAP_TIMES[number, i]
    path = PATHS["roads"].get(f"{number}/{i}")
    meters = sum(distance(a, b) for a, b in zip(path, path[1:])) if path else 500
    return round(meters / 5) + 25  # 18 km/h plus dwell


def access(point, number, i):
    if point is None:
        return 0
    p = PLATFORMS.get(f"{number}/{i}")
    if not p:
        return None
    direct = distance(point, p["pos"])
    return ceil(1.3 * direct) if direct <= 2000 else None


def ranked_plan(routes, starts, ends, limit, priority, origin=None, destination=None):
    # Keep the best prefix per directional arrival, not just per stop name.
    def score(state):
        fare, seconds, walking, count, _ = state
        if priority == "fastest":
            return seconds, fare, walking, count
        if priority == "cheapest":
            return fare, seconds, walking, count
        return count, walking, seconds, fare

    times = {r["number"]: [edge_seconds(r["number"], i) for i in range(len(r["stops"])-1)]
             for r in routes}
    frontier = {name: [(0, 0, 0, 0, [])] for name in starts}
    winner = None
    for depth in range(limit + 1):
        arrivals = {}
        for r in routes:
            number, stops = r["number"], r["stops"]
            for i, start in enumerate(stops[:-1]):
                if start not in frontier:
                    continue
                boarding = None
                for fare, seconds, walking, count, legs in frontier[start]:
                    if legs:
                        prev = legs[-1]
                        key = f"{prev[0]}/{prev[2]}>{number}/{i}"
                        transfer = PATHS["walks"].get(key)
                        minutes = ceil(transfer["meters"]/75) if transfer else UNKNOWN_WALK
                    else:
                        meters = access(origin, number, i)
                        if meters is None:
                            continue
                        minutes = ceil(meters/75)
                    candidate = (fare + r["estimate_kzt"], seconds + 60*(WAIT + minutes),
                                 walking + minutes, count+1, legs)
                    if boarding is None or score(candidate) < score(boarding):
                        boarding = candidate
                if not boarding:
                    continue
                fare, seconds, walking, count, legs = boarding
                for j in range(i+1, len(stops)):
                    if stops[j] == start:
                        break
                    seconds += times[number][j-1]
                    state = (fare, seconds, walking, count, legs + [(number, i, j)])
                    key = (number, j)
                    if key in arrivals and score(arrivals[key]) <= score(state):
                        continue
                    arrivals[key] = state
                    if stops[j] in ends:
                        meters = access(destination, number, j)
                        if meters is None:
                            continue
                        minutes = ceil(meters/75)
                        final = (fare, seconds+minutes*60, walking+minutes, count, state[-1])
                        if winner is None or score(final) < score(winner):
                            winner = final
        if winner and priority == "comfortable":
            break
        frontier = {}
        by_number = {r["number"]: r for r in routes}
        for (number, j), state in arrivals.items():
            frontier.setdefault(by_number[number]["stops"][j], []).append(state)
    if not winner:
        return None
    legs = [dict(number=n, start_index=i, stops=by_number[n]["stops"][i:j+1],
                 estimate_kzt=by_number[n]["estimate_kzt"]) for n, i, j in winner[-1]]
    return describe(dict(legs=legs, walks=transfer_walks(legs), estimate_kzt=winner[0]), origin, destination)


def describe(trip, origin=None, destination=None):
    if not trip:
        return None
    legs = trip["legs"]
    first, last = legs[0], legs[-1]
    approach = access(origin, first["number"], first["start_index"])
    exit_walk = access(destination, last["number"], last["start_index"]+len(last["stops"])-1)
    seconds = 0
    for leg in legs:
        duration = sum(edge_seconds(leg["number"], leg["start_index"] + i)
                       for i in range(len(leg["stops"])-1))
        leg["minutes"] = ceil(duration/60)
        seconds += duration
    walk = ceil(approach/75) + ceil(exit_walk/75) + sum(
        UNKNOWN_WALK if w["minutes"] is None else w["minutes"] for w in trip["walks"])
    wait = WAIT * len(legs)
    return dict(trip, minutes=ceil(seconds/60)+walk+wait, ride_minutes=ceil(seconds/60),
                walk_minutes=walk, wait_minutes=wait, approach_m=approach, exit_m=exit_walk)
