import { test } from "node:test";
import assert from "node:assert/strict";
import { remember, readRecent } from "../app/recent.mjs";

test("recent routes are unique, newest first and limited to five", () => {
  let rows = [];
  for (let i = 0; i < 7; i++)
    rows = remember(rows, { name: "A" + i }, { name: "B" }, "cheapest", 2);
  rows = remember(rows, { name: "A4" }, { name: "B" }, "fastest", 0);
  assert.deepEqual(
    rows.map((r) => r.start),
    ["A4", "A6", "A5", "A3", "A2"],
  );
  assert.equal(rows[0].limit, 0);
  assert.equal(rows[0].priority, "fastest");
});
test("ignore pins, GPS, private addresses and broken session data", () => {
  for (const raw of [
    "{",
    "null",
    "{}",
    '[{"start":"Home","end":"B","priority":"fastest","limit":2}]',
  ])
    assert.deepEqual(readRecent(raw, ["A", "B"]), []);
  assert.deepEqual(
    remember([], { name: "A", pos: [57, 50] }, { name: "B" }, "fastest", 2),
    [],
  );
  assert.deepEqual(
    remember([], { name: "A" }, { name: "B", pos: [57, 50] }, "fastest", 2),
    [],
  );
});
