import test from "node:test";
import assert from "node:assert/strict";
import { basemap } from "../app/basemap/provider.mjs";
const env = { MAP_PROVIDER: "2gis", DGIS_RASTER_KEY: "fixture-only" };
const z = 13,
  x = Math.floor(((57.18 + 180) / 360) * 2 ** z),
  y = Math.floor(
    ((1 - Math.asinh(Math.tan((50.28 * Math.PI) / 180)) / Math.PI) / 2) *
      2 ** z,
  );
const tile = [z, x, y].map(String);
test("default and missing credentials stay local", async () => {
  for (const cfg of [
    {},
    { MAP_PROVIDER: "2gis" },
    { DGIS_RASTER_KEY: "unused" },
  ]) {
    assert.equal((await (await basemap([], cfg)).json()).provider, "local");
    assert.equal((await basemap(tile, cfg)).status, 404);
  }
});
test("2GIS server endpoint confines requests to Aktobe and keeps the key private", async () => {
  assert.deepEqual(await (await basemap([], env)).json(), { provider: "2gis" });
  for (const bad of [
    ["12", "0", "0"],
    ["19", "0", "0"],
    ["a", "2", "3"],
    ["13", "1"],
  ])
    assert.equal((await basemap(bad, env, () => assert.fail())).status, 404);
  const result = await basemap(tile, env, async (url) => {
    assert.equal(url.hostname, "tile0.maps.2gis.com");
    assert.equal(
      url.pathname,
      "/v2/tiles/online_sd/" + tile.join("/") + ".png",
    );
    assert.equal(url.searchParams.get("key"), env.DGIS_RASTER_KEY);
    return new Response(new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]), {
      headers: { "Content-Type": "image/png" },
    });
  });
  assert.equal(result.status, 200);
  assert.equal(result.headers.get("content-type"), "image/png");
});
test("rejects invalid PNG, quota, invalid key and network errors without leaking credentials", async () => {
  for (const mock of [
    () => new Response("bad", { headers: { "Content-Type": "image/png" } }),
    () => new Response("fixture-only", { status: 403 }),
    () => new Response("", { status: 429 }),
    () => {
      throw Error("fixture-only");
    },
  ]) {
    const r = await basemap(tile, env, mock);
    assert.equal(r.status, 503);
    assert.doesNotMatch(await r.text(), /fixture-only/);
  }
});
