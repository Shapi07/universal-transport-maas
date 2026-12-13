"""Extract public building coordinates and bilingual street names, omitting personal tags."""
import gzip
import json
import sys
from pathlib import Path

addresses, aliases = {}, {}
for file in sorted(Path(sys.argv[1]).glob("osm-*.json")):
    items = json.loads(file.read_bytes())["elements"]
    nodes = {x["id"]: (x["lon"], x["lat"]) for x in items if x["type"] == "node"}
    for item in items:
        tags = item.get("tags", {})
        if tags.get("highway") and tags.get("name:ru"):
            for lang in ("name", "name:kk"):
                if tags.get(lang):
                    aliases[tags[lang]] = tags["name:ru"]
        street = tags.get("addr:street") or tags.get("addr:place")
        number = tags.get("addr:housenumber")
        if not street or not number or item["type"] == "relation":
            continue
        if item["type"] == "node":
            pos = nodes[item["id"]]
        else:
            coords = [nodes[n] for n in set(item["nodes"]) if n in nodes]
            if not coords:
                continue
            pos = [sum(axis)/len(coords) for axis in zip(*coords)]
        addresses.setdefault(street, {})[number] = [round(c, 6) for c in pos]

if not addresses:
    raise SystemExit("No addresses in osm-*.json")
data = {s: [aliases.get(s, s), houses] for s, houses in addresses.items()}
dest = Path(__file__).resolve().parents[1] / "app" / "addresses.json.gz"
dest.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False, sort_keys=True).encode(), mtime=0))
print(len(data), sum(len(d[1]) for d in data.values()))
