import { useEffect, useState } from "react";
import { syncPasses } from "./offline.mjs";
import { api, changeKey, local, utc } from "./planner.mjs";

export function useTrips(user, opened) {
  const id = user?.role === "PASSENGER" ? user.id : null;
  const [cache, set] = useState(null);
  const [version, bump] = useState(0);
  useEffect(() => {
    if (id == null) {
      set(null);
      return;
    }
    const controller = new AbortController();
    let timer,
      activeRide = false,
      pending = false;
    async function load() {
      if (pending || controller.signal.aborted || document.hidden) return;
      pending = true;
      clearTimeout(timer);
      try {
        const rows = await api("bookings", null, "GET", controller.signal);
        if (!controller.signal.aborted) syncPasses(rows, id);
        activeRide = rows.some((row) => row.taxi_tracking);
        if (!controller.signal.aborted)
          set((old) => {
            const previous = old?.id === id ? old : null;
            const unread = opened ? [] : [...(previous?.unread || [])];
            const before = new Map(
              previous?.rows?.map((b) => [b.id, changeKey(b)]),
            );
            for (const b of rows) {
              if (opened || unread.includes(b.id)) continue;
              if (
                before.has(b.id)
                  ? before.get(b.id) !== changeKey(b)
                  : b.status.toLowerCase() === "rescheduled" &&
                    utc(b.legs.at(-1).arrival_time) > new Date()
              )
                unread.push(b.id);
            }
            return { id, rows, unread, updated: Date.now() };
          });
      } catch {
        if (!controller.signal.aborted)
          set((old) => ({
            ...(old?.id === id ? old : { id, unread: [] }),
            offline: true,
          }));
      } finally {
        pending = false;
        if (!controller.signal.aborted)
          timer = setTimeout(load, opened ? (activeRide ? 3000 : 5000) : 15000);
      }
    }
    load();
    document.addEventListener("visibilitychange", load);
    return () => {
      controller.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", load);
    };
  }, [id, opened, version]);
  return {
    ...(cache?.id === id ? cache : {}),
    refresh: () => bump((v) => v + 1),
  };
}

export function TripStatus({ t, b, progress }) {
  const { phase, index, minutes } = progress;
  const leg = b.legs[index];
  const labels = {
    waiting: t("До отправления", "Жөнелтуге дейін", "Until departure"),
    transfer: t("Пересадка через", "Ауысуға дейін", "Next departure in"),
    riding: t(
      "В пути · до прибытия",
      "Жолда · келуге дейін",
      "In transit · arrival in",
    ),
    complete: t("Завершён", "Аяқталды", "Completed"),
    cancelled: t("Отменён", "Бас тартылды", "Cancelled"),
    help: t(
      "Пересадка не подтверждена",
      "Ауысу расталмады",
      "Connection unconfirmed",
    ),
  };
  const clock =
    minutes >= 60 ? Math.floor(minutes / 60) + t(" ч ", " сағ ", " h ") : "";
  const duration =
    minutes == null ? "" : clock + (minutes % 60) + t(" мин", " мин", " min");
  return (
    <div className={"journey-state " + phase} role="status" aria-atomic="true">
      <strong>{labels[phase]}</strong>
      {duration && <b>{duration}</b>}
      {leg && (
        <p>
          {index + 1}/{b.legs.length} · {leg.route_segment.route_name}
        </p>
      )}
      {phase === "help" && (
        <p>
          {t(
            "Если освободится место, проверим пересадку снова.",
            "Орын босаса, ауысуды қайта тексереміз.",
            "We’ll check your connection again if a seat opens up.",
          )}{" "}
          {t(
            "Обратитесь к оператору до посадки. QR действует только на подтверждённых участках.",
            "Отыру алдында операторға хабарласыңыз. QR тек расталған бөліктерге жарамды.",
            "Contact the operator before boarding. QR is valid only on confirmed legs.",
          )}
        </p>
      )}
      {b.status.toLowerCase() === "rescheduled" && (
        <p>
          {t("Изменение без доплаты", "Қосымша төлемсіз", "No extra fee")} · 0 ₸
        </p>
      )}
    </div>
  );
}

export function Timeline({ b, t, progress }) {
  return (
    <ol className="trip-steps">
      {b.legs.map((l, i) => {
        const start = local(utc(l.scheduled_pickup_time)),
          end = local(utc(l.arrival_time));
        const missed = l.segment_status === "missed_connection";
        const delayed =
          l.scheduled_pickup_time !== l.route_segment.departure_time;
        const state = missed
          ? t("Нет пересадки", "Ауысу жоқ", "Missed connection")
          : l.segment_status === "rescheduled"
            ? t("Перенесено", "Ауыстырылды", "Rescheduled")
            : l.segment_status === "delayed"
              ? t("Задержка", "Кешігу", "Delayed")
              : "";
        return (
          <li
            key={l.segment_link_id}
            aria-current={i === progress.index ? "step" : undefined}
            className={missed ? "missed" : ""}
          >
            <b>{l.route_segment.route_name}</b>
            {state && <strong>{state}</strong>}
            <p>
              {l.route_segment.origin} → {l.route_segment.destination}
            </p>
            {delayed && <del>{local(utc(l.route_segment.departure_time))}</del>}
            <p>
              {start} –{" "}
              {start.slice(0, 10) === end.slice(0, 10) ? end.slice(-5) : end}
            </p>
          </li>
        );
      })}
    </ol>
  );
}
