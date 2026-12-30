"use client";
import Traffic from "./Traffic.jsx";
import { makeTrack } from "./traffic.mjs";
import tiles from "./tiles.json";
import { place, busPaths } from "./planner.mjs";
import { useEffect, useRef, useState } from "react";
import {
  CarFront,
  Plus,
  Minus,
  LocateFixed,
  Layers,
  Maximize2,
  Minimize2,
} from "lucide-react";
const colors = ["#c43670", "#009e95", "#df7017"];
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
  return e;
}
export default function Map({
  gps,
  workspace,
  covered,
  cars,
  onCar,
  geo,
  trip,
  mode,
  t,
  from,
  to,
  onPickup,
  onDropoff,
  directory,
  onStop,
  nearby,
  approach,
  position,
}) {
  const node = useRef(),
    ref = useRef(),
    lastView = useRef(null),
    fit = useRef(() => {});
  const [detail, setDetail] = useState(true),
    [localFull, setLocalFull] = useState(false);
  const [full, setFull] = workspace ?? [localFull, setLocalFull];
  const [overlay, setOverlay] = useState(null);
  const [engine, setEngine] = useState(null);
  const [provider, setProvider] = useState("local");
  const remote = useRef(null);
  const following = useRef(null);
  useEffect(() => {
    following.current = gps?.follow ? gps.live?.pos : null;
  }, [gps?.follow, gps?.live?.pos]);
  const navigating = !!gps;
  useEffect(() => {
    if (!navigating) fit.current();
  }, [navigating]);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/basemap", { signal: controller.signal, cache: "no-store" })
      .then((r) => r.json())
      .then((config) => {
        if (!controller.signal.aborted && config.provider === "2gis")
          setProvider(
            sessionStorage.getItem("localMap") === "1" ? "manual" : "2gis",
          );
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);
  useEffect(() => {
    if (!engine || provider !== "2gis") return;
    let active = true;
    const fail = () => {
      if (active) setProvider("fallback");
    };
    remote.current = engine.add2gis(
      location.origin + "/basemap/{z}/{x}/{y}",
      fail,
    );
    return () => {
      active = false;
      remote.current?.();
      remote.current = null;
    };
  }, [engine, provider]);
  useEffect(() => {
    let disposed = false,
      observer;
    const root = node.current;
    const url =
      location.origin + "/tiles/" + tiles.version + "/{z}/{x}/{y}.webp";
    async function mount() {
      let map;
      try {
        const { glMap } = await import("./glMap");
        if (disposed) return;
        map = glMap(root, url);
      } catch {
        const { tileMap } = await import("./tileMap");
        if (disposed) return;
        root.replaceChildren();
        map = tileMap(root, url);
      }
      ref.current = map;
      setEngine(map);
      observer = new ResizeObserver(() => {
        map.resize();
        if (following.current) map.follow(following.current);
        else fit.current();
      });
      observer.observe(root);
    }
    mount();
    return () => {
      disposed = true;
      observer?.disconnect();
      remote.current?.();
      remote.current = null;
      ref.current?.remove();
      ref.current = null;
    };
  }, []);
  useEffect(() => {
    if (!engine) return;
    const tracks = [],
      platforms = [];
    const coords = [],
      pins = [],
      lines = [],
      circles = [];
    const pin = (p, text, kind, color, z = 0) =>
      pins.push({ p, el: tag(text, kind, color), z });
    if (detail)
      for (const [lat, lon, name, type] of labels)
        pin([lat, lon], name, "district " + (type || ""), "", -1000);
    const line = (path, c, dash) => {
      if (path.length < 2) return;
      lines.push({ path, color: c, dash });
      coords.push(...path);
    };
    const ends = [],
      dots = [];
    const label = (name) => (place[name] ? t(...place[name]) : name);
    if (cars) {
      for (const car of cars) {
        const p = flip(car.pos),
          selected = car.id === nearby?.id;
        const el = document.createElement("button");
        el.className = "mappin car-pin";
        el.textContent = car.id.slice(-2);
        el.dataset.car = car.id;
        el.setAttribute(
          "aria-label",
          car.model + " " + car.id + " · " + car.station,
        );
        el.setAttribute("aria-pressed", String(selected));
        el.dataset.busy = String(!car.available);
        el.onclick = (e) => {
          e.stopPropagation();
          onCar(car.id);
        };
        pins.push({ p, el, z: selected ? 980 : 800 });
        if (!position || selected) coords.push(p);
      }
      if (position) {
        const here = flip(position);
        coords.push(here);
        circles.push({ p: here, radius: 9, color: "#fff", fill: "#1467ff" });
        if (approach?.path.length)
          line(approach.path.map(flip), "#1664c0", "3 8");
      }
    } else if (nearby && position) {
      const here = flip(position),
        target = flip(nearby.pos);
      coords.push(here, target);
      if (approach?.path.length) {
        const path = approach.path.map(flip);
        line(path, "#1664c0", "3 8");
        coords.push(...path);
      }
      circles.push({ p: here, radius: 9, color: "#fff", fill: "#1467ff" });
      pin(target, nearby.name, "terminal start", colors[0], 900);
    } else if (trip && geo) {
      trip.legs.forEach((leg, i) => {
        const c = mode
          ? { TAXI: "#df4985", TRAIN: "#1272d4", BUS: colors[0] }[
              leg.number.toUpperCase()
            ]
          : colors[i];
        const positions =
          mode === 0
            ? leg.stops.map((name, j) => {
                const key = leg.number + "/" + (leg.start_index + j),
                  p = geo.points[key];
                return p && p.name === name ? p.pos : null;
              })
            : null;
        const stops = positions
          ? positions.map((p) => p && flip(p))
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
          const parts = busPaths(
            positions,
            geo.roads,
            leg.number,
            leg.start_index,
          );
          for (const part of parts)
            line(part.path.map(flip), c, part.estimate ? "9 7" : undefined);
          const track = makeTrack(
            parts.map((part) => part.path),
            true,
          );
          if (track)
            tracks.push({ track, bus: true, number: leg.number, color: c,
              calls: leg.stops.map((name, j) => ({ name, number: leg.number, pos: positions[j] })) });
          if (detail)
            positions.forEach((pos, j) => {
              if (pos)
                platforms.push({ pos, name: leg.stops[j], number: leg.number });
            });
        } else if (leg.path?.length) {
          if (leg.number === "TAXI") {
            const track = makeTrack([leg.path], false);
            if (track) tracks.push({ track, bus: false, color: "#ffb2ce" });
          }
          const path = leg.path.map(flip);
          line([stops[0], path[0]], c, "3 6");
          line(path, c);
          line([path.at(-1), stops.at(-1)], c, "3 6");
        } else {
          line(stops.filter(Boolean), c, "10 9");
          if (leg.number === "TAXI" && leg.points) {
            const track = makeTrack([leg.points], false);
            if (track) tracks.push({ track, bus: false, color: "#ffb2ce" });
          }
        }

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
      for (const walk of [trip.entry, trip.exit])
        if (walk?.path.length) line(walk.path.map(flip), "#1664c0", "3 8");
      for (const w of trip.walks || [])
        if (w.path.length) line(w.path.map(flip), "#eb7b20", "2 7");
      if (detail)
        for (const [p, label, c] of dots) {
          circles.push({ p, name: label, color: c, fill: "#fff", radius: 4 });
        }

      for (const [p, text, kind, c] of ends)
        pin(p, trip.dispatch ? (kind === "start" ? "A" : "B") : text, "terminal " + kind, c, 900);
    }
    if (!cars && !position && (mode === 0 || !trip)) {
      for (const point of [from, to])
        if (point?.pos) {
          const p = flip(point.pos);
          coords.push(p);
          circles.push({
            p,
            radius: 9,
            color: "#fff",
            fill: point === from ? "#1467ff" : "#d32769",
          });
        }
    }
    if (trip?.driverPos) {
      const point = flip(trip.driverPos);
      coords.push(point);
      if (trip.approach?.length) {
        const road = trip.approach.map(flip);
        line(road, "#2472d6");
        line([point, road[0]], "#2472d6", "3 6");
        line([road.at(-1), flip(trip.legs[0].points[0])], "#2472d6", "3 6");
      } else if (trip.estimatedPickup) {
        line([point, flip(trip.legs[0].points[0])], "#2472d6", "4 8");
      }
      pin(point, "🚕 GPS", "driver-position", "#ffbd46", 1100);
    }
    setOverlay(cars || trip?.dispatch ? null : { tracks, stops: platforms });
    const clear = engine.draw({ lines, pins, circles });
    node.current.dataset.paths = String(lines.length);
    node.current.dataset.dashed = String(lines.some((l) => l.dash));
    fit.current = () => {
      if (!node.current) return;
      const w = node.current.clientWidth,
        h = node.current.clientHeight;
      if (!coords.length || !w || !h) return;
      const side = Math.min(w * 0.21, w < 550 ? 75 : 120);
      engine.fit(coords, {
        left: side,
        right: side,
        top: node.current.closest(".rose .journey-home > .mapbox:not(.fullscreen)")
          ? Math.min(h * 0.4, 110)
          : Math.min(h * 0.25, 100),
        bottom: Math.min(h * 0.18, 88),
      });
    };
    // Keep the current zoom when the user changes language or hides labels.
    const previous = lastView.current;
    if (
      !previous ||
      (previous.trip !== trip &&
        (!trip?.rideId ||
          trip.rideId !== previous.trip?.rideId ||
          !!trip.driverPos !== !!previous.trip?.driverPos)) ||
      previous.position !== position ||
      previous.geo !== geo ||
      previous.key !== nearby?.key ||
      previous.approach !== approach
    ) {
      fit.current();
      lastView.current = { trip, position, geo, key: nearby?.key, approach };
    }
    return clear;
  }, [
    engine,
    cars,
    onCar,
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
    if (!placing || !engine) return;
    return engine.pick((pos) => {
      (placing === "end" ? onDropoff : onPickup)(pos);
      setPlacing(false);
    });
  }, [engine, placing, onPickup, onDropoff]);
  return (
    <section
      className={
        "mapbox " +
        (overlay?.stops.length ? "interactive-stops " : "") +
        (full ? "fullscreen" : "")
      }
      data-provider={provider}
      aria-label={t("Карта", "Карта", "Map")}
    >
      <div
        className="map"
        ref={node}
        style={placing ? { cursor: "crosshair" } : undefined}
      />
      {engine && gps && <NavigationLayer engine={engine} gps={gps} t={t} />}
      {engine && overlay && !gps && (
        <Traffic
          placing={!!placing}
          covered={covered}
          engine={engine}
          overlay={overlay}
          t={t}
          geo={geo}
          directory={directory}
          onStop={onStop}
        />
      )}
      {onPickup && (
        <button
          className="float pin-picker"
          aria-pressed={placing === "start"}
          onClick={() => setPlacing(placing === "start" ? false : "start")}
        >
          <span className="pin-letter" aria-hidden="true">A</span>
          {placing === "start"
            ? t("Нажмите на карту", "Картаны басыңыз", "Tap the map")
            : mode === 0
              ? t("Выбрать старт", "Бастау нүктесі", "Set start")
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
          <span className="pin-letter" aria-hidden="true">B</span>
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
        aria-pressed={full}
        onClick={() => setFull(!full)}
      >
        {full ? <Minimize2 /> : <Maximize2 />}
      </button>
      <div className="zoom float">
        <button aria-label="+" onClick={() => engine?.zoomIn()}>
          <Plus />
        </button>
        <button aria-label="−" onClick={() => engine?.zoomOut()}>
          <Minus />
        </button>
      </div>
      <button
        className="float locate"
        aria-label={t("Показать весь маршрут на карте", "Картада бүкіл бағытты көрсету", "Fit route on map")}
        onClick={() => { gps?.center(false); fit.current(); }}
      >
        <LocateFixed />
      </button>
      {trip?.driverPos && (
        <button className="float focus-car" onClick={() => {
          const target = trip.legs[0]?.points?.[trip.target === "pickup" ? 0 : 1] ?? trip.driverPos;
          engine?.fit([flip(trip.driverPos), flip(target)], {
            left: 48, right: 64, top: 60, bottom: 80,
          });
        }}>
          <CarFront aria-hidden="true" />
          {t("Где авто?", "Көлік қайда?", "Find car")}
        </button>
      )}
      {trip && !nearby && (
        <span className="path-key">
          {t("– – Примерный путь", "– – Болжамды жол", "– – Estimated path")}
        </span>
      )}
      {provider !== "local" && (
        <button
          className="provider-switch"
          onClick={() => {
            const local = provider === "2gis";
            sessionStorage.setItem("localMap", local ? "1" : "0");
            setProvider(local ? "manual" : "2gis");
          }}
        >
          {provider === "2gis"
            ? t("Локальная карта", "Жергілікті карта", "Local map")
            : provider === "fallback"
              ? t(
                  "Сбой 2ГИС · Повторить",
                  "2GIS қатесі · Қайталау",
                  "2GIS unavailable · Retry",
                )
              : t("Включить 2ГИС", "2GIS қосу", "Enable 2GIS")}
        </button>
      )}
      <div className="attrib">
        {provider === "2gis" && <a href="https://2gis.kz/aktobe">© 2GIS · </a>}
        <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap</a>
      </div>
    </section>
  );
}

function NavigationLayer({engine,gps,t}){
 const dot=useRef(), path=useRef();
 const pos=gps.live?.pos;
 useEffect(()=>{
   if(!pos)return;
   const draw=()=>{
     if(!dot.current || !path.current)return;
     const {x,y}=engine.project(pos);
     dot.current.setAttribute("cx",x);
     dot.current.setAttribute("cy",y);
     path.current.setAttribute("points",(gps.walk?.path??[]).map(p=>{
       const pt=engine.project(p);return pt.x+","+pt.y;
     }).join(" "));
   };
   if(gps.follow)engine.follow(pos);
   draw();
   return engine.onMove(draw);
 },[engine,pos,gps.follow,gps.walk]);
 return <>
   {pos&&<svg className="gps-layer" aria-hidden="true">
     <polyline ref={path} stroke="#2563eb" strokeDasharray="6 5" strokeWidth="5" fill="none"/>
     <circle ref={dot} r="10" fill="#2563eb" stroke="white" strokeWidth="4"/>
   </svg>}
   <div className="gps-card">
     <button type="button" aria-pressed={gps.follow} onClick={()=>gps.center(!gps.follow)}
       aria-label={t("Следовать за мной","Мені қадағалау","Follow me")}><LocateFixed size={19}/></button>
     <div className="guide-instructions">
       <div role="status" aria-atomic="true">{gps.message}
         {gps.detail && <small>{gps.detail}</small>}
       </div>
       {gps.progress?.total > 0 && gps.live?.phase === "ride" && (
         <progress value={gps.progress.passed} max={gps.progress.total}
           aria-label={t("Пройдено остановок", "Өткен аялдамалар", "Stops travelled")} />
       )}
     </div>
     <button type="button" onClick={gps.stop} aria-label={t("Остановить GPS","GPS тоқтату","Stop GPS")}>×</button>
   </div>
 </>
}
