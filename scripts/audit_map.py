"""Offline review queue for Aktobe platforms and connecting roads."""
import json

from app.services.city import PATTERNS, PLATFORMS, PATHS


def audit():
    issues = []
    for number, pattern in PATTERNS.items():
        previous = None
        for i, name in enumerate(pattern["stops"]):
            key = f"{number}/{i}"
            point = PLATFORMS.get(key)
            if not point:
                issues.append(dict(key=key, stop=name, issue="missing"))
                continue
            lon, lat = point["pos"]
            if point["name"] != name or not (56.85 <= lon <= 57.5 and 50.05 <= lat <= 50.5):
                issues.append(dict(key=key, stop=name, issue="invalid"))
                continue
            if point.get("estimate"):
                issues.append(dict(key=key, stop=name, issue="estimated", lon=lon, lat=lat))
            if previous is not None:
                start = f"{number}/{previous}"
                road = start if i == previous + 1 else f"{start}>{i}"
                if not PATHS["roads"].get(road) and PLATFORMS[start]["pos"] != point["pos"]:
                    issues.append(dict(key=road, origin=pattern["stops"][previous],
                                       stop=name, issue="road"))
            previous = i
    return issues


if __name__ == "__main__":
    from collections import Counter
    findings = audit()
    counts = Counter(item["issue"] for item in findings)
    print(json.dumps(dict(routes=len(PATTERNS), counts=counts, findings=findings),
                     ensure_ascii=False, indent=2))
    raise SystemExit(int(bool(counts["invalid"])))
