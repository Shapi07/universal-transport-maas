export function requestFor(trip, priority) {
  return {
    ...(priority === "comfortable" ? { extra_transfer_minutes: 5 } : {}),
    rides: trip.legs.map((l) => ({
      number: l.number,
      start_index: l.start_index,
      end_index: l.start_index + l.stops.length - 1,
    })),
    approach_minutes: Math.ceil(trip.approach_m / 75),
    exit_minutes: Math.ceil(trip.exit_m / 75),
  };
}
export const localDate = (d) =>
  new Date(+d + 18000000).toISOString().slice(0, 10);
export const utc = (s) => new Date(/[Z+]|-\d\d:\d\d$/.test(s) ? s : s + "Z");
export const departure = (s) =>
  new Date(+utc(s.departure_time) + s.delay_minutes * 60000);
export const local = (d) =>
  new Date(+d + 18000000).toISOString().slice(0, 16).replace("T", " ");
export const place = {
  "Алматы-1": ["Алматы-1", "Алматы-1", "Almaty-1"],
  Уральск: ["Уральск", "Орал", "Oral"],
  Атырау: ["Атырау", "Атырау", "Atyrau"],
  Астана: ["Астана", "Астана", "Astana"],
  "Central Market": ["Орталык базар", "Орталық базар", "Central Market"],
  "Aktobe Station": ["Вокзал Актобе", "Ақтөбе вокзалы", "Aktobe Station"],
  "Aktobe-2": ["Актобе-2", "Ақтөбе-2", "Aktobe-2"],
  "11th Microdistrict": [
    "11-й микрорайон",
    "11-шағын аудан",
    "11th Microdistrict",
  ],
  "Batys-2": ["Батыс-2", "Батыс-2", "Batys-2"],
  "Abulkhair Khan Avenue": [
    "пр. Абилкайыр Хана",
    "Әбілқайыр хан даңғылы",
    "Abulkhair Khan Ave",
  ],
  "Aktobe Airport": ["Аэропорт", "Әуежай", "Airport"],
};
export function clearSession() {
  sessionStorage.removeItem("session");
  sessionStorage.removeItem("lez.deadline");
  sessionStorage.removeItem("lez.offline.passes");
  for (const key of Object.keys(sessionStorage)) {
    if (/^lez\.(recent|trusted)\.\d+$/.test(key)) sessionStorage.removeItem(key);
  }
}

export async function api(path, body, method, signal) {
  const token = sessionStorage.getItem("session");
  const r = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
    signal,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    // An old response must never sign out a newer session in the same tab.
    if (r.status === 401 && token && token === sessionStorage.session &&
        !["auth/login", "auth/google", "auth/logout"].includes(path)) {
      clearSession();
      location.reload();
    }
    const error = new Error(
      typeof data.detail === "string" ? data.detail : "HTTP " + r.status,
    );
    error.status = r.status;
    throw error;
  }
  return data;
}

export function changeKey(b) {
  return JSON.stringify([
    b.status,
    b.taxi_status,
    ...b.legs.map((l) => [
      l.route_segment_id,
      l.scheduled_pickup_time,
      l.arrival_time,
      l.segment_status,
      l.route_segment?.status,
    ]),
  ]);
}

export function tripProgress(b, now) {
  if (b.status.toLowerCase() === "cancelled") return { phase: "cancelled" };
  const missed = b.legs.findIndex(
    (l) => l.segment_status === "missed_connection",
  );
  if (missed >= 0) return { phase: "help", index: missed };
  const index = b.legs.findIndex((l) => +utc(l.arrival_time) > now);
  if (index === -1) return { phase: "complete" };
  const leg = b.legs[index],
    start = +utc(leg.scheduled_pickup_time);
  const riding = now >= start;
  const until = riding ? +utc(leg.arrival_time) : start;
  return {
    index,
    phase: riding ? "riding" : index ? "transfer" : "waiting",
    minutes: Math.ceil((until - now) / 60000),
  };
}

export function filterRoutes(routes, query) {
  const q = query
    .trim()
    .replace(/^№\s*/, "")
    .toLowerCase()
    .replace(/^51a$/, "51а");
  if (!q) return routes;
  return routes.filter((r) =>
    /^\d/.test(q)
      ? r.number.toLowerCase() === q
      : r.stops.some((s) => s.toLowerCase().includes(q)),
  );
}

export function nearestPlatforms([lon, lat], routes, points) {
  const platforms = new Map();
  for (const { number, stops, archived } of routes) {
    if (archived) continue;
    stops.slice(0, -1).forEach((name, i) => {
      if (stops[i + 1] === name) return;
      const p = points[number + "/" + i];
      if (!p || p.name !== name) return;
      const [x, y] = p.pos;
      const meters = Math.hypot((x - lon) * 71100, (y - lat) * 111200);
      if (meters > 2000) return;
      const key = name + "@" + p.pos.join(",");
      if (!platforms.has(key))
        platforms.set(key, { key, name, pos: p.pos, meters, buses: [] });
      const { buses } = platforms.get(key);
      const next = stops[i + 1];
      if (!buses.some((b) => b.number === number && b.next === next))
        buses.push({ number, next });
    });
  }
  return [...platforms.values()]
    .sort((a, b) => a.meters - b.meters)
    .slice(0, 5)
    .map((s) => ({ ...s, meters: Math.round(s.meters) }));
}

export function busPaths(points, roads, number, start) {
  const parts = [];
  let prev;
  points.forEach((point, i) => {
    if (!point) return;
    if (prev !== undefined) {
      const gap = i > prev + 1;
      const key =
        number + "/" + (start + prev) + (gap ? ">" + (start + i) : "");
      const road = roads[key];
      const path = [points[prev]];
      for (const next of [...(road || []), point]) {
        if (next[0] !== path.at(-1)[0] || next[1] !== path.at(-1)[1])
          path.push(next);
      }
      if (path.length > 1) parts.push({ path, estimate: gap || !road });
    }
    prev = i;
  });
  return parts;
}

export function taxiState(t, state) {
  const labels = {
    waiting: ["Поиск водителя", "Жүргізуші ізделуде", "Finding a driver"],
    accepted: ["Водитель в пути", "Жүргізуші жолда", "Driver on the way"],
    arrived: ["Водитель на месте", "Жүргізуші келді", "Driver arrived"],
    riding: ["Поездка идёт", "Сапар басталды", "Ride in progress"],
    completed: ["Поездка завершена", "Сапар аяқталды", "Ride completed"],
    cancelled: ["Заказ отменён", "Тапсырыс жойылды", "Cancelled"],
    expired: [
      "Водитель не найден. Отмените заказ для возврата.",
      "Жүргізуші табылмады. Қайтару үшін тапсырысты жойыңыз.",
      "No driver found. Cancel for a refund.",
    ],
  };
  return t(...labels[state]);
}
export function journeyTiming(option, approachMeters = 0) {
  const start = option.legs[0].times[0];
  const end = option.arrival;
  const stamp = s => s.slice(8, 10) + "." + s.slice(5, 7) + " · " + s.slice(-5);
  const instant = s => Date.parse(s.replace(" ", "T") + "+05:00");
  // Timetable arrival already includes the walk from the final stop.
  return {
    departure: stamp(start),
    arrival: start.slice(0, 10) === end.slice(0, 10) ? end.slice(-5) : stamp(end),
    minutes: Math.round((instant(end) - instant(start)) / 60000) + Math.ceil(approachMeters / 75),
  };
}
