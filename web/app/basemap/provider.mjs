// Server only. Never forward client-controlled hostnames, query strings or upstream errors.
import tiles from "../tiles.json" with { type: "json" };

function inCity(z, x, y) {
  const [west, south, east, north] = tiles.bounds;
  const scale = 2 ** z;
  const col = (lon) => Math.floor(((lon + 180) / 360) * scale);
  const row = (lat) =>
    Math.floor(
      ((1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2) * scale,
    );
  return (
    z >= 10 &&
    z <= 18 &&
    x >= col(west) &&
    x <= col(east) &&
    y >= row(north) &&
    y <= row(south)
  );
}
export async function basemap(parts, env, send = fetch) {
  const key = env.DGIS_RASTER_KEY?.trim();
  const enabled = env.MAP_PROVIDER === "2gis" && !!key;
  const headers = { "Cache-Control": "no-store" };
  if (!parts.length)
    return Response.json({ provider: enabled ? "2gis" : "local" }, { headers });
  if (
    !enabled ||
    parts.length !== 3 ||
    !parts.every((p) => /^\d{1,6}$/.test(p)) ||
    !inCity(...parts.map(Number))
  )
    return new Response(null, { status: 404, headers });
  const url = new URL(
    "https://tile0.maps.2gis.com/v2/tiles/online_sd/" +
      parts.join("/") +
      ".png",
  );
  url.searchParams.set("key", key);
  try {
    const result = await send(url, {
      signal: AbortSignal.timeout(3500),
      redirect: "error",
      cache: "no-store",
    });
    if (
      result.ok &&
      result.headers.get("content-type")?.split(";")[0] === "image/png"
    ) {
      const bytes = new Uint8Array(await result.arrayBuffer());
      if ([137, 80, 78, 71, 13, 10, 26, 10].every((v, i) => bytes[i] === v)) {
        return new Response(bytes, {
          headers: { ...headers, "Content-Type": "image/png" },
        });
      }
    }
  } catch {
    /* The browser retains its local layer on any upstream failure. */
  }
  return new Response(null, { status: 503, headers });
}
