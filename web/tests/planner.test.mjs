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

import { footRoute } from "../app/walk.mjs";
test("walk follows connected paths, includes both endpoints and rejects gaps", () => {
  const a = [57.2, 50.3],
    b = [57.201, 50.3],
    c = [57.201, 50.301],
    d = [57.21, 50.303];
  const graph = [[...a, 1], [...b, 0, 2], [...c, 1], [...d]];
  const walk = footRoute(graph, a, c);
  assert.deepEqual(walk.path, [a, b, c]);
  assert.equal(walk.meters, 182);
  assert.equal(walk.minutes, 3);
  assert.equal(footRoute(graph, a, d), null);
  assert.equal(footRoute(graph, [57.25, 50.3], a), null);
  assert.equal(footRoute(graph, a, a).meters, 0);
});

import { busPaths } from "../app/planner.mjs";
test("connects known platforms across missing stops and marks missing roads", () => {
  const points = [[1, 2], null, [3, 4], [6, 7]];
  const roads = {
    "51/9>11": [
      [1.1, 2],
      [3, 4],
    ],
  };
  const parts = busPaths(points, roads, "51", 9);
  assert.equal(parts.length, 2);
  assert.deepEqual(parts[0].path, [
    [1, 2],
    [1.1, 2],
    [3, 4],
  ]);
  assert.ok(parts[0].estimate);
  assert.deepEqual(parts[1], {
    path: [
      [3, 4],
      [6, 7],
    ],
    estimate: true,
  });
});

import { readFileSync } from "node:fs";
test("all 16 routes connect the first and last mapped stops with no breaks", () => {
  const read = (file) =>
    JSON.parse(
      readFileSync(new URL("../../app/" + file + ".json", import.meta.url)),
    );
  const routes = read("aktobe"),
    points = read("city_points"),
    { roads } = read("city_paths");
  assert.equal(Object.keys(routes).length, 16);
  for (const [n, r] of Object.entries(routes)) {
    const stops = r.stops.map((_, i) => points[n + "/" + i]?.pos);
    const parts = busPaths(stops, roads, n, 0);
    for (const part of parts)
      for (const [lon, lat] of part.path)
        assert.ok(lon > 56 && lon < 58 && lat > 49 && lat < 51);
    assert.deepEqual(parts[0].path[0], stops[0]);
    for (let i = 1; i < parts.length; i++)
      assert.deepEqual(parts[i - 1].path.at(-1), parts[i].path[0]);
    assert.deepEqual(parts.at(-1).path.at(-1), stops.at(-1));
  }
});

