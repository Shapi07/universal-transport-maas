// Coordinates are [longitude, latitude]. Durations are accelerated demo milliseconds.
export function makeTrack(parts, bus) {
  const steps = [];
  let duration = 0;
  for (const path of parts) {
    const before = duration;
    for (let i = 1; i < path.length; i++) {
      const a = path[i - 1],
        b = path[i];
      const meters = Math.hypot((b[0] - a[0]) * 71100, (b[1] - a[1]) * 111200);
      if (!meters) continue;
      const start = duration;
      duration += meters * (bus ? 6 : 4);
      steps.push({ a, b, start, end: duration });
    }
    if (bus && duration > before) duration += 800;
  }
  return steps.length ? { steps, duration: duration + 1000 } : null;
}

function activeStep({ steps }, time) {
  let left = 0,
    right = steps.length - 1;
  while (left < right) {
    const mid = (left + right) >> 1;
    if (steps[mid].end < time) left = mid + 1;
    else right = mid;
  }
  return steps[left];
}

export function trackHeading(track, time) {
  const { a, b } = activeStep(track, time);
  return Math.atan2((b[0]-a[0])*71100, (b[1]-a[1])*111200) * 180 / Math.PI;
}

export function trackPosition(track, time) {
  const { a, b, start, end } = activeStep(track, time);
  if (time <= start) return a;
  if (time >= end) return b;
  const fraction = (time - start) / (end - start);
  return a.map((v, i) => v + (b[i] - v) * fraction);
}

export function platformLines(stop, routes, points) {
  const lines = [];
  for (const { number, stops, archived } of routes) {
    if (archived) continue;
    stops.forEach((name, index) => {
      const next = stops[index + 1],
        pos = points[number + "/" + index]?.pos;
      if (
        name !== stop.name ||
        !next ||
        next === name ||
        !pos ||
        pos[0] !== stop.pos[0] ||
        pos[1] !== stop.pos[1]
      )
        return;
      lines.push({ number, index, next });
    });
  }
  return lines;
}
