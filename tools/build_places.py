"""Run python tools/build_places.py DIRECTORY on Aktobe OSM API osm-*.json extracts.
© OpenStreetMap contributors, ODbL. Way centers approximate the destination.
"""
import json
import sys
from pathlib import Path
from collections import Counter

nodes, places, ways = {}, {}, {}
categories = {"amenity", "shop", "tourism", "office", "leisure", "healthcare"}
for source in sorted(Path(sys.argv[1]).glob("osm-*.json")):
    for e in json.loads(source.read_bytes())["elements"]:
        if e["type"] == "node":
            nodes[e["id"]] = (e["lon"], e["lat"])
        if e["type"] == "way":
            ways[e["id"]] = e["nodes"]
        tags = e.get("tags", {})
        if tags.get("name") and categories.intersection(tags):
            places[e["type"], e["id"]] = e

rows = []
for (kind, oid), e in sorted(places.items()):
    if kind == 'relation':
        outer = [m['ref'] for m in e['members'] if m['type']=='way' and m['role']=='outer']
        if not outer or not all(w in ways for w in outer):
            continue
        ids = sorted({node for w in outer for node in ways[w]})
    else:
        ids = [oid] if kind == 'node' else sorted(set(e['nodes']))
    if not ids or not all(i in nodes for i in ids):
        continue
    x, y = [round(sum(c)/len(ids), 6) for c in zip(*(nodes[i] for i in ids))]
    if not (57.02 <= x <= 57.42 and 50.18 <= y <= 50.38):
        continue
    t = e['tags']
    name = t['name'].strip()
    if not name:
        continue
    aliases = ' '.join(dict.fromkeys(t[k] for k in ('name:ru','name:kk','name:en','alt_name','short_name') if t.get(k) and t[k]!=name))
    addr = ' '.join(t.get(k,'') for k in ('addr:street','addr:housenumber')).strip() if t.get('addr:street') else ''
    rows.append((name, addr, aliases, [x,y], 'shop' if 'shop' in t else 'place'))
counts = Counter((n,a) for n,a,*_ in rows)
result = {}
for n,a,aliases,pos,k in rows:
    suffix = ' · '+a if a else ''
    if counts[n,a]>1:
        suffix += ' · %.5f, %.5f' % (pos[1],pos[0])
    label = n[:90] + suffix[:120-len(n[:90])]
    result[label] = [aliases,pos,k]
if not result:
    raise ValueError('No places found')
Path('app/places.json').write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=None), encoding='utf8')
print(len(result))
