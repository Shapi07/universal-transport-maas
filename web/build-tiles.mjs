// Convert the local OSM SVG once, keeping edges aligned with XYZ Web Mercator.
import sharp from "sharp";
import { readFile, mkdir, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
const svg = await readFile("public/aktobe.svg");
const version = createHash("sha256")
  .update(svg)
  .update("webp-v1")
  .digest("hex")
  .slice(0, 12);
const y = (lat) =>
  (1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2;
const bounds = [57.02, 50.18, 57.42, 50.38];
const background = "#f0f2f5";
let count = 0;
for (let z = 9; z <= 13; z++) {
  const size = z === 13 ? 1024 : 512;
  const world = 2 ** z * size;
  const left = Math.round(((bounds[0] + 180) / 360) * world);
  const top = Math.round(y(bounds[3]) * world);
  const width = Math.round(((bounds[2] + 180) / 360) * world) - left;
  const height = Math.round(y(bounds[1]) * world) - top;
  const raw = { width, height, channels: 3 };
  const data = await sharp(svg, { density: z === 13 ? 90 : 72 })
    .resize(width, height, { fit: "fill" })
    .removeAlpha()
    .raw()
    .toBuffer();
  for (let a = Math.floor(left / size); a * size < left + width; a++) {
    const dir = "public/tiles/" + version + "/" + z + "/" + a;
    await mkdir(dir, { recursive: true });
    for (let b = Math.floor(top / size); b * size < top + height; b++) {
      const x = a * size - left,
        v = b * size - top;
      const crop = {
        left: Math.max(x, 0),
        top: Math.max(v, 0),
        width: Math.min(width, x + size) - Math.max(x, 0),
        height: Math.min(height, v + size) - Math.max(v, 0),
      };
      const pad = {
        left: Math.max(0, -x),
        top: Math.max(0, -v),
        right: Math.max(0, x + size - width),
        bottom: Math.max(0, v + size - height),
        background,
      };
      await sharp(data, { raw })
        .extract(crop)
        .extend(pad)
        .webp({ quality: 88 })
        .toFile(dir + "/" + b + ".webp");
      count++;
    }
  }
  console.log(z, count);
}
await writeFile(
  "app/tiles.json",
  JSON.stringify({ bounds, version, minzoom: 9, maxzoom: 13 }) + "\n",
);
