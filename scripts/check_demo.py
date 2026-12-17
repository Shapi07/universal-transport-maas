"""Read-only demo checks through the same Next.js host used by passengers."""
import argparse
import json
from urllib.error import URLError
from urllib.request import Request, urlopen


def check(base):
    def fetch(path, body=None):
        request = Request(base.rstrip("/") + path,
                          data=json.dumps(body).encode() if body is not None else None,
                          headers={"Content-Type": "application/json"} if body is not None else {})
        try:
            with urlopen(request, timeout=90) as response:
                return json.load(response) if path != "/" else response.read().decode()
        except (URLError, TimeoutError, ValueError) as exc:
            raise RuntimeError(f"{path}: {exc}") from exc

    if "LezdeZheT" not in fetch("/") or not fetch("/api/stops"):
        raise RuntimeError("Frontend or database-backed stops unavailable")
    routes = fetch("/api/city/routes")
    if not {"46", "8", "51", "51А"} <= {r["number"] for r in routes}:
        raise RuntimeError("Missing demo routes")
    network = fetch("/api/city/map")
    if not network["roads"] or not network["points"]:
        raise RuntimeError("Missing map geometry")
    print(f"OK: frontend, stops, {len(routes)} routes and map")
    trip = fetch("/api/city/journey", {
        "start": "ЖК Сункар", "end": "Аэропорт", "priority": "cheapest"
    })["journey"]
    if not trip or len(trip["legs"]) < 2:
        raise RuntimeError("No transfer for the demo journey")
    rides = [{"number": leg["number"], "start_index": leg["start_index"],
              "end_index": leg["start_index"] + len(leg["stops"]) - 1}
             for leg in trip["legs"]]
    options = fetch("/api/city/timetable", {"rides": rides})["options"]
    if not options:
        raise RuntimeError("No departures for the demo journey")
    print("OK:", " -> ".join(r["number"] for r in rides),
          f"({trip['estimate_kzt']} KZT), {len(options)} departures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:3000")
    try:
        check(parser.parse_args().url)
    except (RuntimeError, KeyError, TypeError, ValueError) as error:
        raise SystemExit(f"Demo check failed: {error}")
