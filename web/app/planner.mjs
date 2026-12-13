export function requestFor(trip) {
  return {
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
  if (!r.ok)
    throw new Error(
      typeof data.detail === "string" ? data.detail : "HTTP " + r.status,
    );
  return data;
}

export function changeKey(b) {
  return JSON.stringify([
    b.status,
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
  const q = query.trim().replace(/^№\s*/, "").toLowerCase();
  if (!q) return routes;
  return routes.filter((r) =>
    /^\d/.test(q)
      ? r.number.toLowerCase() === q
      : r.stops.some((s) => s.toLowerCase().includes(q)),
  );
}
