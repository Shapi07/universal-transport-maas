"""Render a local street basemap from Sprint 2.3 OSM extracts, no tile service."""
import json
import math
import sys
from pathlib import Path
from collections import defaultdict
from html import escape

def project(lat):
    return math.asinh(math.tan(math.radians(lat))) * 180/math.pi

top = project(50.38)
height = round((top-project(50.18))*10000)
layers = defaultdict(list)
labels = []
seen = set()
for file in sorted(Path(sys.argv[1]).glob("osm-*.json")):
    items = json.loads(file.read_bytes())["elements"]
    nodes = {i["id"]:(round((i["lon"]-57.02)*10000,1),round((top-project(i["lat"]))*10000,1))
             for i in items if i["type"]=="node"}
    for obj in items:
        if obj["type"]!="way" or obj["id"] in seen:
            continue
        t=obj.get("tags",{})
        pts=[nodes[n] for n in obj["nodes"] if n in nodes]
        if len(pts)<2:
            continue
        seen.add(obj["id"])
        line="M"+" ".join("%g,%g"%p for p in pts)
        road=t.get("highway","")
        if t.get("leisure") in ["park","garden","pitch","nature_reserve","playground"] or t.get("natural") in ["wood","scrub","grassland"] or t.get("landuse") in ["forest","grass","meadow","recreation_ground","allotments","village_green"]:
            layers["green"].append(line)
        elif t.get("natural")=="water" or t.get("waterway")=="riverbank":
            layers["water"].append(line)
        elif t.get("waterway") in ["river","stream","canal"]:
            layers["river"].append(line)
        elif "building" in t:
            layers["house"].append(line)
        elif t.get("railway")=="rail":
            layers["rail"].append(line)
        elif road:
            kind=road.split("_")[0]
            group="major" if kind in ("trunk","primary","secondary","motorway") else "mid" if kind in ("tertiary","unclassified") else "small" if kind in ("residential","living","service") else None
            if not group:
                continue
            layers[group].append(line)
            name=t.get("name:ru") or t.get("name")
            if group!="small" and name:
                x,y=pts[0]
                dx,dy=pts[-1][0]-x,pts[-1][1]-y
                length=math.hypot(dx,dy)
                name=name.replace("улица ","ул. ").replace("проспект ","пр. ")
                if length>max(92,len(name)*5):
                    labels.append((length,x+dx/2,y+dy/2,math.degrees(math.atan2(dy,dx)),name))
if not layers["major"]:
    raise SystemExit("No street data")
out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="6400" height="{height*2}" viewBox="0 0 3200 {height}" preserveAspectRatio="none"><rect width="100%" height="100%" fill="#f0f2f5"/>']
for kind,fill,stroke,w in [('green','#cbe9cf','none',0),('water','#abe0f7','none',0),('river','none','#abe0f7',7),('house','#e3e7ed','none',0),('rail','none','#cbd0d8',1.4),('small','none','white',2.7),('mid','none','#dce0e7',7),('major','none','#dadee7',11),('mid','none','white',5),('major','none','white',9)]:
    out.append(f'<path stroke-linejoin="round" fill="{fill}" stroke="{stroke}" stroke-width="{w}" d="{"".join(layers[kind])}"/>')
used=[]
for _,x,y,angle,name in sorted(labels,reverse=True):
    if any(math.hypot(x-a,y-b)<110 or (name==s and math.hypot(x-a,y-b)<390) for a,b,s in used):
        continue
    used.append((x,y,name))
    out.append(f'<text transform="translate({x} {y}) rotate({(angle+90)%180-90})" font-family="Arial" font-size="12" fill="#797f90" text-anchor="middle" stroke="white" stroke-width="3" paint-order="stroke">{escape(name)}</text>')
out.append('</svg>')
(Path(__file__).resolve().parents[1]/"web/public/aktobe.svg").write_text("".join(out),encoding="utf8")
print(len(used),len(out[1]))
