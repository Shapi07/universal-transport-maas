import { useEffect, useState, useMemo, useRef } from "react";
import { CarFront, LocateFixed } from "lucide-react";
import { api } from "./planner.mjs";
import { footRoute, distance } from "./walk.mjs";

export function useCars(active, user, near, graph, modal) {
  const [cars, set] = useState(null),
    [id, select] = useState(null),
    [revision, bump] = useState(0),
    [error, fail] = useState(false);
  const [availableOnly, filter] = useState(false);
  const [cheapest, sort] = useState(false);
  const enabled = active && user?.role === "PASSENGER";
  useEffect(() => {
    if (!enabled) {
      set(null);
      filter(false);
      sort(false);
      select(null);
      return;
    }
    const c = new AbortController();
    let timer;
    async function load() {
      try {
        const result = await api("cars", null, "GET", c.signal);
        if (!c.signal.aborted) {
          set((prev) =>
            JSON.stringify(prev) === JSON.stringify(result) ? prev : result,
          );
          fail(false);
        }
      } catch {
        if (!c.signal.aborted) fail(true);
      }
      if (!c.signal.aborted) timer = setTimeout(load, 15000);
    }
    load();
    return () => {
      c.abort();
      clearTimeout(timer);
    };
  }, [enabled, user?.id, revision, modal]);
  const list = useMemo(
    () =>
      (cars || [])
        .filter(c => !availableOnly || c.available)
        .map((c) => ({
          ...c,
          meters: near ? Math.round(distance(near, c.pos)) : null,
        }))
        .sort(
          (a, b) =>
            Number(b.available) - Number(a.available) ||
            (cheapest ? a.price - b.price : 0) || a.meters - b.meters,
        ),
    [cars, near, availableOnly, cheapest],
  );
  const selected = list.find((c) => c.id === id) ?? list[0];
  const walk = useMemo(
    () =>
      near && graph?.length && selected
        ? footRoute(graph, near, selected.pos)
        : null,
    [near, graph, selected],
  );
  return {
    list,
    selected,
    select,
    walk,
    error,
    total: cars?.length ?? 0,
    availableOnly, cheapest,
    filterAvailable(value) { select(null); filter(value); },
    sortByPrice(value) { select(null); sort(value); },
    loaded: !!cars,
    reload: () => bump((x) => x + 1),
  };
}

export function CarPlanner({
  t,
  state,
  near,
  locate,
  locating,
  gpsError,
  user,
  run,
  open,
  busy,
  accuracy,
}) {
  const { selected: car, list, walk, select, error, loaded, reload } = state;
  const retry = useRef(null);
  if (!user)
    return (
      <button className="primary" onClick={() => open("auth")}>
        {t(
          "Войти для выбора авто",
          "Көлік таңдау үшін кіру",
          "Sign in to select a car",
        )}
      </button>
    );
  if (user.role !== "PASSENGER")
    return (
      <p>
        {t(
          "Доступно пассажирам",
          "Жолаушыларға арналған",
          "Passenger accounts only",
        )}
      </p>
    );
  function rent() {
    run(async () => {
      if (retry.current?.car_id !== car.id || retry.current.expected_total !== car.price)
        retry.current = {
          car_id: car.id,
          checkout_id: crypto.randomUUID(),
          expected_total: car.price,
        };
      try {
        await api("cars", retry.current);
        retry.current = null;
        open("passes");
      } finally {
        reload();
      }
    });
  }
  return (
    <>
      <div className="stack">
        <button
          className="secondary"
          disabled={locating}
          onClick={() => {
            state.sortByPrice(false);
            locate();
          }}
        >
          <LocateFixed />
          {locating
            ? "…"
            : t("Ближайшее авто", "Ең жақын көлік", "Nearest car")}
        </button>
        {loaded && (
          <div className="ride-prefs car-filters">
            <button type="button" aria-pressed={state.availableOnly}
              onClick={() => state.filterAvailable(!state.availableOnly)}>
              {t("Только свободные", "Тек бос көліктер", "Available only")}
            </button>
            <button type="button" aria-pressed={state.cheapest}
              onClick={() => state.sortByPrice(!state.cheapest)}>
              {t("Сначала дешевле", "Алдымен арзанырақ", "Lowest price first")}
            </button>
            {!list.length && <small role="status">{t(
              "Нет свободных машин. Проверяем каждые 15 секунд.",
              "Бос көлік жоқ. Әр 15 секунд сайын тексереміз.",
              "No cars available. Checking every 15 seconds.",
            )}</small>}
          </div>
        )}
        {error && (
          <button className="secondary" onClick={reload}>
            {t("Обновить парк", "Тізімді жаңарту", "Retry fleet")}
          </button>
        )}
        {gpsError && (
          <small role="status">
            {t(
              "Геолокация недоступна. Выберите авто на карте.",
              "Геолокация қолжетімсіз. Картадан таңдаңыз.",
              "Location unavailable. Select a car on the map.",
            )}
          </small>
        )}
        {car && (
          <section
            className="stack rounded-2xl bg-[var(--pale)] p-4 car-choice"
            aria-live="polite"
          >
            <strong>
              <CarFront className="inline mr-2" />
              {car.model} · {car.id}
            </strong>
            <span>
              {car.station} · {car.seats} {t("мест", "орын", "seats")}
            </span>
            {near && (
              <small>
                {walk ? (
                  <span className="car-walk">
                    {t("Пешком", "Жаяу", "Walk")} · {walk.meters}{" "}
                    {t("м", "м", "m")} · {walk.minutes} {t("мин", "мин", "min")}
                  </span>
                ) : (
                  <>
                    {car.meters}{" "}
                    {t(
                      "м по прямой · пеший путь недоступен",
                      "м тікелей · жаяу жол жоқ",
                      "m straight line · no walking route",
                    )}
                  </>
                )}{" "}
                {accuracy > 0 && " · GPS ±" + accuracy + " m"}
              </small>
            )}
            <small>
              {t(
                "Демо · 1 час с момента брони. Возврат на эту же парковку.",
                "Демо · брондаудан бастап 1 сағат. Осы тұраққа қайтарыңыз.",
                "Demo · 1 hour from booking. Return to this station.",
              )}
            </small>
            <button
              className="primary"
              disabled={!car.available || busy || error}
              onClick={rent}
            >
              {car.available
                ? t("Арендовать", "Жалға алу", "Rent") +
                  " · " +
                  car.price +
                  " ₸"
                : t("Занято", "Бос емес", "In use")}
            </button>
          </section>
        )}
      </div>
      {loaded && (
        <div className="results stack car-list">
          <strong>
            {t("Свободно", "Бос", "Available")} ·{" "}
            {list.filter((c) => c.available).length} / {state.total}
          </strong>
          {near && !state.cheapest && (
            <small>
              {t(
                "По расстоянию по прямой",
                "Тікелей қашықтық бойынша",
                "By straight-line distance",
              )}
            </small>
          )}
          {list.map((c) => (
            <button
              key={c.id}
              className="secondary"
              aria-pressed={car?.id === c.id}
              onClick={() => select(c.id)}
            >
              <span>
                {c.model} · {c.id} · {c.price} ₸
                <br />
                <small>
                  {c.station} {near && " · " + c.meters + " m"}{" "}
                  {!c.available && t("Занято", "Бос емес", "In use")}
                </small>
              </span>
            </button>
          ))}
        </div>
      )}
    </>
  );
}
