import test from "node:test";
import assert from "node:assert/strict";
import { directory } from "../app/directory.mjs";

test("Aktobe calendar windows include today but exclude demo users and older dates", () => {
  const rows = ["2026-12-17T19:00", "2026-12-17T18:59", "2026-12-11T18:59",
    "2026-11-18T18:59", "2026-12-18T00:00"].map((registered_at, id) => ({
      user: { id, name: id ? "Other" : "Әлия", email: id + "@test.kz", role: "PASSENGER" },
      provider: id === 4 ? "demo" : "email", suspended: id === 2, registered_at,
  }));
  const query = filters => directory(rows, filters, new Date("2026-12-18T12:00Z"));
  assert.deepEqual(query({}).counts, [4, 1, 2, 3]);
  assert.deepEqual(query({days:7}).matches.map(r=>r.user.id), [0,1]);
  assert.equal(query({search:" ӘЛИЯ ", role:"PASSENGER"}).matches.length, 1);
  assert.equal(query({search:"2@TEST", status:"blocked"}).matches.length, 1);
  assert.equal(query({days:0}).matches.length, 4);
  assert.equal(query({provider:"demo"}).matches.length, 1);
  assert.equal(query({role:"DRIVER"}).matches.length, 0);
});
