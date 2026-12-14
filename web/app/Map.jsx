"use client";
import L from "leaflet";
import { place, busPaths } from "./planner.mjs";
import { useEffect, useRef, useState } from "react";
import {
  Plus,
  Minus,
  LocateFixed,
  Layers,
  Maximize2,
  Minimize2,
} from "lucide-react";
const colors = ["#6842ec", "#009e95", "#df7017"];
const labels = [
  [50.303, 57.171, "Актобе", "city"],
  [50.26, 57.134, "БАТЫС-2"],
  [50.274, 57.194, "11-Й МКР."],
  [50.294, 57.147, "БАТЫС-1"],
  [50.293, 57.17, "5-Й МКР."],
  [50.262, 57.224, "АВИАГОРОДОК"],
  [50.279, 57.179, "Парк им. Первого Президента", "park"],
  [50.288, 57.22, "СТАРЫЙ ГОРОД"],
  [50.317, 57.14, "ЖИЛГОРОДОК"],
  [50.301, 57.2, "р. Илек", "water"],
  [50.28, 57.157, "8-Й МКР."],
  [50.246, 57.152, "АЛТЫН ОРДА"],
];
const flip = ([x, y]) => [y, x];
function tag(text, kind, color) {
  const e = document.createElement("div");
  e.className = "mappin " + kind;
  e.textContent = text;
  e.style.setProperty("--pin", color);
  return L.divIcon({ className: "marker-wrap", html: e, iconSize: [0, 0] });
}
export default function Map({
  geo,
  trip,
  mode,
  t,
  from,
  to,
  onPickup,
  onDropoff,
  nearby,
  approach,
  position,
}) {
  const node = useRef(),
    ref = useRef(),
    fit = useRef(() => {});
  const [detail, setDetail] = useState(true),
    [full, setFull] = useState(false);
  useEffect(() => {
    const m = L.map(node.current, {
      zoomControl: false,
      attributionControl: false,
      zoomSnap: 0.1,
      minZoom: 10,
      maxZoom: 17,
      maxBounds: [
        [50.12, 56.94],
        [50.46, 57.51],
      ],
    }).setView([50.282, 57.18], 13);
    ref.current = m;
    L.imageOverlay("/aktobe.svg", [
      [50.18, 57.02],
      [50.38, 57.42],
    ]).addTo(m);
    const observer = new ResizeObserver(() => {
      m.invalidateSize();
      fit.current();
    });
    observer.observe(node.current);
    return () => {
      observer.disconnect();
      m.remove();
    };
  }, []);
  useEffect(() => {
    const m = ref.current,
      g = L.layerGroup().addTo(m),
      coords = [];
    const pin = (p, text, kind, color, z = 0) =>
      L.marker(p, {
        icon: tag(text, kind, color),
        interactive: false,
        keyboard: false,
        zIndexOffset: z,
      }).addTo(g);
    if (detail)
      for (const [lat, lon, name, type] of labels)
        pin([lat, lon], name, "district " + (type || ""), "", -1000);
    const line = (path, c, dash) => {
      if (path.length < 2) return;
      L.polyline(path, {
        weight: 10,
        color: "#fff",
        opacity: 0.98,
        interactive: false,
      }).addTo(g);
      L.polyline(path, {
        weight: 6,
        color: c,
        dashArray: dash,
        interactive: false,
      }).addTo(g);
      coords.push(...path);
    };
    const ends = [],
      badges = [],
      dots = [];
    const label = (name) => (place[name] ? t(...place[name]) : name);
    if (nearby && position) {
      const here = flip(position),
        target = flip(nearby.pos);
      coords.push(here, target);
      if (approach?.path.length) {
        const path = approach.path.map(flip);
        line(path, "#1664c0", "3 8");
        coords.push(...path);
      }
      L.circleMarker(here, {
        radius: 9,
        color: "#fff",
        fillColor: "#1467ff",
        fillOpacity: 1,
        weight: 3,
      }).addTo(g);
      pin(target, nearby.name, "terminal start", colors[0], 900);
    } else if (trip && geo) {
      trip.legs.forEach((leg, i) => {
        const c = mode
          ? { TAXI: "#df8212", TRAIN: "#1272d4", BUS: colors[0] }[
              leg.number.toUpperCase()
            ]
          : colors[i];
        const stops =
          mode === 0
            ? leg.stops.map((name, j) => {
                const key = leg.number + "/" + (leg.start_index + j),
                  p = geo.points[key];
                return p && p.name === name ? flip(p.pos) : null;
              })
            : leg.points
              ? leg.points.map(flip)
              : leg.stops.map((s) => geo.demo[s.toLowerCase()]);
        stops.forEach((p, j) => {
          if (p) {
            coords.push(p);
            dots.push([p, label(leg.stops[j]), c]);
          }
        });
        if (mode === 0) {
          for (const part of busPaths(
            stops,
            geo.roads,
            leg.number,
            leg.start_index,
          )) {
            line(part.path, c, part.estimate ? "9 7" : undefined);
          }
        } else if (leg.path?.length) {
          const path = leg.path.map(flip);
          line([stops[0], path[0]], c, "3 6");
          line(path, c);
          line([path.at(-1), stops.at(-1)], c, "3 6");
        } else line(stops.filter(Boolean), c, "10 9");
        const mid = stops[Math.floor(stops.length * 0.45)];
        if (mid && mode === 0) badges.push([mid, "№ " + leg.number, c]);
        if (!i && stops[0])
          ends.push([stops[0], label(leg.stops[0]), "start", c]);
        if (stops.at(-1))
          ends.push([
            stops.at(-1),
            label(leg.stops.at(-1)),
            i === trip.legs.length - 1 ? "end" : "change",
            c,
          ]);
      });
      for (const w of trip.walks || [])
        if (w.path.length) line(w.path.map(flip), "#eb7b20", "2 7");
      if (detail)
        for (const [p, label, c] of dots) {
          const text = document.createElement("span");
          text.textContent = label;
          L.circleMarker(p, {
            radius: 4,
            color: c,
            weight: 2,
            fillColor: "#fff",
            fillOpacity: 1,
          })
            .addTo(g)
            .bindTooltip(text);
        }
      for (const [p, text, c] of badges) pin(p, text, "badge", c, 600);
      for (const [p, text, kind, c] of ends)
        pin(p, text, "terminal " + kind, c, 900);
      for (const point of [from, to])
        if (point?.pos && mode === 0) {
          const p = flip(point.pos);
          coords.push(p);
          L.circleMarker(p, {
            radius: 9,
            color: "#fff",
            weight: 3,
            fillColor: "#1467ff",
            fillOpacity: 1,
          }).addTo(g);
        }
    }
    fit.current = () => {
      if (coords.length) {
        const narrow = m.getSize().x < 550;
        const wideRoute = trip?.legs.some((l) =>
          l.stops.some((stop) => stop.length > 20),
        );
        m.fitBounds(coords, {
          paddingTopLeft: [
            wideRoute ? (narrow ? 74 : 112) : narrow ? (mode ? 81 : 33) : 86,
            narrow ? 68 : 100,
          ],
          paddingBottomRight: [
            wideRoute ? (narrow ? 128 : 182) : narrow ? (mode ? 108 : 83) : 122,
            narrow ? 52 : 90,
          ],
          maxZoom: 15,
          animate: false,
        });
      }
    };
    fit.current();
    return () => {
      m.removeLayer(g);
    };
  }, [
    geo,
    trip,
    mode,
    detail,
    from,
    to,
    position,
    nearby?.key,
    approach,
    t("ru", "kk", "en"),
  ]);
  const [placing, setPlacing] = useState(false);
  useEffect(() => {
    if (!onPickup) {
      setPlacing(false);
      return;
    }
    if (!placing) return;
    const m = ref.current;
    function pick({ latlng }) {
      (placing === "end" ? onDropoff : onPickup)([latlng.lng, latlng.lat]);
      setPlacing(false);
    }
    m.on("click", pick);
    return () => {
      m.off("click", pick);
    };
  }, [placing, onPickup, onDropoff]);
  return (
    <section
      className={"mapbox " + (full ? "fullscreen" : "")}
      aria-label={t("Карта", "Карта", "Map")}
    >
      <div
        className="map"
        ref={node}
        style={placing ? { cursor: "crosshair" } : undefined}
      />
      {onPickup && (
        <button
          className="float pin-picker"
          aria-pressed={placing === "start"}
          onClick={() => setPlacing(placing === "start" ? false : "start")}
        >
          {placing === "start"
            ? t("Нажмите на карту", "Картаны басыңыз", "Tap the map")
            : t(
                "Выбрать точку подачи",
                "Алып кету орнын таңдау",
                "Set pickup pin",
              )}
        </button>
      )}
      {onDropoff && (
        <button
          className="float pin-picker drop-pin"
          aria-pressed={placing === "end"}
          onClick={() => setPlacing(placing === "end" ? false : "end")}
        >
          {placing === "end"
            ? t("Нажмите на карту", "Картаны басыңыз", "Tap the map")
            : t("Выбрать финиш", "Баратын жер", "Set destination")}
        </button>
      )}
      <button
        className="layers float"
        aria-pressed={detail}
        onClick={() => setDetail(!detail)}
      >
        <Layers size={18} />
        {t("Слои", "Қабаттар", "Layers")}
      </button>
      <button
        className="float expand"
        aria-label={t("Размер карты", "Карта өлшемі", "Resize map")}
        onClick={() => setFull(!full)}
      >
        {full ? <Minimize2 /> : <Maximize2 />}
      </button>
      <div className="zoom float">
        <button aria-label="+" onClick={() => ref.current.zoomIn()}>
          <Plus />
        </button>
        <button aria-label="−" onClick={() => ref.current.zoomOut()}>
          <Minus />
        </button>
      </div>
      <button
        className="float locate"
        aria-label={t("Показать маршрут", "Бағытты көрсету", "Fit route")}
        onClick={() => fit.current()}
      >
        <LocateFixed />
      </button>
      {trip && !nearby && (
        <span className="path-key">
          {t("– – Примерный путь", "– – Болжамды жол", "– – Estimated path")}
        </span>
      )}
      <a className="attrib" href="https://www.openstreetmap.org/copyright">
        © OpenStreetMap
      </a>
    </section>
  );
}
