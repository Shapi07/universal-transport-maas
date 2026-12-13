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
