import maplibregl from "maplibre-gl";
import tiles from "./tiles.json";

const flip = ([lat, lon]) => [lon, lat];
export function glMap(node, url) {
  const source = "routes";
  const data = { type: "FeatureCollection", features: [] };
  const map = new maplibregl.Map({
    container: node,
    center: [57.18, 50.282],
    zoom: 12,
    minZoom: 9,
    maxZoom: 17,
    maxBounds: [
      [56.94, 50.12],
      [57.51, 50.46],
    ],
    attributionControl: false,
    dragRotate: false,
    pitchWithRotate: false,
    maxPitch: 0,
    renderWorldCopies: false,
    fadeDuration: 0,
    pixelRatio: Math.min(window.devicePixelRatio || 1, 2),
    maxTileCacheSize: window.innerWidth < 700 ? 40 : 80,
    style: {
      version: 8,
      sources: {
        city: {
          type: "raster",
          tiles: [url],
          tileSize: 512,
          bounds: tiles.bounds,
          minzoom: tiles.minzoom,
          maxzoom: tiles.maxzoom,
        },
        routes: { type: "geojson", data },
      },
      layers: [
        {
          id: "paper",
          type: "background",
          paint: { "background-color": "#f0f2f5" },
        },
        {
          id: "streets",
          type: "raster",
          source: "city",
          paint: { "raster-fade-duration": 90 },
        },
        ...["halo", "solid", "dashed"].map((id) => ({
          id,
          type: "line",
          source,
          filter:
            id === "halo"
              ? ["==", ["geometry-type"], "LineString"]
              : ["==", ["get", "kind"], id],
          layout: { "line-cap": "round", "line-join": "round" },
          paint: {
            "line-color": id === "halo" ? "#fff" : ["get", "color"],
            "line-width": id === "halo" ? 10 : 6,
            ...(id === "dashed" ? { "line-dasharray": [1, 1.8] } : {}),
          },
        })),
        {
          id: "stops",
          type: "circle",
          source,
          filter: ["==", ["geometry-type"], "Point"],
          paint: {
            "circle-radius": ["get", "radius"],
            "circle-color": ["get", "fill"],
            "circle-stroke-width": 2,
            "circle-stroke-color": ["get", "color"],
          },
        },
      ],
    },
  });
  map.touchZoomRotate.disableRotation();
  const popup = new maplibregl.Popup({
    closeButton: false,
    closeOnClick: false,
    offset: 10,
  });
  map.on("mousemove", "stops", (e) => {
    const stop = e.features[0];
    if (stop.properties.name)
      popup
        .setLngLat(stop.geometry.coordinates)
        .setText(stop.properties.name)
        .addTo(map);
  });
  map.on("mouseleave", "stops", () => popup.remove());
  let latest = data;
  map.on("load", () => map.getSource(source).setData(latest));
  map.on("moveend", () => {
    node.dataset.zoom = map.getZoom().toFixed(2);
  });
  map.on("idle", () => {
    node.dataset.ready = "true";
    node.dataset.zoom = map.getZoom().toFixed(2);
  });
  node.dataset.engine = "maplibre";
  return {
    add2gis(url, fail) {
      const id = "dgis";
      function error(e) {
        if (
          e.sourceId === id ||
          e.source?.tiles?.[0] === url ||
          String(e.error?.message).includes("/basemap/")
        )
          fail();
      }
      function attach() {
        map.on("error", error);
        map.addSource(id, {
          type: "raster",
          tiles: [url],
          tileSize: 256,
          bounds: tiles.bounds,
          minzoom: 10,
          maxzoom: 18,
        });
        map.addLayer(
          {
            id,
            type: "raster",
            source: id,
            paint: { "raster-fade-duration": 100 },
          },
          "halo",
        );
      }
      if (map.isStyleLoaded() || map.getLayer("halo")) attach();
      else map.once("load", attach);
      return () => {
        map.off("load", attach);
        map.off("error", error);
        if (map.getLayer(id)) map.removeLayer(id);
        if (map.getSource(id)) map.removeSource(id);
      };
    },
    resize: () => map.resize(),
    remove: () => map.remove(),
    zoomIn: () => map.zoomIn({ duration: 230 }),
    zoomOut: () => map.zoomOut({ duration: 230 }),
    follow: (pos) => map.jumpTo({center:pos,zoom:Math.max(map.getZoom(),15)}),
    project: (pos) => map.project(pos),
    onMove(fn) {
      map.on("move", fn);
      return () => map.off("move", fn);
    },
    onLabel(fn) {
      node.addEventListener("click", fn);
      return () => node.removeEventListener("click", fn);
    },
    pick(fn) {
      const handler = (e) => fn(e.lngLat.toArray());
      map.on("click", handler);
      return () => map.off("click", handler);
    },
    fit(coords, padding) {
      const bounds = new maplibregl.LngLatBounds();
      for (const p of coords) bounds.extend(flip(p));
      map.fitBounds(bounds, { padding, maxZoom: 14, duration: 0 });
    },
    draw({ lines, pins, circles }) {
      const features = lines.map(({ path, color, dash }) => ({
        type: "Feature",
        properties: { color, kind: dash ? "dashed" : "solid" },
        geometry: { type: "LineString", coordinates: path.map(flip) },
      }));
      for (const { p, ...properties } of circles)
        features.push({
          type: "Feature",
          properties,
          geometry: { type: "Point", coordinates: flip(p) },
        });
      latest = { type: "FeatureCollection", features };
      map.getSource(source)?.setData(latest);
      const markers = pins.map(({ p, el, z }) => {
        const wrapper = document.createElement("div");
        wrapper.style.zIndex = String(z + 1001);
        wrapper.style.pointerEvents = "none";
        wrapper.appendChild(el);
        return new maplibregl.Marker({
          element: wrapper,
          subpixelPositioning: true,
        })
          .setLngLat(flip(p))
          .addTo(map);
      });
      return () => {
        popup.remove();
        markers.forEach((marker) => marker.remove());
      };
    },
  };
}
