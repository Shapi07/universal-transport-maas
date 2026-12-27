import test from "node:test";
import assert from "node:assert/strict";
import { guide, suggestion, reachable } from "../app/assistant.mjs";

const trip = {
  approach_m: 150,
  legs: [
    { number: "51", stops: ["A", "B", "C"] },
    { number: "8", stops: ["C", "D"] },
  ],
};
const option = {
  legs: [
    { times: ["2026-01-01 23:59", "2026-01-02 00:02", "2026-01-02 00:05"] },
    { times: ["2026-01-02 00:10", "2026-01-02 00:20"] },
  ],
  arrival: "2026-01-02 00:23",
};
const at = (time) => Date.parse("2026-01-02T" + time + ":00+05:00");
test("Aktobe guide covers walking, alighting, transfers and final walk", () => {
  const steps = guide(trip, option);
  assert.equal(steps[0].at, at("00:00") - 5 * 60000);
  assert.deepEqual(
    steps.map((s) => s.type),
    ["leave", "board", "exit", "change", "board", "exit", "walk", "finish"],
  );
  assert.equal(steps.find((s) => s.type === "change").number, "8");
  assert.equal(steps.at(-1).at, at("00:23"));
  assert.ok(steps.every((s, i) => !i || s.at >= steps[i - 1].at));
});
test("select a reachable departure for this platform", () => {
  const rows = [
    { number: "8", times: ["2026-01-02 00:02", "2026-01-02 00:11"] },
    { number: "51", times: ["2026-01-02 00:07"] },
    {},
  ];
  assert.deepEqual(
    reachable(rows, at("00:00"), 3).map((r) => r.number),
    ["51", "8"],
  );
});
test("suggest recent destination from a nearby stop, including reverse trip", () => {
  const rows = [
    { start: "A", end: "B" },
    { start: "C", end: "D" },
  ];
  assert.deepEqual(suggestion(rows, ["D"]), { start: "D", end: "C" });
  assert.equal(suggestion(rows, ["X"]), undefined);
});
test("short rides retain the boarding reminder", () => {
  const short = guide(
    { legs: [trip.legs[0]] },
    {
      legs: [{ times: ["2026-01-02 00:01", "2026-01-02 00:02"] }],
      arrival: "2026-01-02 00:02",
    },
  );
  assert.ok(short[2].at > short[1].at);
  assert.ok(short[2].at < short[3].at);
});
