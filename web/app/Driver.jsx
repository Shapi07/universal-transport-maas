import { useState, useEffect, useRef, useMemo } from "react";
import dynamic from "next/dynamic";
import {
  CarFront,
  RefreshCw,
  ArrowRight,
  Flag,
  MapPin,
  Wallet,
} from "lucide-react";
import { api, taxiState } from "./planner.mjs";
const MapView = dynamic(() => import("./Map"), { ssr: false });
const geo = {};

function ShareLocation({ id, t }) {
  const [sharing, setSharing] = useState(false);
  const [status, setStatus] = useState("idle");
  useEffect(() => {
    if (!sharing) return;
    let stopped = false,
      timer,
      pending;
    const url = "driver/" + id + "/location";
    const fail = () => {
      if (!stopped) {
        setStatus("failed");
        setSharing(false);
      }
    };
    function read() {
      if (stopped) return;
      if (!navigator.geolocation) return fail();
      navigator.geolocation.getCurrentPosition(
        ({ coords }) => {
          if (stopped) return;
          pending = api(url, {
            lon: coords.longitude,
            lat: coords.latitude,
            accuracy: coords.accuracy,
          });
          pending.then(() => {
            if (!stopped) {
              setStatus("sent");
              timer = setTimeout(read, 8000);
            }
          }, fail);
        },
        fail,
        { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 },
      );
    }
    read();
    return () => {
      stopped = true;
      clearTimeout(timer);
      Promise.resolve(pending)
        .catch(() => {})
        .then(() => api(url, {}))
        .catch(() => {});
    };
  }, [sharing, id]);
  return (
    <div className="share-location">
      <small>
        {t(
          "Позицию увидит пассажир заказа. Для общего демо используйте тестовые координаты.",
          "Орныңызды жолаушы көреді. Демо үшін сынақ координаттарын пайдаланыңыз.",
          "The passenger can see your location. Use test coordinates on shared demo accounts.",
        )}
      </small>
      <button
        className="secondary"
        aria-pressed={sharing}
        onClick={() => {
          setStatus("idle");
          setSharing(!sharing);
        }}
      >
        {sharing
          ? t("Остановить передачу", "Бөлісуді тоқтату", "Stop sharing")
          : t("Передавать геопозицию", "Орныммен бөлісу", "Share location")}
      </button>
      <small role="status">
        {status === "failed"
          ? t(
              "Нет связи или доступа к GPS",
              "Байланыс немесе GPS жоқ",
              "Connection or GPS unavailable",
            )
          : sharing
            ? status === "sent"
              ? t("GPS передан", "GPS жіберілді", "GPS shared")
              : t("Определяем…", "Ізделуде…", "Locating…")
            : null}
      </small>
    </div>
  );
}
export default function Driver({ t, user }) {
  const [data, set] = useState(null),
    [busy, B] = useState(false),
    [error, E] = useState(false);
  const serial = useRef(0),
    saving = useRef(false);
  async function update(row, state) {
    if (saving.current) return;
    const seq = ++serial.current;
    if (row) {
      saving.current = true;
      B(true);
    }
    try {
      const next = await (row
        ? api("driver/" + row.id + "/" + state, {})
        : api("driver"));
      if (seq === serial.current) {
        set(next);
        E(false);
      }
    } catch {
      if (seq === serial.current) {
        E(true);
        set(null);
      }
    } finally {
      if (row) {
        saving.current = false;
        B(false);
      }
    }
  }
  useEffect(() => {
    update();
    const poll = () => {
      if (!document.hidden) update();
    };
    const timer = setInterval(poll, 5000);
    document.addEventListener("visibilitychange", poll);
    return () => {
      serial.current++;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", poll);
    };
  }, []);
  const active = data?.active;
  const pickup = t("Точка подачи", "Алып кету орны", "Pickup pin");
  const dropoff = t("Точка назначения", "Баратын жер", "Destination pin");
  const stops = active && [
    ["Точка подачи", "Алып кету орны", "Pickup pin"].includes(active.origin)
      ? pickup
      : active.origin,
    ["Точка назначения", "Баратын жер", "Destination pin"].includes(
      active.destination,
    )
      ? dropoff
      : active.destination,
  ];
  const trip = useMemo(
    () =>
      active
        ? {
            dispatch: true,
            legs: [
              {
                number: "TAXI",
                points: [active.pos, active.end],
                path: active.path,
                stops,
              },
            ],
          }
        : null,
    [active?.id, pickup, dropoff],
  );
  const actions = {
    waiting: [
      "accepted",
      t("Принять заказ", "Тапсырысты қабылдау", "Accept ride"),
    ],
    accepted: ["arrived", t("Я на месте", "Мен келдім", "I've arrived")],
    arrived: ["riding", t("Начать поездку", "Сапарды бастау", "Start ride")],
    riding: [
      "completed",
      t("Завершить поездку", "Сапарды аяқтау", "Finish ride"),
    ],
  };
  const money = (n) => n.toLocaleString("ru-RU") + " ₸";
  return (
    <section className="driver">
      <div className="row justify-between">
        <div>
          <small>
            {t("Водитель", "Жүргізуші", "Driver")} · {user.name}
          </small>
          <h1>{t("Моя смена", "Менің ауысымым", "My shift")}</h1>
        </div>
        <button
          className="secondary"
          disabled={busy}
          aria-label={t("Обновить", "Жаңарту", "Refresh")}
          onClick={() => update()}
        >
          <RefreshCw size={19} />
        </button>
      </div>
      {error && (
        <p role="alert">
          {t(
            "Не удалось обновить заказ. Проверьте список.",
            "Тізімді жаңартыңыз.",
            "Could not update. Refresh the list.",
          )}
        </p>
      )}
      {!data && !error && <p role="status">…</p>}
      {data && (
        <div className="dispatch">
          <div className="stack">
            <div className="income">
              <div className="row">
                <Wallet size={20} />
                {t("За сегодня", "Бүгін", "Today")} ·{" "}
                {t("Актобе", "Ақтөбе", "Aktobe")}
              </div>
              <strong>{money(data.earnings)}</strong>
              <span>
                {t("Завершено", "Аяқталған", "Completed")} ·{" "}
                {data.history.length}
              </span>
            </div>
            <h2 role="status">
              {active
                ? taxiState(t, active.state)
                : t("Доступные заказы", "Бос тапсырыстар", "Available rides") +
                  " · " +
                  data.offers.length}
            </h2>
            {!active && !data.offers.length && (
              <div className="job">
                <CarFront />
                <p>
                  {t(
                    "Ждём заказ такси. Список обновляется автоматически.",
                    "Тапсырыс күтілуде. Тізім автоматты түрде жаңарады.",
                    "Waiting for rides. This list refreshes automatically.",
                  )}
                </p>
              </div>
            )}
            {(active ? [active] : data.offers).map((r) => (
              <article className="job" key={r.id}>
                <div className="row justify-between">
                  <b>
                    № {r.id} · {r.tariff}
                  </b>
                  <strong>{money(r.fare)}</strong>
                </div>
                <p>
                  {r.pickup.slice(-5)} · {r.km} {t("км", "км", "km")}
                </p>
                {active ? (
                  <>
                    <div className="row">
                      <MapPin size={18} />
                      {stops[0]}{" "}
                      {r.entrance &&
                        " · " +
                          t("Подъезд", "Кіреберіс", "Entrance") +
                          " " +
                          r.entrance}
                    </div>
                    <small>
                      {r.pos[1].toFixed(5)}, {r.pos[0].toFixed(5)}
                    </small>
                    <div className="row">
                      <Flag size={18} />
                      {stops[1]}{" "}
                      {r.dropoff_entrance &&
                        " · " +
                          t("Вход", "Кіреберіс", "Door") +
                          " " +
                          r.dropoff_entrance}
                    </div>
                    <ShareLocation id={r.id} t={t} />
                  </>
                ) : (
                  <small>
                    {t(
                      "Точный адрес откроется после принятия",
                      "Мекенжай қабылдағаннан кейін ашылады",
                      "Address revealed after acceptance",
                    )}
                  </small>
                )}
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => update(r, actions[r.state][0])}
                >
                  {actions[r.state][1]}
                  <ArrowRight size={18} />
                </button>
              </article>
            ))}
            <small>
              {t(
                "Демо · Сумма до вычета расходов",
                "Демо · Шығынға дейінгі сома",
                "Demo · Gross fares before expenses",
              )}
            </small>
          </div>
          <div className="stack">
            {trip && <MapView t={t} trip={trip} mode={1} geo={geo} />}
            <div className="job">
              <h2>
                {t("Поездки за сегодня", "Бүгінгі сапарлар", "Today's rides")}
              </h2>
              {!data.history.length && (
                <p>
                  {t(
                    "Завершённых поездок пока нет",
                    "Аяқталған сапарлар жоқ",
                    "No completed rides yet",
                  )}
                </p>
              )}
              {data.history.map((r) => (
                <div key={r.id} className="row justify-between">
                  <span>
                    № {r.id} · {r.finished.slice(-5)} · {r.km}{" "}
                    {t("км", "км", "km")}
                  </span>
                  <b>{money(r.fare)}</b>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
