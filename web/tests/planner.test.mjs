import test from "node:test";
import assert from "node:assert/strict";
import { requestFor, localDate, departure } from "../app/planner.mjs";
test("uses directional indexes for the timetable", () => {
  assert.deepEqual(
    requestFor({
      legs: [{ number: "8", start_index: 16, stops: ["a", "b", "c"] }],
      approach_m: 76,
      exit_m: 0,
    }),
    {
      rides: [{ number: "8", start_index: 16, end_index: 18 }],
      approach_minutes: 2,
      exit_minutes: 0,
    },
  );
});
test("Aktobe civil day and delays", () => {
  assert.equal(localDate(new Date("2026-12-13T21:00:00Z")), "2026-12-14");
  assert.equal(
    departure({
      departure_time: "2026-12-13T21:00:00",
      delay_minutes: 7,
    }).toISOString(),
    "2026-12-13T21:07:00.000Z",
  );
});

import { tripProgress, changeKey } from "../app/planner.mjs";
test("trip progress follows corrected UTC times, breaks and terminal states", () => {
  const legs = [
    ["08:00", "08:20"],
    ["08:30", "09:00"],
  ].map(([a, b]) => ({
    scheduled_pickup_time: "2026-12-13T" + a,
    arrival_time: "2026-12-13T" + b,
    segment_status: "confirmed",
  }));
  const trip = { status: "confirmed", legs };
  const at = (time) =>
    tripProgress(trip, Date.parse("2026-12-13T" + time + "Z"));
  assert.equal(at("07:55").minutes, 5);
  assert.equal(at("08:00").phase, "riding");
  assert.equal(at("08:20").phase, "transfer");
  assert.equal(at("08:25").index, 1);
  assert.equal(at("09:00").phase, "complete");
  const old = changeKey(trip);
  legs[1].segment_status = "missed_connection";
  assert.notEqual(changeKey(trip), old);
  assert.equal(at("08:25").phase, "help");
  trip.status = "cancelled";
  assert.equal(at("08:25").phase, "cancelled");
});

import { filterRoutes } from "../app/planner.mjs";
test("route directory matches bus number or a stop without confusing 51 and 51а", () => {
  const rows = [
    { number: "51", stops: ["Фархад"] },
    { number: "51а", stops: ["Анвар"] },
  ];
  assert.deepEqual(filterRoutes(rows, "№ 51"), [rows[0]]);
  assert.deepEqual(filterRoutes(rows, "фарх"), [rows[0]]);
  assert.deepEqual(filterRoutes(rows, ""), rows);
});

import { nearestPlatforms } from "../app/planner.mjs";
test("nearest platforms group identical boarding points, not opposite directions or terminal arrivals", () => {
  const rows = [
    { number: "7", stops: ["A", "B", "A", "C"] },
    { number: "8", stops: ["A", "D"] },
  ];
  const point = (x) => ({ pos: [x, 50.3], name: "A" });
  const points = {
    "7/0": point(57.2),
    "7/2": point(57.201),
    "8/0": point(57.2),
    "7/3": { name: "C", pos: [57.2, 50.3] },
  };
  const stops = nearestPlatforms([57.2, 50.3], rows, points);
  assert.equal(stops.length, 2);
  assert.equal(stops[0].meters, 0);
  assert.deepEqual(stops[0].buses, [
    { number: "7", next: "B" },
    { number: "8", next: "D" },
  ]);
  assert.equal(stops[1].buses[0].next, "C");
  assert.deepEqual(nearestPlatforms([0, 0], rows, points), []);
  assert.equal(filterRoutes([{ number: "51А", stops: [] }], "51a").length, 1);
});
