// Local A* on the OSM footway graph.
export const distance = (a, b) =>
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

export function doorWalks(trip, graph, points, origin, target) {
  if (!graph?.length || !points || !trip?.legs?.length) return trip;
  function platform(leg, offset) {
    const point = points[leg.number + "/" + (leg.start_index + offset)];
    return point?.name === leg.stops[offset] ? point?.pos : null;
  }
  const last = trip.legs.at(-1);
  const start = platform(trip.legs[0], 0),
    end = platform(last, last.stops.length - 1);
  const entry = origin && start ? footRoute(graph, origin, start) : null;
  const exit = target && end ? footRoute(graph, end, target) : null;
  return {
    ...trip,
    entry,
    exit,
    approach_m: entry?.meters ?? trip.approach_m,
    exit_m: exit?.meters ?? trip.exit_m,
  };
}

// Clockwise octants starting at north. Collapse consecutive edges with the same bearing.
export function directions(path) {
  const steps = [];
  for (let i = 1; i < path.length; i++) {
    const [x, y] = path[i - 1],
      [u, v] = path[i];
    const meters = distance(path[i - 1], path[i]);
    if (meters < 0.5) continue;
    const heading =
      (8 +
        Math.round(
          (Math.atan2((u - x) * 71100, (v - y) * 111200) * 4) / Math.PI,
        )) %
      8;
    if (steps.at(-1)?.heading === heading) steps.at(-1).meters += meters;
    else steps.push({ heading, meters });
  }
  return steps.map(({ heading, meters }) => ({
    heading,
    meters: Math.round(meters),
  }));
}
