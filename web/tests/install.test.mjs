import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
test("standalone app publishes real PNG icons and launch scope", () => {
  const manifest = JSON.parse(readFileSync("app/manifest.webmanifest"));
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.start_url, "/");
  assert.equal(manifest.scope, "/");
  for (const size of [192, 512]) {
    const icon = manifest.icons.find((i) => i.sizes === size + "x" + size);
    const png = readFileSync("public" + icon.src);
    assert.equal(png.readUInt32BE(16), size);
    assert.equal(png.readUInt32BE(20), size);
  }
});
