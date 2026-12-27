import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import { api, local } from "./planner.mjs";
import { guide, reachable, suggestion } from "./assistant.mjs";
import { useBoard } from "./useBoard";

function useClock() {
  const [now, set] = useState(Date.now);
  useEffect(() => {
    const tick = () => set(Date.now());
    const id = setInterval(tick, 10000);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(id);
      document.removeEventListener("visibilitychange", tick);
    };
  }, []);
  return now;
}

export function NearbyBoard({ stop, geo, directory, approach, t }) {
  const rows = useBoard(stop, geo, directory);
  const now = useClock();
  const walk = approach?.minutes ?? Math.ceil((stop.meters * 1.3) / 75);
  const next = reachable(rows ?? [], now, walk);
  return (
    <section className="trip-helper">
      <strong>
        {stop.name} · {t("пешком", "жаяу", "walk")} ≈ {walk}{" "}
        {t("мин", "мин", "min")}
      </strong>
      <small>
        {t(
          "Расчётные рейсы с запасом 2 мин",
          "2 мин қоры бар болжамды рейстер",
          "Estimated departures with 2 min to spare",
        )}
      </small>
      {!rows
        ? "…"
        : next.length
          ? next.map((r) => (
              <div
                className="row justify-between"
                key={r.number + "/" + r.index}
              >
                <span>
                  № {r.number} → {r.next}
                </span>
                <b>
                  {r.time.slice(8, 10)}.{r.time.slice(5, 7)} ·{" "}
                  {r.time.slice(-5)}
                </b>
              </div>
            ))
          : t(
              "Нет доступных времён",
              "Уақыт қолжетімсіз",
              "No times available",
            )}
    </section>
  );
}

function Compare({ from, to, trip, t }) {
  const [quote, set] = useState();
  useEffect(() => {
    const ctrl = new AbortController();
    set(undefined);
    api("taxi/quote", { start: from, end: to }, "POST", ctrl.signal)
      .then((q) => {
        if (!ctrl.signal.aborted) set(q);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) set(null);
      });
    return () => ctrl.abort();
  }, [from, to]);
  if (!quote)
    return (
      <small>
        {quote === null
          ? t(
              "Нет оценки такси",
              "Такси бағасы жоқ",
              "Taxi estimate unavailable",
            )
          : "…"}
      </small>
    );
  const bus = trip.estimate_kzt,
    taxi = quote.fares.economy;
  return (
    <div className="helper-cost">
      <span>
        {t("Автобус", "Автобус", "Bus")} <b>{bus} ₸</b>
      </span>
      <span>
        {t("Такси · Эконом", "Такси · Эконом", "Taxi · Economy")}{" "}
        <b>≈ {taxi} ₸</b>
      </span>
      {taxi > bus && (
        <strong>
          {t("На автобусе дешевле на", "Автобуспен үнем", "Bus saves")}{" "}
          {taxi - bus} ₸
        </strong>
      )}
    </div>
  );
}

