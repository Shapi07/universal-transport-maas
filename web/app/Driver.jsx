import RideChat from "./RideChat";
import { useState, useEffect, useRef } from "react";
import { RideProgress, RidePreferences } from "./TaxiDetails";
import { DriverReviews } from "./Reviews";
import { VehicleForm } from "./Safety";
import LiveRide from "./LiveRide";
import {
  CarFront,
  Pause,
  Play,
  RefreshCw,
  Clock3,
  Route,
  ArrowRight,
  Flag,
  MapPin,
  Wallet,
  MessageCircle, History, Map as MapIcon,
} from "lucide-react";
import { api, taxiState } from "./planner.mjs";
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
    const gps = navigator.geolocation;
    if (!gps) return fail();
    const opts = { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 };
    let latest,
      lastSent = 0,
      sending = false;
    const problem = (error) => {
      if (stopped) return;
      if (error.code === 1 || [401, 403].includes(error.status)) return fail();
      setStatus("retry");
    };
    async function publish() {
      if (stopped || sending || !latest) return;
      const { coords, timestamp } = latest;
      latest = null;
      const age = Math.max(0, Math.round(Date.now() - timestamp));
      if (age > 15000) return problem({});
      sending = true;
      lastSent = Date.now();
      try {
        pending = api(url, {
          lon: coords.longitude,
          lat: coords.latitude,
          accuracy: coords.accuracy,
          age_ms: age,
        });
        await pending;
        if (!stopped) setStatus("sent");
      } catch (error) {
        problem(error);
      } finally {
        sending = false;
        if (latest && !stopped) schedule(latest);
      }
    }
    function schedule(fix) {
      if (stopped) return;
      latest = fix;
      clearTimeout(timer);
      timer = setTimeout(publish, Math.max(0, lastSent + 3000 - Date.now()));
    }
    const watch = gps.watchPosition(schedule, problem, opts);
    // A stationary device may not emit watch events. Request a new fix, never replay one.
    const refresh = () => {
      if (
        !document.hidden &&
        !stopped &&
        !sending &&
        Date.now() - lastSent > 10000
      )
        gps.getCurrentPosition(schedule, problem, opts);
    };
    const heartbeat = setInterval(refresh, 12000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      stopped = true;
      gps.clearWatch(watch);
      document.removeEventListener("visibilitychange", refresh);
      clearInterval(heartbeat);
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
      <small>{t("В пути пассажир может поделиться примерным положением машины по ссылке.", "Жолаушы жолда көліктің шамамен орнын сілтемемен бөлісе алады.", "While riding the passenger can share the approximate car position via a link.")}</small>
      <small role="status">
        {status === "retry"
          ? t("Восстанавливаем GPS…", "GPS қайта қосылуда…", "Retrying GPS…")
          : status === "failed"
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
  const [sort, setSort] = useState("pickup");
  const root = useRef(null);
  const serial = useRef(0),
    reading = useRef(false),
    saving = useRef(false);
  async function update(row, state, pin) {
    if (saving.current || (!row && reading.current)) return;
    if (!row) reading.current = true;
    const seq = ++serial.current;
    if (row) {
      saving.current = true;
      B(true);
    }
    try {
      const next = !row ? await api("driver")
        : state === "shift" ? await api("driver/shift", row, "PUT")
        : await api("driver/" + row.id + "/" + state, pin ? { pin } : {});
      if (seq === serial.current) {
        set(next);
        E(false);
      }
    } catch (err) {
      if (pin && [409, 429].includes(err.status)) return err.status;
      if (seq === serial.current) {
        E(true);
        if ((row && state !== "shift") || [401, 403].includes(err.status)) set(null);
      }
    } finally {
      if (!row) reading.current = false;
      if (row) {
        saving.current = false;
        B(false);
      }
    }
  }
  useEffect(() => {
    const poll = () => {
      if (!document.hidden) update();
    };
    if (!data) poll();
    const timer = setInterval(poll, data?.active ? 3000 : 5000);
    document.addEventListener("visibilitychange", poll);
    return () => {
      serial.current++;
      reading.current = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", poll);
    };
  }, [data?.active?.id]);
  const active = data?.active;
  const offers = [...(data?.offers || [])].sort((a, b) =>
    (sort === "fare" ? b.fare - a.fare : 0) || a.pickup.localeCompare(b.pickup) || a.id - b.id);
  const kilometres = (data?.history || []).reduce((total, ride) => total + ride.km, 0);
  const pausedLabel = t("Приём на паузе", "Қабылдау тоқтатылды", "Offers paused");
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
    <section className="driver" ref={root}>
      <div className="row justify-between shift-title">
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
            <div className="income shift-summary">
              <div className="row shift-head">
                <Wallet size={20} />
                {t("За сегодня", "Бүгін", "Today")} ·{" "}
                {t("Актобе", "Ақтөбе", "Aktobe")}
                <span className="shift-status" data-paused={data.paused || error} role="status">
                  {error ? t("Нет данных", "Дерек жоқ", "Unavailable")
                    : data.paused ? t("Пауза", "Үзіліс", "Paused")
                    : t("На линии", "Желіде", "Online")}
                </span>
              </div>
              <strong>{money(data.earnings)}</strong>
              <div className="shift-counts">
                <span>{kilometres.toFixed(1)} {t("км", "км", "km")}</span>
                <span>{t("Завершено", "Аяқталған", "Completed")} · {data.history.length}</span>
                <span>{active
                  ? taxiState(t, active.state)
                  : data.paused ? pausedLabel : t("Заказы", "Тапсырыстар", "Offers") + " · " + data.offers.length}</span>
              </div>
            </div>
            <div className="shift-links" role="group" aria-label={t("Разделы смены","Ауысым бөлімдері","Shift shortcuts")}>
              {[
                [CarFront, active ? t("Заказ","Тапсырыс","Ride") : t("Заказы","Тапсырыстар","Offers"), offers.length || active ? ".ride-offer" : ".shift-control"],
                ...(active ? [
                  [MapIcon, t("Карта","Карта","Map"), ".ride-tracking"],
                  [MessageCircle, t("Чат","Чат","Chat"), ".chat-toggle"],
                ] : []),
                [History, t("История","Тарих","History"), ".shift-history"],
              ].map(([Icon, label, target]) => (
                <button key={target} onClick={() => {
                  const section = root.current?.querySelector(target);
                  if (!section) return;
                  section.focus({ preventScroll: true });
                  section.scrollIntoView({ block: "start" });
                }}>
                  <Icon size={19} aria-hidden="true" />{label}
                </button>
              ))}
            </div>
            <VehicleForm t={t} vehicle={data.vehicle} active={active} refresh={() => update()} />
            <div className="shift-control" tabIndex={-1}>
              <button className="secondary" disabled={busy} onClick={() => update({ paused: !data.paused }, "shift")}>
                {data.paused ? <Play size={17} /> : <Pause size={17} />}
                {data.paused ? t("Принимать заказы", "Тапсырыс қабылдау", "Resume offers")
                  : t("Приостановить заказы", "Үзіліс алу", "Pause offers")}
              </button>
              {user.email.endsWith("@demo.lezdezhet.test") && <small>
                {t("Общая смена для демо-заказов. Пауза действует на всех устройствах.",
                  "Демо тапсырыстарға ортақ ауысым. Үзіліс барлық құрылғыға қолданылады.",
                  "Shared demo shift. Pausing affects every device on this account.")}
              </small>}
              {data.paused && <small role="status">{active
                ? t("Завершите текущую поездку. Новые заказы на паузе.", "Ағымдағы сапарды аяқтаңыз. Жаңа тапсырыстар тоқтатылды.", "Finish this ride. New offers are paused.")
                : t("Новые заказы и уведомления о них приостановлены.", "Жаңа тапсырыстар мен олардың хабарландырулары тоқтатылды.", "New offers and their alerts are paused.")}</small>}
            </div>
            {(!data.paused || active) && <h2 role="status">
              {active
                ? taxiState(t, active.state)
                : t("Доступные заказы", "Бос тапсырыстар", "Available rides") +
                  " · " +
                  data.offers.length}
            </h2>}
            {!active && offers.length > 1 && <div className="offer-sort" role="group"
              aria-label={t("Сортировка заказов","Тапсырыстарды сұрыптау","Sort offers")}>
              {[
                ["pickup", t("Раньше подача", "Ерте келу", "Pickup first")],
                ["fare", t("Выше цена", "Қымбатырақ", "Highest fare")],
              ].map(([key, text]) => <button key={key} aria-pressed={key === sort} onClick={() => setSort(key)}>{text}</button>)}
            </div>}
            {!active && !data.paused && !data.offers.length && (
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
            {(active ? [active] : offers).map((r) => (
              <article className="job ride-offer" tabIndex={-1} data-active={!!active} key={r.id}>
                <div className="row justify-between">
                  <b>
                    {r.nanny &&
                      t("Автоняня · ", "Бала тасымалы · ", "Child ride · ")}
                    № {r.id} · {r.tariff}
                  </b>
                  <strong>{money(r.fare)}</strong>
                </div>
                <div className="ride-facts">
                  <span><Clock3 aria-hidden="true" />{t("Подача", "Келу", "Pickup")} · {r.pickup.slice(-5)}</span>
                  <span><Route aria-hidden="true" />{r.km} {t("км", "км", "km")}</span>
                  <span>≈ {r.minutes} {t("мин", "мин", "min")}</span>
                </div>
                <RidePreferences t={t} value={r.preferences} />
                {active && <RideProgress t={t} state={r.state} />}
                {active ? (
                  <>
                    <div className="row ride-start">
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
                    <div className="row ride-end">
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
                {r.nanny && ["arrived", "riding"].includes(r.state) ?
                  <ConfirmRide key={r.state} t={t} busy={busy} pickup={r.state === "arrived"}
                    label={actions[r.state][1]} submit={pin => update(r, actions[r.state][0], pin)} /> :
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => update(r, actions[r.state][0])}
                >
                  {actions[r.state][1]}
                  <ArrowRight size={18} />
                </button>}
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
            {active && <RideChat key={active.id} id={active.id} driver t={t} />}
            {active && (
              <LiveRide
                id={active.id}
                t={t}
                state={active.state}
                offline={error}
                start={active.pos}
                end={active.end}
                path={active.path}
                stops={stops}
                position={active.position}
              />
            )}
            <DriverReviews data={data} t={t} />
            <div className="job shift-history" tabIndex={-1}>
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

function ConfirmRide({ t, pickup, submit, busy, label }) {
  const [pin, input] = useState("");
  const [error, warn] = useState(null);
  async function confirm(e) {
    e.preventDefault();
    if (busy || pin.length !== 6) return;
    warn(await submit(pin));
    input("");
  }
  return <form className="nanny-code ride-safety" onSubmit={confirm}>
    <label>{pickup ? t("Код посадки от взрослого", "Ересектен отырғызу коды", "Pickup code from adult")
      : t("Код от встречающего взрослого", "Қарсы алушының коды", "Receiving adult’s code")}
      <input type="password" inputMode="numeric" autoComplete="off" maxLength={6}
        value={pin} onChange={e => input(e.target.value.replace(/[^0-9]/g, ""))} />
    </label>
    {error && <small role="alert">{error === 429
      ? t("Слишком много попыток. Подождите 5 минут.", "5 минут күтіңіз.", "Too many attempts. Wait 5 minutes.")
      : t("Проверьте код и этап поездки", "Код пен сапар кезеңін тексеріңіз", "Check the code and ride stage")}</small>}
    <button className="primary" disabled={busy || pin.length !== 6}>{label}</button>
  </form>;
}
