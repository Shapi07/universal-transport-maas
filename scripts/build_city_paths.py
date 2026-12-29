"""Build offline route estimates from OSM map.json extracts and city platforms."""
import gzip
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
    if not walking:
        # Directed road graph. Preserve the same routing weights used for buses.
        ids = {n: i for i, n in enumerate(sorted(set(edges) | {v for adj in edges.values() for _, v in adj}))}
        network = [[*nodes[n], [[ids[v], round(w, 2)] for w, v in edges.get(n, [])]] for n in ids]
        (app/'drive.json.gz').write_bytes(gzip.compress(json.dumps(network, separators=(',', ':')).encode(), mtime=0))
    if walking:
        # Keep location private: the browser computes the approach on this static graph.
        ids = {node: i for i, node in enumerate(edges)}
        network = [[round(x, 6), round(y, 6), *[ids[v] for _, v in edges[node]]]
                   for node in ids for x, y in [nodes[node]]]
        (app.parent/'web/public/footpaths.json').write_text(
            json.dumps(network, separators=(',', ':')) + '\n')
    nearby = defaultdict(list)
    for node in edges:
        x, y = nodes[node]
        nearby[int(x*400), int(y*400)].append(node)

    def candidates_for(pos):
        x, y = [int(c*400) for c in pos]
        candidates = [n for i in range(x-1,x+2) for j in range(y-1,y+2) for n in nearby[i,j]]
        return sorted(candidates, key=lambda n: distance(nodes[n], pos))

    def snap(pos):
        return next(iter(candidates_for(pos)), None)

    def alternative(start, end):
        # A nearby service road can be disconnected or require a very long U-turn.
        def close(pos):
            return [n for n in candidates_for(pos)[:12] if distance(nodes[n], pos) <= 120]
        pairs = [(distance(nodes[a], start)+distance(nodes[b], end), a, b)
                 for a in close(start) for b in close(end) if a != b]
        for _, a, b in sorted(pairs):
            path = route(edges, a, b)
            if path and sum(distance(x,y) for x,y in zip(path,path[1:])) <= max(1100,3*distance(start,end)):
                return [[round(x,6), round(y,6)] for x,y in path]
        return []

    def continuous(start, end, previous, target=None):
        # Prefer the same road node on arrival and departure at a platform.
        if not previous:
            return []
        a = next((n for n in candidates_for(start)
                  if distance(nodes[n], previous[-1]) < 0.1), None)
        if a is None:
            return []
        for b in candidates_for(end)[:12]:
            if distance(nodes[b], end) > 120:
                break
            if target and distance(nodes[b], target) >= 0.1:
                continue
            path = route(edges, a, b)
            if len(path) > 1 and sum(distance(x,y) for x,y in zip(path,path[1:])) <= max(1100,3*distance(start,end)):
                return [[round(x,6), round(y,6)] for x,y in path]
        return []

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
        previous = prior_key = prior_start = None
        ids = pattern['stops']
        for i, name in enumerate(ids):
            key = number + '/' + str(i)
            if key not in points:
                continue
            start = points[key]['pos']
            if not walking:
                j = next((k for k in range(i+1, len(ids)) if f"{number}/{k}" in points), None)
                if j is None:
                    continue
                nxt = f"{number}/{j}"
                end = points[nxt]['pos']
                if start == end:
                    continue
                path = connect(start, end) or alternative(start,end)
                if previous and (not path or path[0] != previous[-1]):
                    path = continuous(start, end, previous) or path
                if previous and path and path[0] != previous[-1]:
                    revised = continuous(prior_start, start, [previous[0]], path[0])
                    if revised:
                        roads[prior_key] = revised
                previous = path
                prior_key = key if j == i+1 else f"{key}>{j}"
                prior_start = start
                if path:
                    roads[prior_key] = path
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
