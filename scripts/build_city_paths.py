"""Build offline route estimates from OSM map.json extracts and city platforms."""
import json
import math
import sys
from collections import defaultdict
from heapq import heappop, heappush
from pathlib import Path

app = Path(__file__).resolve().parents[1] / 'app'
nodes, ways = {}, {}
for file in sorted(Path(sys.argv[1]).glob('osm-*.json')):
    for item in json.loads(file.read_bytes())['elements']:
        if item['type'] == 'node':
            nodes[item['id']] = [item['lon'], item['lat']]
        elif item['type'] == 'way' and 'highway' in item.get('tags', {}):
            ways[item['id']] = item


def distance(a, b):
    return math.hypot((a[0]-b[0])*71100, (a[1]-b[1])*111200)


def graph(walk):
    edges = defaultdict(list)
    for way in ways.values():
        tags = way['tags']
        road = tags['highway'].removesuffix('_link')
        if tags.get('access') in ('no', 'private') or tags.get('area') == 'yes':
            continue
        common = {'residential', 'living_street', 'service', 'unclassified', 'tertiary', 'secondary', 'primary'}
        if walk:
            if road not in common | {'footway', 'pedestrian', 'path', 'steps'} or tags.get('foot') in ('no', 'private'):
                continue
        elif road not in common | {'motorway', 'trunk', 'busway'} or tags.get('motor_vehicle') in ('private', 'no'):
            continue
        direction = tags.get('oneway', 'yes' if tags.get('junction') == 'roundabout' or road == 'motorway' else 'no')
        penalty = 1
        if walk and road in {'primary', 'secondary', 'tertiary'}:
            penalty = 3
        if not walk and road in {'residential', 'service', 'living_street'}:
            penalty = 3
        for a, b in zip(way['nodes'], way['nodes'][1:]):
            if a not in nodes or b not in nodes:
                continue
            cost = distance(nodes[a], nodes[b])*penalty
            if walk or direction != '-1':
                edges[a].append((cost, b))
            if walk or direction not in ('yes', 'true', '1'):
                edges[b].append((cost, a))
    return edges


def route(edges, a, b):
    heap, best, pred = [(0, a)], {a: 0}, {}
    while heap:
        cost, u = heappop(heap)
        if cost != best[u]:
            continue
        if u == b:
            path = [nodes[u]]
            while u != a:
                u = pred[u]
                path.append(nodes[u])
            return path[::-1]
        for weight, v in edges[u]:
            if cost + weight < best.get(v, math.inf):
                best[v], pred[v] = cost + weight, u
                heappush(heap, (cost + weight, v))
    return []


points = json.loads((app/'city_points.json').read_bytes())
patterns = json.loads((app/'aktobe.json').read_bytes())
roads, walks = {}, {}
for walking, output in [(False, roads), (True, walks)]:
    edges = graph(walking)
    nearby = defaultdict(list)
    for node in edges:
        x, y = nodes[node]
        nearby[int(x*400), int(y*400)].append(node)

    def snap(pos):
        x, y = [int(c*400) for c in pos]
        candidates = [n for i in range(x-1,x+2) for j in range(y-1,y+2) for n in nearby[i,j]]
        return min(candidates, key=lambda n: distance(nodes[n], pos), default=None)

    def connect(start, end):
        a, b = snap(start), snap(end)
        if a is None or b is None:
            return []
        if max(distance(nodes[a], start), distance(nodes[b], end)) > (60 if walking else 120):
            return []
        path = route(edges, a, b)
        if not path:
            return []
        if walking:
            path = [start] + path + [end]
        length = sum(distance(x, y) for x, y in zip(path, path[1:]))
        if len(path)<2 or length > (650 if walking else max(1100, 3*distance(start, end))):
            return []
        return [[round(x,6), round(y,6)] for x,y in path]

    for number, pattern in patterns.items():
        ids = pattern['stops']
        for i, name in enumerate(ids):
            key = number + '/' + str(i)
            if key not in points:
                continue
            start = points[key]['pos']
            if not walking:
                nxt = number + '/' + str(i+1)
                if nxt in points:
                    path = connect(start, points[nxt]['pos'])
                    if path:
                        roads[key] = path
            elif i:
                for other, p in patterns.items():
                    for j, target in enumerate(p['stops'][:-1]):
                        dest = other + '/' + str(j)
                        if name != target or dest not in points or dest == key:
                            continue
                        end = points[dest]['pos']
                        if not (points[key].get('platform') and points[dest].get('platform')):
                            continue
                        if start == end:
                            walks[key+'>'+dest] = dict(meters=0, path=[])
                            continue
                        path = connect(start, end)
                        if path:
                            meters = round(sum(distance(x,y) for x,y in zip(path,path[1:])))
                            walks[key+'>'+dest] = dict(meters=meters, path=path)
if not roads or not walks:
    raise SystemExit("No usable OSM paths. Check the input directory.")
print(len(roads),len(walks),sum(bool(x['meters']) for x in walks.values()))
(app/'city_paths.json').write_text(json.dumps(dict(roads=roads,walks=walks),separators=(',',':'))+'\n')
