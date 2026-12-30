import { distance } from "./walk.mjs";
import { busPaths } from "./planner.mjs";

// WebKit emulation can expose epoch microseconds. All navigation timers use ms.
export function fixTime(timestamp) {
  return timestamp >= 1e14 ? timestamp / 1000 : timestamp;
}

export function validFix({ coords: c, timestamp }, now) {
  timestamp = fixTime(timestamp);
  return (
    Number.isFinite(c.accuracy) &&
    now - timestamp <= 15000 &&
    timestamp <= now + 1000 &&
    c.accuracy >= 0 &&
    c.accuracy <= 60 &&
    c.longitude >= 56.85 &&
    c.longitude <= 57.5 &&
    c.latitude >= 50.05 &&
    c.latitude <= 50.5
  );
}

export function itinerary(trip, geo, end) {
  const legs = trip.legs.map((leg) => {
    const stops = leg.stops.map((name, i) => {
      const point = geo.points[leg.number + "/" + (leg.start_index + i)];
      return point?.name === name ? point.pos : null;
    });
    const parts = busPaths(stops, geo.roads, leg.number, leg.start_index);
    return { ...leg, points: stops, parts };
  });
  return { legs, end };
}

// Project onto each road segment instead of measuring to sparse route vertices.
function offset(pos, a, b) {
  const x = (b[0] - a[0]) * 71100,
    y = (b[1] - a[1]) * 111200;
  const dx = (pos[0] - a[0]) * 71100,
    dy = (pos[1] - a[1]) * 111200;
  const t = Math.min(1, Math.max(0, (dx * x + dy * y) / (x * x + y * y || 1)));
  return Math.hypot(dx - t * x, dy - t * y);
}

export function advance(route, prev, pos, now) {
  let leg = prev?.leg ?? 0,
    index = prev?.index ?? 0,
    phase = prev?.phase ?? "walk";
  const line = route.legs[leg],
    points = line.points;
  const current = { leg, index, phase, pos };
  if (phase === "done") return current;
  if (!points[0] || !points.at(-1)) return { ...current, phase: "unknown" };
  let far = false;
  if (
    phase === "ride" ||
    (phase !== "exit" && distance(pos, points[0]) <= 65)
  ) {
    phase = "ride";
    // Never regress or jump straight to a repeated terminus on circular routes.
    for (let i = index + 1; i < points.length; i++) {
      if (
        points[i] &&
        distance(pos, points[i]) <= 70 &&
        distance(pos, points[i]) < distance(pos, points[index])
      ) {
        index = i;
        break;
      }
    }
    current.index = index;
    if (index === points.length - 1) {
      if (leg + 1 < route.legs.length)
        return {
          phase: "transfer",
          leg: leg + 1,
          index: 0,
          pos,
          target: route.legs[leg + 1].points[0],
        };
      if (!route.end || distance(pos, route.end) <= 45)
        return { ...current, phase: "done" };
      return { ...current, phase: "exit", target: route.end };
    }
    current.left = points.length - index - 1;
    far = !line.parts.some(({ path, estimate }) =>
      path.some(
        (p, i) => i && offset(pos, path[i - 1], p) < (estimate ? 350 : 180),
      ),
    );
  } else {
    current.target = phase === "exit" ? route.end : points[0];
    const meters = distance(pos, current.target);
    if (phase === "exit" && meters <= 45) return { ...current, phase: "done" };
    current.best = Math.min(prev?.best ?? Infinity, meters);
    far = meters > current.best + 180 || (phase === "walk" && meters > 2000);
  }
  const since = far ? (prev?.since ?? now) : null;
  const misses = far ? (prev?.misses ?? 0) + 1 : 0;
  return {
    ...current,
    index,
    phase,
    since,
    misses,
    reroute: misses >= 3 && now - since >= 12000,
  };
}

// Count stop intervals across all buses. Walking is reported separately.
export function rideProgress(route, live) {
  if (!live || live.phase === "unknown") return null;
  let total = 0, passed = live.index;
  route.legs.forEach((leg, i) => {
    const intervals = leg.stops.length - 1;
    total += intervals;
    if (i < live.leg) passed += intervals;
  });
  return { passed, total, nextBus: route.legs[live.leg + 1]?.number };
}