function Guidance({ trip, option, to, t, active, toggle }) {
  const now = useClock();
  const steps = guide(trip, option);
  const current = steps.findLastIndex((s) => s.at <= now);
  const labels = {
    leave: t("Выходите к остановке", "Аялдамаға шығыңыз", "Leave for the stop"),
    board: t("Посадка", "Отыру", "Board"),
    exit: t("Готовьтесь выйти", "Түсуге дайындалыңыз", "Prepare to get off"),
    change: t("Пересадка", "Ауысу", "Transfer"),
    walk: t("Пешком до", "Жаяу", "Walk to"),
    finish: t("Расчётное прибытие", "Болжамды келу", "Estimated arrival"),
  };
  const describe = (s) =>
    labels[s.type] +
    (s.number ? " · №" + s.number : "") +
    " → " +
    (s.stop ?? to.name);
  const clock = (s) => {
    const stamp = local(new Date(s.at));
    return stamp.slice(0, 10) === local(new Date(now)).slice(0, 10)
      ? stamp.slice(-5)
      : stamp.slice(8, 10) + "." + stamp.slice(5, 7) + " · " + stamp.slice(-5);
  };
  const step = steps[Math.max(0, current)];
  const done = current === steps.length - 1;
  return (
    <>
      <small>
        {t(
          "По расписанию Актобе · подсказки в открытой вкладке",
          "Ақтөбе кестесі · ашық беттегі кеңестер",
          "Aktobe timetable · reminders in this open tab",
        )}
      </small>
      {active && (
        <div role="status" className="helper-now">
          {clock(step)} ·{" "}
          {current < 0
            ? t("Выход через", "Шығуға дейін", "Leave in") +
              " " +
              Math.ceil((step.at - now) / 60000) +
              " " +
              t("мин", "мин", "min") +
              " · " +
              step.stop
            : describe(step)}
        </div>
      )}
      <button type="button" disabled={!active && done} onClick={toggle}>
        {active
          ? t("Завершить сопровождение", "Сүйемелдеуді аяқтау", "Stop guidance")
          : t("Начать сопровождение", "Сүйемелдеуді бастау", "Start guidance")}
      </button>
      <ol>
        {steps.map((s, i) => (
          <li
            key={i}
            aria-current={active && current === i ? "step" : undefined}
          >
            <b>{clock(s)}</b> {describe(s)}
          </li>
        ))}
      </ol>
    </>
  );
}

export default function Assistant({
  gps,
  WalkSteps,
  trip,
  option,
  from,
  to,
  t,
  rows,
  nearby,
  restore,
}) {
  const [open, setOpen] = useState(false);
  const [following, follow] = useState(null);
  useEffect(() => follow(null), [option]);
  const fallback =
    gps.active &&
    (["denied", "weak"].includes(gps.status) || gps.live?.phase === "unknown");
  const active = !!option && (following === option || fallback);
  const pick = suggestion(
    rows.filter((r) => ![r.start, r.end].includes(to.name)),
    [from.name, ...nearby.map((s) => s.name)],
  );
  return (
    <section className="trip-helper">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Sparkles size={18} />
        {t("Помощник поездки", "Сапар көмекшісі", "Trip assistant")}
        <span className="ml-auto">{open ? "−" : "+"}</span>
      </button>
      {(open || gps.active) && option && (
        <div className="gps-tools">
          {open && !gps.active && (
            <small>
              {t(
                "GPS работает в открытой вкладке. При отклонении отправим текущую точку серверу для нового поиска. Билет не изменится.",
                "GPS ашық бетте істейді. Бағыттан ауытқысаңыз, жаңа бағыт іздеу үшін орныңыз серверге жіберіледі. Билет өзгермейді.",
                "GPS runs in this tab. If off route, your position is sent to the server to replan. Your ticket stays unchanged.",
              )}
            </small>
          )}
          <button
            className="gps-start"
            type="button"
            aria-pressed={gps.active}
            onClick={gps.active ? gps.stop : gps.start}
          >
            {gps.active
              ? t("Остановить GPS", "GPS тоқтату", "Stop GPS")
              : t("GPS-навигация", "GPS навигациясы", "GPS navigation")}
          </button>
          {gps.active && (
            <div role="status" className="helper-now gps-hint">
              {gps.message}
            </div>
          )}
          {gps.active && open && <WalkSteps walk={gps.walk} t={t} />}
        </div>
      )}
      {gps.status === "rerouting" && <p role="status">{gps.message}</p>}
      {open && pick && (
        <button type="button" onClick={() => restore(pick)}>
          {t("Из истории", "Тарихтан", "From history")} · {pick.start} →{" "}
          {pick.end}
        </button>
      )}
      {open &&
        (!option ? (
          t("Выберите рейс", "Рейсті таңдаңыз", "Select a departure")
        ) : (
          <Compare {...{ trip, from, to, t }} />
        ))}
      {(open || active) && option && (
        <div className={open ? "" : "helper-mini"}>
          <Guidance
            {...{ trip, option, to, t, active }}
            toggle={() => {
              if (fallback) gps.stop();
              follow(active ? null : option);
            }}
          />
        </div>
      )}
    </section>
  );
}
