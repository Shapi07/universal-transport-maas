import test from "node:test";
import assert from "node:assert/strict";
import { expiry, reconcile } from "../app/offline.mjs";

const now = Date.parse("2026-12-17T10:00Z");
const leg = {
  arrival_time: "2026-12-17T11:00:00",
  segment_status: "confirmed",
};
const pass = {
  id: 1,
  user_id: 7,
  status: "confirmed",
  booking_reference: "AA",
  receipt: { paid_cents: 0 },
  qr_code_payload: "demo",
  legs: [leg],
};

test("only active paid passes, including zero fare, are eligible", () => {
  assert.equal(expiry(pass, now), now + 3600000);
  for (const patch of [
    { status: "cancelled" },
    { status: "completed" },
    { car: {} },
    { taxi_status: "expired" },
    { taxi_status: "completed" },
    { receipt: { refund_cents: 0 } },
    { legs: [{ ...leg, segment_status: "completed" }] },
    { legs: [{ ...leg, route_segment: { status: "CANCELLED" } }] },
    { receipt: null },
    { legs: [{ ...leg, segment_status: "missed_connection" }] },
  ])
    assert.equal(expiry({ ...pass, ...patch }, now), 0);
  assert.equal(expiry(pass, now + 3600000), 0);
});

test("sync drops a cancelled, expired, missing or other account's copy", () => {
  const copies = [
    {
      id: 1,
      reference: "AA",
      image: "data:image/svg+xml,abc",
      expires: now + 3600000,
    },
  ];
  assert.equal(reconcile(copies, [pass], 7, now).length, 1);
  assert.equal(reconcile(copies, [pass], 8, now).length, 0);
  assert.equal(reconcile(copies, [], 7, now).length, 0);
  assert.equal(
    reconcile(copies, [{ ...pass, status: "cancelled" }], 7, now).length,
    0,
  );
  assert.equal(reconcile(copies, [pass], 7, now + 3600000).length, 0);
});
