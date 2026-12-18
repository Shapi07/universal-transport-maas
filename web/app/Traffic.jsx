import { useEffect, useLayoutEffect, useState, useRef } from "react";
import { BusFront, CarFront, Pause, Play, X } from "lucide-react";
import { api } from "./planner.mjs";
import { platformLines, trackPosition } from "./traffic.mjs";

function StopCard({ stop, geo, directory, t, close, onStop }) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    const lines = platformLines(stop, directory, geo.points);
    const controller = new AbortController();
    let timer;
    async function load() {
      const times = new Map();
      await Promise.all(
        [...new Set(lines.map((l) => l.number))].map(async (number) => {
          try {
            const board = await api(
              "city/arrivals?number=" + encodeURIComponent(number),
              null,
              "GET",
              controller.signal,
            );
            times.set(number, board.stops);
          } catch {
            /* Keep the route and direction visible when offline. */
          }
        }),
      );
      if (controller.signal.aborted) return;
      setRows(
        lines.map((l) => ({
          ...l,
          times: times.get(l.number)?.[l.index]?.times,
        })),
      );
      timer = setTimeout(load, 60000);
    }
    load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [stop, directory, geo]);
  return (
    <section
      className="stop-card"
      aria-label={stop.name}
      onKeyDown={(e) => {
        if (e.key === "Escape") close();
      }}
    >
      <div className="row justify-between">
        <strong>{stop.name}</strong>
        <button
          autoFocus
          aria-label={t("Закрыть", "Жабу", "Close")}
          onClick={close}
        >
          <X size={18} />
        </button>
      </div>
      <small>
        {t(
          "Расчётное прибытие · Актобе",
          "Болжамды келу · Ақтөбе",
          "Estimated arrivals · Aktobe",
        )}
      </small>
      <div aria-live="polite" className="stop-times">
        {!rows
          ? "…"
          : !rows.length
            ? t(
                "Нет отправлений с этой платформы",
                "Бұл аялдамадан рейс жоқ",
                "No departures from this platform",
              )
            : rows.map((r) => (
                <div key={r.number + "/" + r.index}>
                  <b>
                    № {r.number} → {r.next}
                  </b>
                  <div>
                    {r.times?.length
                      ? r.times
                          .map(
                            (time) =>
                              time.slice(8, 10) +
                              "." +
                              time.slice(5, 7) +
                              " " +
                              time.slice(-5),
                          )
                          .join(" · ")
                      : t("Нет данных", "Дерек жоқ", "Unavailable")}
                  </div>
                </div>
              ))}
      </div>
      <div className="row">
        <button className="secondary" onClick={() => onStop(stop.name, true)}>
          {t("Отсюда", "Осы жерден", "From here")}
        </button>
        <button className="primary" onClick={() => onStop(stop.name, false)}>
          {t("Сюда", "Осы жерге", "To here")}
        </button>
      </div>
    </section>
  );
}

export default function Traffic({
  covered,
  engine,
  overlay,
  t,
  geo,
  directory,
  onStop,
}) {
  const { tracks, stops } = overlay;
  const [selected, select] = useState(null);
  const [reduced, reduce] = useState(
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [manual, pause] = useState(null);
  const [visible, setVisible] = useState(false);
  const paused = manual ?? reduced;
  const layer = useRef(null),
    elapsed = useRef(0);
  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    function sync() {
      reduce(media.matches);
      // Keep an explicit pause even when the OS resumes motion.
      pause(value => value === true ? true : null);
    }
    media.addEventListener("change", sync);
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting));
    observer.observe(layer.current);
    return () => {
      observer.disconnect();
      media.removeEventListener("change", sync);
    };
  }, []);
  useEffect(() => {
    select(null);
    elapsed.current = 0;
    if (!stops.length) return;
    function openLabel(event) {
      const label = event.target.closest(".terminal");
      if (!label) return;
      const stop = stops.find((s) => s.name === label.textContent);
      if (stop) select(stop);
    }
    const offLabel = engine.onLabel(openLabel);
    const offClick = engine.pick((pos) => {
      const point = engine.project(pos);
      let nearest = null,
        limit = 21;
      for (const stop of stops) {
        const p = engine.project(stop.pos);
        const d = Math.hypot(p.x - point.x, p.y - point.y);
        if (d < limit) {
          nearest = stop;
          limit = d;
        }
      }
      select(nearest);
    });
    return () => {
      offClick();
      offLabel();
    };
  }, [engine, overlay]);
  useLayoutEffect(() => {
    if (!tracks.length || covered || !visible) return;
    const elements = Array.from(layer.current.children);
    let frame, dirty = false,
      last = performance.now();
    function render() {
      tracks.forEach(({ track }, i) => {
        const time =
          (elapsed.current + track.duration * (0.16 + i * 0.17)) %
          track.duration;
        const { x, y } = engine.project(trackPosition(track, time));
        elements[i].style.transform =
          "translate3d(" +
          x.toFixed(2) +
          "px," +
          y.toFixed(2) +
          "px,0) translate(-50%,-50%)";
      });
    }
    const interval = window.matchMedia("(pointer: coarse)").matches ? 32 : 16;
    function tick(now) {
      frame = undefined;
      const advance = !paused && now - last >= interval;
      if (advance) {
        elapsed.current += Math.min(80, now - last);
        last = now;
      }
      if (dirty || advance) render();
      dirty = false;
      if (!paused) frame = requestAnimationFrame(tick);
    }
    render();
    if (!paused) frame = requestAnimationFrame(tick);
    // Pan, zoom and simulation share a single projection pass per frame.
    const off = engine.onMove(() => {
      dirty = true;
      frame ??= requestAnimationFrame(tick);
    });
    return () => {
      off();
      cancelAnimationFrame(frame);
    };
  }, [engine, tracks, paused, covered, visible]);
  return (
    <>
      <div className="fleet" aria-hidden="true" ref={layer}>
        {tracks.map(({ bus, number, color }, i) => (
          <span
            key={i}
            data-vehicle={bus ? "bus" : "taxi"}
            style={{ background: color }}
          >
            {bus ? (
              <>
                <BusFront size={15} />
                {number}
              </>
            ) : (
              <CarFront size={18} />
            )}
          </span>
        ))}
      </div>
      <div className="traffic-controls">
        {!!tracks.length && (
          <button
            className="motion"
            onClick={() => pause(!paused)}
            aria-label={
              paused
                ? t("Запустить движение", "Қозғалысты бастау", "Play movement")
                : t(
                    "Приостановить движение",
                    "Қозғалысты тоқтату",
                    "Pause movement",
                  )
            }
          >
            {paused ? <Play size={14} /> : <Pause size={14} />}{" "}
            {t("Демо", "Демо", "Demo")}
          </button>
        )}
        {!!stops.length && (
          <select
            className="stop-picker"
            aria-label={t(
              "Остановки маршрута",
              "Бағыт аялдамалары",
              "Route stops",
            )}
            value={selected ? stops.indexOf(selected) : ""}
            onChange={(e) => select(stops[e.target.value] || null)}
          >
            <option value="">{t("Остановки", "Аялдамалар", "Stops")}</option>
            {stops.map((s, i) => (
              <option key={i} value={i}>
                № {s.number} · {s.name}
              </option>
            ))}
          </select>
        )}
      </div>
      {selected && onStop && (
        <StopCard
          key={stops.indexOf(selected)}
          stop={selected}
          directory={directory}
          geo={geo}
          t={t}
          close={() => select(null)}
          onStop={(name, start) => {
            select(null);
            onStop(name, start);
          }}
        />
      )}
    </>
  );
}
