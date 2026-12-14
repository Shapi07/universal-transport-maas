// Local A* on the OSM footway graph.
const distance = (a, b) =>
  Math.hypot((a[0] - b[0]) * 71100, (a[1] - b[1]) * 111200);
function snap(graph, pos) {
  let id = -1,
    best = 60;
  graph.forEach((point, i) => {
    if (Math.abs(point[1] - pos[1]) > 0.00055) return;
    const d = distance(point, pos);
    if (d < best) {
      id = i;
      best = d;
    }
  });
  return id;
}
export function footRoute(graph, origin, target) {
  if (distance(origin, target) < 1) return { meters: 0, minutes: 0, path: [] };
  const start = snap(graph, origin),
    end = snap(graph, target);
  if (start < 0 || end < 0 || start === end) return null;
  const cost = new Map([[start, 0]]),
    prev = new Map();
  const open = [[0, start]];
  while (open.length) {
    open.sort((a, b) => b[0] - a[0]);
    const [, id] = open.pop();
    if (id === end) {
      const path = [];
      for (let i = end; i !== undefined; i = prev.get(i))
        path.push(graph[i].slice(0, 2));
      path.reverse();
      if (distance(origin, path[0]) > 0) path.unshift(origin);
      if (distance(target, path.at(-1)) > 0) path.push(target);
      const meters = Math.round(
        cost.get(end) +
          distance(origin, graph[start]) +
          distance(target, graph[end]),
      );
      return { path, meters, minutes: Math.ceil(meters / 75) };
    }
    for (const next of graph[id].slice(2)) {
      const d = cost.get(id) + distance(graph[id], graph[next]);
      if (d > 4000 || d >= (cost.get(next) ?? Infinity)) continue;
      cost.set(next, d);
      prev.set(next, id);
      open.push([d + distance(graph[next], graph[end]), next]);
    }
  }
  return null;
}
