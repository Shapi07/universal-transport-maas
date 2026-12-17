import { utc } from "./planner.mjs";

const key = "lez.offline.passes";
export function expiry(pass, now = Date.now()) {
  if (
    !pass.receipt ||
    pass.receipt.refund_cents != null ||
    !pass.qr_code_payload ||
    pass.car ||
    ["expired", "completed", "cancelled"].includes(pass.taxi_status) ||
    !["confirmed", "rescheduled"].includes(pass.status.toLowerCase())
  )
    return 0;
  const end = pass.legs.reduce((latest, leg) => {
    const at = +utc(leg.arrival_time);
    return !["missed_connection", "cancelled", "completed"].includes(
      leg.segment_status,
    ) &&
      leg.route_segment?.status?.toLowerCase() !== "cancelled" &&
      at > now
      ? Math.max(latest, at)
      : latest;
  }, 0);
  return Math.min(end, now + 8 * 3600000);
}

export function reconcile(copies, rows, userId, now = Date.now()) {
  const bookings = new Map(rows.map((row) => [row.id, row]));
  return copies.flatMap((copy) => {
    const pass = bookings.get(copy.id);
    if (
      !pass ||
      pass.user_id !== userId ||
      pass.booking_reference !== copy.reference ||
      !(copy.expires > now)
    )
      return [];
    const expires = expiry(pass, now);
    return expires ? [{ ...copy, expires, checked: now }] : [];
  });
}

export function readPasses() {
  try {
    const copies = JSON.parse(sessionStorage.getItem(key));
    return Array.isArray(copies)
      ? copies.filter((c) => c?.expires > Date.now())
      : [];
  } catch {
    return [];
  }
}
export function storePasses(copies) {
  if (copies.length) sessionStorage.setItem(key, JSON.stringify(copies));
  else sessionStorage.removeItem(key);
}
export function syncPasses(rows, id) {
  try {
    if (sessionStorage.getItem(key))
      storePasses(reconcile(readPasses(), rows, id));
  } catch {
    try {
      storePasses([]);
    } catch {}
  }
}
