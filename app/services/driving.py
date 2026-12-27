"""Offline, directed OSM road estimates for Aktobe taxi rides."""
import gzip
import json
from collections import defaultdict
from functools import lru_cache
from heapq import heappop, heappush
from math import inf

from app.services.city import DATA
from app.services.mobility import distance


@lru_cache(maxsize=1)
def network():
    graph = json.loads(gzip.decompress((DATA / "drive.json.gz").read_bytes()))
    grid = defaultdict(list)
    for i, (x, y, _) in enumerate(graph):
        grid[int(x*400), int(y*400)].append(i)
    return graph, grid


def drive(start, end):
    graph, grid = network()

    def snap(point, *, departing=False):
        x, y = [int(c*400) for c in point]
        nearby = (n for i in range(x-1, x+2) for j in range(y-1, y+2)
                  for n in grid.get((i, j), ()) if not departing or graph[n][2])
        node = min(nearby, key=lambda n: distance(graph[n], point), default=None)
        if node is not None and distance(graph[node], point) <= 150:
            return node

    a, b = snap(start, departing=True), snap(end)
    if a is None or b is None or a == b:
        return []
    heap, best, prev = [(0, 0, a)], {a: 0}, {}
    while heap:
        _, cost, u = heappop(heap)
        if cost != best[u]:
            continue
        if u == b:
            path = [graph[b][:2]]
            while u != a:
                u = prev[u]
                path.append(graph[u][:2])
            return path[::-1]
        for v, weight in graph[u][2]:
            candidate = cost + weight
            if candidate < best.get(v, inf):
                best[v], prev[v] = candidate, u
                heappush(heap, (candidate + distance(graph[v], graph[b]), candidate, v))
    return []
