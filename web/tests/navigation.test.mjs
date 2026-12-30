import test from "node:test";
import assert from "node:assert/strict";
import { itinerary, advance, validFix } from "../app/navigation.mjs";
const pos = (i) => [57 + i * 0.005, 50.3];
const points = Object.fromEntries(
  ["A", "B", "C", "D", "D", "E"].map((name, i) => [
    i < 4 ? "51/" + i : "8/" + (i - 4),
    { name, pos: pos(i) },
  ]),
);
const legs = [
  { number: "51", start_index: 0, stops: ["A", "B", "C", "D"] },
  { number: "8", start_index: 0, stops: ["D", "E"] },
];
const route = itinerary({ legs }, { points, roads: {} }, pos(6));
const step = (s, i, time = 0) => advance(route, s, pos(i), time);
test("walk, warn two stops ahead, change buses, walk to door and finish", () => {
  let s = step(null, -1);
  assert.equal(s.phase, "walk");
  s = step(s, 0);
  assert.equal(s.phase, "ride");
  s = step(s, 1);
  assert.equal(s.left, 2);
  s = step(s, 2);
  assert.equal(s.left, 1);
  s = step(s, 1);
  assert.equal(s.left, 1);
  s = step(s, 3);
  assert.equal(s.phase, "transfer");
  s = step(s, 4);
  assert.equal(s.leg, 1);
  s = step(s, 5);
  assert.equal(s.phase, "exit");
  assert.equal(step(s, 6).phase, "done");
});
test("deviation requires sustained evidence, resets on recovery", () => {
  let s = step(null, 0);
  s = step(s, -2, 1000);
  assert.ok(!s.reroute);
  s = step(s, 0, 15000);
  s = step(s, -2, 16000);
  s = step(s, -2, 20000);
  assert.ok(!s.reroute);
  assert.ok(step(s, -2, 30000).reroute);
});
test("poor and stale GPS fixes ignored", () => {
  const fix = {
    coords: { longitude: 57, latitude: 50.3, accuracy: 10 },
    timestamp: 30000,
  };
  assert.ok(validFix(fix, 31000));
  assert.ok(!validFix(fix, 90000));
  fix.coords.accuracy = 180;
  assert.ok(!validFix(fix, 31000));
});
test("missing platforms cannot trigger false arrival", () => {
  const incomplete = itinerary({ legs }, { points: {}, roads: {} });
  assert.equal(advance(incomplete, null, pos(0), 1000).phase, "unknown");
});
test("accept fresh microsecond browser timestamps but reject old ones", () => {
  const now = 1798395714811;
  const coords = { longitude: 57.21, latitude: 50.28, accuracy: 8 };
  assert.ok(validFix({ coords, timestamp: (now - 1200) * 1000 }, now));
  assert.ok(!validFix({ coords, timestamp: (now - 30000) * 1000 }, now));
});

test("navigation tracks stop progress across transfers and final walk", async () => {
  const { rideProgress } = await import("../app/navigation.mjs");
  let s = step(null, 0);
  assert.deepEqual(rideProgress(route, s), {passed:0, total:4, nextBus:"8"});
  s = step(s, 2);
  assert.equal(rideProgress(route, s).passed, 2);
  s = step(s, 3);
  assert.equal(rideProgress(route, s).passed, 3);
  s = step(s, 4);
  assert.equal(rideProgress(route, s).nextBus, undefined);
  s = step(s, 5);
  assert.equal(rideProgress(route, s).passed, 4);
  assert.equal(s.index, 1);
  assert.equal(rideProgress(route, null), null);
});
