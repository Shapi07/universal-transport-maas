import test from "node:test";
import assert from "node:assert/strict";
import { upcoming } from "../app/assistant.mjs";
import { requestFor } from "../app/planner.mjs";

test("Aktobe countdown drops past times, sorts lines, keeps offline directions", () => {
  const now = Date.parse("2027-01-01T23:59:30+05:00");
  const rows = [{ number: "8" }, { number: "51", times: ["2027-01-02 06:30"] },
    { number: "51А", times: ["2027-01-01 23:59", "2027-01-02 00:00"] }];
  const result = upcoming(rows, now);
  assert.deepEqual(result.map(r => r.number), ["51А", "51", "8"]);
  assert.equal(result[0].eta, 1);
  assert.equal(result[1].eta, 391);
  assert.equal(result[0].times.length, 1);
  assert.equal(rows[2].times.length, 2);
});

test("comfort adds five minutes per transfer", () => {
  const trip = { legs: [], approach_m: 0, exit_m: 0 };
  assert.equal(requestFor(trip, "comfortable").extra_transfer_minutes, 5);
  assert.equal(requestFor(trip, "fastest").extra_transfer_minutes ?? 0, 0);
});