test("all local XYZ tiles covering Aktobe are present and encoded as WebP", () => {
  const config = JSON.parse(
    readFileSync(new URL("../app/tiles.json", import.meta.url)),
  );
  const [west, south, east, north] = config.bounds;
  for (let z = config.minzoom; z <= config.maxzoom; z++) {
    const x = (lon) => Math.floor(((lon + 180) / 360) * 2 ** z);
    const y = (lat) =>
      Math.floor(
        ((1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2) *
          2 ** z,
      );
    for (let a = x(west); a <= x(east); a++)
      for (let b = y(north); b <= y(south); b++) {
        const file = new URL(
          "../public/tiles/" +
            config.version +
            "/" +
            z +
            "/" +
            a +
            "/" +
            b +
            ".webp",
          import.meta.url,
        );
        assert.equal(readFileSync(file).toString("ascii", 8, 12), "WEBP");
      }
  }
});

import { makeTrack, trackPosition, platformLines } from "../app/traffic.mjs";
test("demo follows distance along turns and waits at stops", () => {
  const a = [57, 50],
    b = [57.001, 50],
    c = [57.001, 50.002];
  const track = makeTrack(
    [
      [a, a, b],
      [b, c],
    ],
    true,
  );
  assert.deepEqual(trackPosition(track, 0), a);
  assert.deepEqual(trackPosition(track, track.duration), c);
  assert.deepEqual(trackPosition(track, track.steps[0].end + 200), b);
  assert.ok(trackPosition(track, track.duration * 0.75)[1] > 50);
  assert.equal(makeTrack([[a, a]], true), null);
});
test("platform lines retain direction and distinct repeated stops", () => {
  const pos = [57, 50],
    station = { name: "A", pos };
  const routes = [
    { number: "51А", stops: ["A", "B", "A", "C", "A"] },
    { number: "51", stops: ["A", "C"] },
  ];
  const points = {
    "51А/0": station,
    "51А/2": station,
    "51А/4": station,
    "51/0": { name: "A", pos: [57.01, 50] },
  };
  assert.deepEqual(
    platformLines(station, routes, points).map((l) => [
      l.number,
      l.index,
      l.next,
    ]),
    [
      ["51А", 0, "B"],
      ["51А", 2, "C"],
    ],
  );
});

import { doorWalks, directions } from "../app/walk.mjs";
test("door walks use the correct direction and platform offsets, or keep estimates", () => {
  const a = [57.2, 50.3],
    b = [57.201, 50.3],
    c = [57.201, 50.301],
    d = [57.202, 50.301];
  const graph = [
    [...a, 1],
    [...b, 0, 2],
    [...c, 1, 3],
    [...d, 2],
  ];
  const trip = {
    legs: [{ number: "51", start_index: 5, stops: ["A", "B"] }],
    approach_m: 99,
    exit_m: 97,
  };
  const points = {
    "51/5": { name: "A", pos: b },
    "51/6": { name: "B", pos: c },
  };
  const planned = doorWalks(trip, graph, points, a, d);
  assert.deepEqual(planned.entry.path, [a, b]);
  assert.deepEqual(planned.exit.path, [c, d]);
  assert.equal(planned.approach_m, 71);
  assert.equal(planned.exit_m, 71);
  assert.equal(doorWalks(trip, [], points, a, d).exit_m, 97);
  assert.equal(doorWalks(trip, graph, {}, a, d).approach_m, 99);
  assert.deepEqual(directions([a, b, c]), [
    { heading: 2, meters: 71 },
    { heading: 0, meters: 111 },
  ]);
});
test("departure cards include approach once and show overnight arrival dates", async () => {
  const { journeyTiming } = await import("../app/planner.mjs");
  const option = { legs: [{ times: ["2026-12-31 23:50"] }], arrival: "2027-01-01 00:15" };
  assert.deepEqual(journeyTiming(option, 76), {
    departure: "31.12 · 23:50", arrival: "01.01 · 00:15", minutes: 27,
  });
  const sameDay = journeyTiming({ ...option, arrival: "2026-12-31 23:59" });
  assert.equal(sameDay.arrival, "23:59");
  assert.equal(sameDay.minutes, 9);
});

test("bus heading follows the active road even during a stop", async () => {
  const { trackHeading } = await import("../app/traffic.mjs");
  const track = makeTrack([[[57,50],[57.01,50]], [[57.01,50],[57.01,50.01]]], true);
  assert.equal(trackHeading(track, 0), 90);
  assert.equal(trackHeading(track, track.steps[0].end + 200), 0);
  assert.equal(trackHeading(track, track.duration), 0);
});

test("stop search handles typos, Kazakh spelling and distinct 51 directions", async () => {
  const { stopIndex, findStops } = await import("../app/stopSearch.mjs");
  const index = stopIndex([
    {number:"51", stops:["Вокзал", "ЖК Сункар", "Вокзал"]},
    {number:"51А", stops:["Сады", "ЖК Сункар"]},
  ]);
  assert.deepEqual(findStops(index,"Сұңқар")[0].lines, ["51","51А"]);
  assert.equal(findStops(index,"вокзла")[0].name, "Вокзал");
  assert.deepEqual(findStops(index,"№51a").map(s=>s.name), ["Сады","ЖК Сункар"]);
  assert.deepEqual(findStops(index,"автобус 51").map(s=>s.name), ["Вокзал","ЖК Сункар"]);
  assert.equal(findStops(index,"жк сун")[0].name, "ЖК Сункар");
});
