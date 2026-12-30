import { useEffect, useMemo, useRef, useState } from "react";
import { rideProgress, advance, itinerary, validFix, fixTime } from "./navigation.mjs";
import { distance, footRoute } from "./walk.mjs";

export function useNavigation({
  option,
  enabled,
  loading,
  trip,
  geo,
  to,
  from,
  owner,
  network,
  t,
  reroute,
  clearNearby,
}) {
  const [session, set] = useState(null);
  const [fix, update] = useState(null);
  const [status, report] = useState("");
  const [follow, center] = useState(true);
  const pending = useRef(null);
  const active =
    !!option && session?.option === option && session.owner === owner;
  const route = useMemo(
    () => (active && geo ? itinerary(trip, geo, to.pos) : null),
    [active, trip, geo, to],
  );
  function stop() {
    pending.current = null;
    set(null);
    update(null);
    report("");
  }
  function start() {
    clearNearby();
    center(true);
    set({ option, owner });
    update(null);
    report("waiting");
  }
  useEffect(() => {
    const job = pending.current;
    if (
      enabled &&
      job &&
      job.from === from &&
      job.owner === owner &&
      job.to === to
    ) {
      if (option && option !== job.old) {
        pending.current = null;
        set({ option, owner });
        report("waiting");
      } else if (!option && !loading) {
        // No alternatives: the planner shows its normal error or empty state.
        stop();
      }
    } else if (!active) stop();
  }, [option, owner, from, to, enabled, loading]);
  const finished = fix?.phase === "done" || fix?.phase === "unknown";
  useEffect(() => {
    if (!route || finished) return;
    const gps = navigator.geolocation;
    if (!gps) {
      report("denied");
      return;
    }
    let id,
      stale,
      previous = null,
      last = 0,
      generation = 0;
    function pause() {
      generation++;
      if (id !== undefined) gps.clearWatch(id);
      id = undefined;
      clearTimeout(stale);
    }
    function resume() {
      pause();
      if (previous) {
        previous = { ...previous, since: null, misses: 0 };
        report("waiting");
        last = 0;
      }
      if (document.hidden) return;
      const token = generation;
      function weak() {
        if (token !== generation) return;
        if (previous) previous = { ...previous, since: null, misses: 0 };
        clearTimeout(stale);
        stale = undefined;
        report("weak");
      }
      id = gps.watchPosition(
        (p) => {
          if (token !== generation) return;
          const time = fixTime(p.timestamp);
          if (time < last) return;
          if (!validFix(p, Date.now())) return weak();
          const pos = [p.coords.longitude, p.coords.latitude];
          if (
            previous && stale &&
            time - last < 4000 &&
            distance(pos, previous.pos) < 12
          )
            return;
          last = time;
          clearTimeout(stale);
          stale = setTimeout(weak, 30000);
          previous = advance(route, previous, pos, last);
          if (previous.reroute) {
            pause();
            const origin = {
              name: t("Моё местоположение", "Менің орным", "My location"),
              pos,
            };
            pending.current = { from: origin, old: option, to, owner };
            set(null);
            update(null);
            report("rerouting");
            reroute(origin);
            return;
          }
          report("");
          update(previous);
          if (previous.phase === "done" || previous.phase === "unknown")
            pause();
        },
        (e) => {
          if (token !== generation) return;
          if (e.code === 1) {
            pause();
            report("denied");
          } else weak();
        },
        { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 },
      );
    }
    resume();
    document.addEventListener("visibilitychange", resume);
    return () => {
      pause();
      document.removeEventListener("visibilitychange", resume);
    };
  }, [route, finished]);
  const walk = useMemo(
    () =>
      fix?.target && network?.length
        ? footRoute(network, fix.pos, fix.target)
        : null,
    [network, fix],
  );
  const live = active && fix && !status ? fix : null;
  const line = route?.legs?.[live?.leg];
  const progress = rideProgress(route, live);
  function detail() {
    if (!progress || live.phase === "done") return "";
    if (live.phase !== "ride") {
      if (!walk?.meters) return "";
      return "≈ " + Math.ceil(walk.meters / 75) + t(" мин пешком", " мин жаяу", " min walk");
    }
    if (live.left <= 2 && progress.nextBus)
      return t("Пересадка на №", "Ауысу №", "Change to №") + progress.nextBus;
    if (live.left <= 2) return t("Последний автобус", "Соңғы автобус", "Final bus leg");
    return t("Выход", "Түсу", "Get off") + " · " + line.stops.at(-1) +
      " · " + live.left + t(" ост.", " аялд.", " stops");
  }
  function message() {
    if (status === "denied")
      return t(
        "Нет доступа к GPS. Разрешите геолокацию и повторите.",
        "GPS рұқсатын беріп, қайталаңыз.",
        "Allow location access and retry.",
      );
    if (status === "weak")
      return t(
        "Нет точного сигнала GPS",
        "GPS сигналы әлсіз",
        "Waiting for accurate GPS",
      );
    if (status === "rerouting")
      return t(
        "Отклонение · ищем новый маршрут",
        "Жаңа бағыт ізделуде",
        "Off route · finding a new route",
      );
    if (!live)
      return t("Определяем положение…", "Орын анықталуда…", "Locating…");
    if (live.phase === "unknown")
      return t(
        "Нет координат остановки",
        "Аялдама координаттары жоқ",
        "Stop coordinates unavailable",
      );
    if (live.phase === "done")
      return t("Вы у цели", "Мақсатқа жеттіңіз", "Destination reached");
    if (live.phase === "ride") {
      const exit = live.left <= 2;
      return (
        "№" +
        line.number +
        " · " +
        (exit
          ? t("Готовьтесь выйти", "Түсуге дайындалыңыз", "Prepare to get off") +
            " · " +
            line.stops.at(-1) +
            " · " +
            t("Осталось остановок", "Қалған аялдама", "Stops left") +
            ": " +
            live.left
          : t("Следующая", "Келесі", "Next") +
            ": " +
            line.stops[live.index + 1])
      );
    }
    const label =
      live.phase === "exit"
        ? to.name
        : "№" + line.number + " · " + line.stops[0];
    const action =
      live.phase === "transfer"
        ? t("Пересадка", "Ауысу", "Transfer")
        : t("Пешком", "Жаяу", "Walk");
    if (!live.target) return label;
    return (
      action +
      " → " +
      label +
      " · " +
      (walk
        ? walk.meters
        : t("по прямой ", "тікелей ", "straight line ") +
          Math.round(distance(live.pos, live.target))) +
      " " +
      t("м", "м", "m")
    );
  }
  return {
    active,
    start,
    stop,
    follow,
    center,
    live,
    walk: live ? walk : null,
    message: message(),
    detail: detail(),
    progress,
    status,
  };
}
