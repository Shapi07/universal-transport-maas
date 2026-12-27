import L from "leaflet";
import tiles from "./tiles.json";

// Keep route search usable when WebGL2 is unavailable.
export function tileMap(node, url) {
  const map = L.map(node, {
    zoomControl: false,
    attributionControl: false,
    zoomSnap: 0.1,
    minZoom: 10,
    maxZoom: 18,
    preferCanvas: true,
    maxBounds: [
      [50.12, 56.94],
      [50.46, 57.51],
    ],
  }).setView([50.282, 57.18], 13);
  const [west, south, east, north] = tiles.bounds;
  L.tileLayer(url, {
    tileSize: 512,
    zoomOffset: -1,
    maxNativeZoom: tiles.maxzoom + 1,
    maxZoom: 18,
    noWrap: true,
    bounds: [
      [south, west],
      [north, east],
    ],
    keepBuffer: 2,
  })
    .on("load", () => (node.dataset.ready = "true"))
    .addTo(map);
  node.dataset.engine = "leaflet";
  node.dataset.zoom = map.getZoom().toFixed(2);
  map.on("moveend", () => {
    node.dataset.zoom = map.getZoom().toFixed(2);
  });
  return {
    add2gis(remote, fail) {
      const layer = L.tileLayer(remote, {
        tileSize: 256,
        minZoom: 10,
        maxZoom: 18,
        noWrap: true,
        bounds: [
          [south, west],
          [north, east],
        ],
        keepBuffer: 1,
      });
      layer.once("tileerror", fail).addTo(map);
      return () => {
        layer.off("tileerror", fail);
        layer.remove();
      };
    },
    resize: () => map.invalidateSize(),
    remove: () => map.remove(),
    zoomIn: () => map.zoomIn(),
    zoomOut: () => map.zoomOut(),
    follow: (pos) => map.setView([pos[1],pos[0]],Math.max(map.getZoom(),15),{animate:false}),
    project: (pos) => map.latLngToContainerPoint([pos[1], pos[0]]),
    onMove(fn) {
      map.on("move", fn);
      return () => map.off("move", fn);
    },
    onLabel(fn) {
      node.addEventListener("click", fn);
      return () => node.removeEventListener("click", fn);
    },
    pick(fn) {
      const handler = (e) => fn([e.latlng.lng, e.latlng.lat]);
      map.on("click", handler);
      return () => map.off("click", handler);
    },
    fit(coords, { left, top, right, bottom }) {
      map.fitBounds(coords, {
        paddingTopLeft: [left, top],
        paddingBottomRight: [right, bottom],
        maxZoom: 15,
        animate: false,
      });
    },
    draw({ lines, pins, circles }) {
      const g = L.layerGroup().addTo(map);
      for (const { p, el, z } of pins)
        L.marker(p, {
          icon: L.divIcon({
            className: "marker-wrap",
            html: el,
            iconSize: [0, 0],
          }),
          interactive: false,
          keyboard: false,
          zIndexOffset: z,
        }).addTo(g);
      for (const { path } of lines)
        L.polyline(path, {
          weight: 10,
          color: "#fff",
          interactive: false,
        }).addTo(g);
      for (const { path, color, dash } of lines)
        L.polyline(path, {
          weight: 6,
          color,
          dashArray: dash,
          interactive: false,
        }).addTo(g);
      for (const { p, name, color, fill, radius } of circles) {
        const marker = L.circleMarker(p, {
          radius,
          color,
          fillColor: fill,
          fillOpacity: 1,
          weight: 2,
        }).addTo(g);
        if (name) {
          const el = document.createElement("span");
          el.textContent = name;
          marker.bindTooltip(el);
        }
      }
      return () => map.removeLayer(g);
    },
  };
}
