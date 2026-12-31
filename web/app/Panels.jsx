import Support from "./Support";
import RideChat from "./RideChat";
import { MessagesSquare, ChartColumn, Users, ShieldCheck, History, ScanLine, Settings2, TriangleAlert, Clock3 } from "lucide-react";
import { Fleet, CarKey } from "./Cars";
import { BenefitQueue } from "./Benefits";
import { FareSaving } from "./Fares";
import { DriverScore, ReviewForm } from "./Reviews";
import { RideProgress, RidePreferences } from "./TaxiDetails";
import { Safety } from "./Safety";
import LiveRide from "./LiveRide";
import { useState } from "react";
import { taxiState } from "./planner.mjs";
import { Timeline, TripStatus } from "./TripUpdates";
import { filterRoutes, tripProgress } from "./planner.mjs";
import { expiry } from "./offline.mjs";
import Directory from "./Directory.jsx";
import SavePass from "./SavePass";
import { api, local, utc, departure } from "./planner.mjs";
import useData from "./useData";
import dynamic from "next/dynamic";

const Incidents = dynamic(() => import("./Incidents"));

export function Board({ t }) {
  const [routes, reload, status] = useData("city/routes");
  const [query, setQuery] = useState("");
  const [selected, select] = useState("");
  const matches = filterRoutes(routes || [], query);
  const current = matches.find((r) => r.number === selected) || matches[0];
  const label = t(
    "Номер автобуса или остановка",
    "Автобус нөмірі немесе аялдама",
    "Bus number or stop",
  );
  return (
    <div className="stack">
      <input
        type="search"
        className="route-filter"
        aria-label={label}
        placeholder={label}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      {status}
      {!routes && (
        <button onClick={reload}>{t("Обновить", "Жаңарту", "Refresh")}</button>
      )}
      <div className="chips">
        {matches.map((r) => (
          <button
            key={r.number}
            aria-pressed={current === r}
            onClick={() => select(r.number)}
          >
            № {r.number}
          </button>
        ))}
      </div>
      {current ? (
        <Arrivals key={current.number} n={current.number} t={t} />
      ) : (
        routes && (
          <p role="status">
            {t("Маршруты не найдены", "Бағыттар табылмады", "No routes found")}
          </p>
        )
      )}
    </div>
  );
}
function Arrivals({ n, t }) {
  const [data, refresh, status] = useData("city/arrivals?number=" + n);
  return (
    <div className="stack">
      {status}
      {data && (
        <>
          <p>
            {data.service.first} – {data.service.last} ·{" "}
            {!data.service.synthetic && data.service.low + "–"}
            {data.service.high} {t("мин", "мин", "min")} ·{" "}
            <a href={data.service.source}>
              {["51", "51А"].includes(n)
                ? t("Открыть 2ГИС", "2GIS ашу", "Open 2GIS")
                : data.service.synthetic
                  ? "Bustime"
                  : "24kz"}
            </a>
          </p>
          <p className="note">
            {t(
              "Расчётные прибытия по времени Актобе. Конечные могут отличаться.",
              "Ақтөбе уақытымен болжамды келу",
              "Estimated arrivals · Aktobe time",
            )}
          </p>
          {data.service.synthetic && (
            <p className="note">
              {t(
                "Демоинтервал. Реальные рейсы уточняйте у перевозчика.",
                "Демо аралық. Кестені тасымалдаушыдан тексеріңіз.",
                "Simulated frequency. Check with the operator.",
              )}
            </p>
          )}
          {["51", "51А"].includes(n) && (
            <div className="route-reference">
              <b>
                № {n} ·{" "}
                {n === "51"
                  ? t(
                      "В приложении доступно одно направление",
                      "Қолданбада бір бағыт бар",
                      "One direction available in the app",
                    )
                  : t("Кольцевой", "Айналма", "Loop")}
              </b>
              <p>
                {data.stops[0].name} → {n === "51А" ? "Керуен сити → " : ""}
                {data.stops.at(-1).name}
              </p>
              {n === "51" && (
                <p>
                  {t(
                    "Обратный путь в исследовании 2025 года",
                    "2025 жылғы зерттеудегі кері бағыт",
                    "Return direction in a 2025 study",
                  )}{" "}
                  · {data.stops.at(-1).name} → {data.stops[0].name}.{" "}
                  {t(
                    "Остановки уточняются. Бронирование недоступно.",
                    "Аялдамалар нақтылануда. Брондау қолжетімсіз.",
                    "Stops pending verification. Booking unavailable.",
                  )}{" "}
                  <a
                    href="https://vestnik.arsu.kz/index.php/hab/article/download/629/528/2919#page=3"
                    target="_blank"
                    rel="noreferrer"
                  >
                    {t("Источник", "Дереккөз", "Source")} ↗
                  </a>
                </p>
              )}
            </div>
          )}
          {data.stops.map((s, i) => (
            <div className="arrival" key={i}>
              <b>
                {i + 1}. {s.name}
              </b>
              {s.times.map((x) => (
                <span key={x}>
                  {x.slice(-5)}
                  <small>
                    {x.slice(8, 10)}.{x.slice(5, 7)}
                  </small>
                </span>
              ))}
            </div>
          ))}
          <button className="secondary" onClick={refresh}>
            {t("Обновить", "Жаңарту", "Refresh")}
          </button>
        </>
      )}
    </div>
  );
}
function RideTracking({ b, t, offline }) {
  const tracking = b.taxi_tracking;
  const leg = b.legs[0].route_segment;
  return (
    <LiveRide
      id={b.id}
      t={t}
      state={b.taxi_status}
      offline={offline}
      start={b.taxi_pickup.pos}
      stops={[leg.origin, leg.destination]}
      rating={b.driver_rating}
      {...tracking}
    />
  );
}
export function Passes({ t, run, busy, user, trips }) {
  const { rows, refresh, updated, offline } = trips;
  const [help, toggleHelp] = useState(false);
  const now = Date.now();
  const status = (
    <>
      <div className="row justify-between">
        <small>
          {t(
            "По расписанию · Актобе",
            "Кесте бойынша · Ақтөбе",
            "Schedule · Aktobe",
          )}{" "}
          {updated && local(new Date(updated)).slice(-5)}
        </small>
        <button className="secondary" onClick={refresh}>
          {t("Обновить", "Жаңарту", "Refresh")}
        </button>
      </div>
      {offline ? (
        <p role="alert">
          {t(
            "Нет обновлений. Данные могут устареть.",
            "Деректер ескірген болуы мүмкін.",
            "Updates unavailable. Data may be stale.",
          )}
        </p>
      ) : (
        !rows && <p>…</p>
      )}
    </>
  );
  return (
    <div className="stack">
      {status}
      {user.role === "PASSENGER" && !offline && <details className="help-entry" onToggle={e => toggleHelp(e.currentTarget.open)}>
        <summary><MessagesSquare size={20} />{t("Поддержка и возвраты", "Қолдау және қайтарымдар", "Support and refunds")}</summary>
        <Support key={user.id} t={t} visible={help} trips={rows || []} />
      </details>}
      {user.role === "PASSENGER" && (
        <Fleet
          key={rows
            ?.filter((x) => x.car)
            .map((x) => x.id + x.car.state)
            .join()}
          t={t}
          run={run}
          busy={busy}
          refresh={refresh}
        />
      )}
      {rows?.length === 0 && (
        <p>{t("Билетов пока нет", "Билет жоқ", "No passes yet")}</p>
      )}
      {rows?.map((b) => {
        const progress = tripProgress(b, now);
        const current =
          ["confirmed", "rescheduled"].includes(b.status.toLowerCase()) &&
          b.legs.some((l) => +utc(l.arrival_time) > now);
        const paid = b.receipt;
        return (
          <article className="pass stack" key={b.id}>
            <div className="pass-strip">
              <div>
                <small>LezdeZheT · {t("Билет", "Билет", "Pass")}</small>
                <strong>{b.booking_reference}</strong>
              </div>
              <b>{b.total_price} ₸</b>
            </div>
            {b.discount && (
              <FareSaving
                t={t}
                tier={b.discount.tier}
                saved={b.discount.saved_cents / 100}
              />
            )}
            {b.taxi_pickup && (
              <small>
                {t("Подача", "Алып кету", "Pickup")} ·{" "}
                {b.taxi_pickup.pos
                  .slice()
                  .reverse()
                  .map((x) => x.toFixed(5))
                  .join(", ")}{" "}
                {b.taxi_pickup.entrance &&
                  " · " +
                    t("Подъезд", "Кіреберіс", "Entrance") +
                    " " +
                    b.taxi_pickup.entrance}
              </small>
            )}
            {b.nanny && (
              <strong>{t("Автоняня", "Бала тасымалы", "Child ride")}</strong>
            )}
            {b.car ? (
              <CarKey t={t} b={b} busy={busy} run={run} refresh={refresh} />
            ) : b.taxi_status ? (
              <p className="taxi-state" role="status">
                {taxiState(t, b.taxi_status)} · {b.legs[0].route_segment.origin}{" "}
                → {b.legs[0].route_segment.destination}
              </p>
            ) : (
              <>
                <TripStatus t={t} b={b} progress={progress} />
                <Timeline t={t} b={b} progress={progress} />
              </>
            )}
            {b.taxi_status && <>
              <RideProgress t={t} state={b.taxi_status} />
              <RidePreferences t={t} value={b.taxi_preferences} />
            </>}
            {b.dropoff_entrance && (
              <small>
                {t("Вход у финиша", "Межедегі кіреберіс", "Drop-off entrance")}{" "}
                · {b.dropoff_entrance}
              </small>
            )}
            {b.driver_rating && !b.taxi_tracking && <DriverScore rating={b.driver_rating} t={t} />}
            {b.taxi_status === "completed" && user.role === "PASSENGER" && (
              <ReviewForm b={b} t={t} busy={busy} run={run} refresh={refresh} />
            )}
            {user.role === "PASSENGER" && ["waiting","accepted","arrived","riding","completed"].includes(b.taxi_status) &&
              <Safety key={user.id} b={b} user={user} t={t} offline={offline} />}
            {b.taxi_tracking && user.role === "PASSENGER" && (
              <RideChat key={user.id + ":" + b.id} id={b.id} t={t} />
            )}
            {b.taxi_tracking && <RideTracking b={b} t={t} offline={offline} />}
            {paid?.refund_cents != null && (
              <p>
                {t("Возврат", "Қайтарым", "Refund")} · {paid.refund_cents / 100}{" "}
                ₸
              </p>
            )}
            {expiry(b, now) > now && (
              <>
                <SavePass b={b} t={t} offline={offline} />
                <small>
                  {t(
                    "Демо-QR. Недействителен для проезда.",
                    "Жол жүруге жарамсыз",
                    "Demo QR. Not valid for travel.",
                  )}
                </small>
                <details>
                  <summary>
                    {t("Код билета", "Билет коды", "Pass code")}
                  </summary>
                  <code>{b.qr_code_payload}</code>
                </details>
              </>
            )}
            {(b.car
              ? b.car.state === "reserved"
              : b.taxi_status
                ? ["waiting", "accepted", "arrived", "expired"].includes(
                    b.taxi_status,
                  )
                : current &&
                  utc(b.legs[0].scheduled_pickup_time) > new Date()) && (
              <details>
                <summary>
                  {t("Отменить билет", "Билетті қайтару", "Cancel ticket")}
                </summary>
                <p>
                  {user.role === "ADMIN" || b.car || b.taxi_status
                    ? "100%"
                    : "≥24h · 100% / 2–24h · 50% / <2h · 0%"}
                </p>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await api("bookings/" + b.id + "/cancel", {});
                      refresh();
                    })
                  }
                >
                  {t("Подтвердить отмену", "Растау", "Confirm cancellation")}
                </button>
              </details>
            )}
          </article>
        );
      })}
    </div>
  );
}
const auditActions = {
  safety_boarded: ["Пассажир подтвердил посадку", "Жолаушы отыруды растады", "Passenger confirmed boarding"],
  safety_vehicle: ["Машина не совпадает", "Көлік сәйкес емес", "Vehicle mismatch"],
  safety_driver: ["Жалоба на водителя", "Жүргізушіге шағым", "Driver complaint"],
  safety_support: ["Запрос поддержки", "Көмек сұрауы", "Support request"],
  nanny_pin_locked: ["Код временно заблокирован", "Код уақытша бұғатталды", "Code temporarily locked"],
  nanny_pin_pickup: ["Посадка подтверждена", "Отырғызу расталды", "Pickup confirmed"],
  nanny_pin_handoff: ["Передача подтверждена", "Тапсыру расталды", "Handoff confirmed"],
  nanny_approve: ["Допуск к автоняне выдан", "Бала тасымалына рұқсат берілді", "Child ride access granted"],
  nanny_revoke: ["Допуск к автоняне отозван", "Бала тасымалына рұқсат қайтарылды", "Child ride access revoked"],
  benefit_request: ["Заявка на льготу", "Жеңілдікке өтініш", "Benefit requested"],
  benefit_approve: ["Льгота одобрена", "Жеңілдік мақұлданды", "Benefit approved"],
  benefit_reject: ["В льготе отказано", "Өтініш қабылданбады", "Benefit rejected"],
  benefit_revoke: ["Льгота отозвана", "Жеңілдік жойылды", "Benefit revoked"],
  role_changed: ["Роль изменена", "Рөл өзгерді", "Role changed"],
  suspension_changed: ["Статус блокировки изменён", "Бұғаттау күйі өзгерді", "Suspension changed"],
  departure_assignments_changed: ["Назначения рейсов изменены", "Рейстер өзгерді", "Assignments updated"],
  connection_recovered: ["Пересадка восстановлена", "Ауысу қалпына келтірілді", "Connection restored"],
  forced_refund: ["Возврат администратором", "Әкімші қайтарды", "Admin refund"],
  passenger_refund: ["Возврат пассажиром", "Жолаушы қайтарды", "Passenger refund"],
  qr_validation: ["Проверка QR", "QR тексеру", "QR validation"],
  departure_cancelled: ["Рейс отменён", "Рейс тоқтатылды", "Departure cancelled"],
  delay_reported: ["Зарегистрирована задержка", "Кідіріс тіркелді", "Delay reported"],
  fare_changed: ["Тариф изменён", "Тариф өзгерді", "Fare changed"],
  capacity_changed: ["Вместимость изменена", "Орын саны өзгерді", "Capacity changed"],
  car_unlock: ["Автомобиль открыт", "Көлік ашылды", "Car unlocked"],
  car_lock: ["Автомобиль закрыт", "Көлік жабылды", "Car locked"],
  car_finish: ["Аренда завершена", "Жалдау аяқталды", "Rental ended"],
};

function auditLabel(t, action) {
  if (action.startsWith("taxi_")) return taxiState(t, action.slice(5));
  return auditActions[action] ? t(...auditActions[action]) : action;
}

export function Staff({ user, t, busy, run, open, themeButton }) {
  const admin = user.role === "ADMIN";
  const [rows, refresh, status] = useData(
    admin ? "admin/accounts" : "operator/segments",
  );
  const [benefits, refreshBenefits, benefitStatus] = useData(
    admin ? "admin/benefits" : null,
  );
  const [extra, reloadLog, auditStatus] = useData(admin ? "admin/audit" : null);
  const [id, I] = useState(0),
    [msg, M] = useState("");
  const [section, selectSection] = useState(0);
  const tabs = admin ? [
    [Users, t("Аккаунты", "Тіркелгілер", "Accounts")],
    [ShieldCheck, t("Льготы", "Жеңілдіктер", "Benefits")],
    [History, t("Журнал", "Журнал", "Audit")],
    [TriangleAlert, t("Поездки", "Сапарлар", "Trips")],
    [MessagesSquare, t("Поддержка", "Қолдау", "Support")],
  ] : [
    [ScanLine, t("Билеты", "Билеттер", "Tickets")],
    [Settings2, t("Тариф", "Тариф", "Fare")],
    [TriangleAlert, t("Сбои", "Іркілістер", "Disruptions")],
  ];
  const metrics = rows && (admin ? [
    [t("Всего", "Барлығы", "Total"), rows.length],
    [t("Пассажиры", "Жолаушылар", "Passengers"), rows.filter(r => r.user.role === "PASSENGER").length],
    [t("Блокировки", "Бұғатталған", "Suspended"), rows.filter(r => r.suspended).length],
  ] : [
    [t("Рейсы", "Рейстер", "Departures"), rows.length],
    [t("Задержки", "Кідірістер", "Delayed"), rows.filter(r => r.status === "DELAYED").length],
    [t("Отмены", "Бас тартулар", "Cancelled"), rows.filter(r => r.status === "CANCELLED").length],
  ]);
  const item = admin ? rows?.find(row => row.user.id === id) : rows?.[id];
  const submit =
    (path, method = "POST") =>
    (e) => {
      e.preventDefault();
      const data = Object.fromEntries(new FormData(e.currentTarget));
      if (data.capacity !== undefined) data.capacity = Number(data.capacity);
      if (data.role) data.suspended = !!data.suspended;
      if (data.segment_ids !== undefined)
        data.segment_ids = data.segment_ids
          .split(",")
          .filter((x) => x.trim())
          .map(Number);
      if (data.reason !== undefined) data.cancelled = !!data.cancelled;
      run(async () => {
        M("");
        const result = await api(path, data, method);
        M(
          result.valid === false
            ? t("Недействителен", "Жарамсыз", "Invalid")
            : result.valid
              ? "QR ✓"
              : t("Сохранено", "Сақталды", "Saved"),
        );
        if (result.valid === undefined) {
          refresh();
          if (admin) reloadLog();
        }
      });
    };
  const btn = (
    <button className="secondary" disabled={busy}>
      {t("Сохранить", "Сақтау", "Save")}
    </button>
  );
  return (
    <div className="desk stack">
      <div className="desk-cover">
        <div>
          <small>{admin ? t("Администратор", "Әкімші", "Administrator") : t("Оператор", "Оператор", "Operator")} · {user.name}</small>
          <h2>{admin ? t("Управление доступом", "Қолжетімділікті басқару", "Access management") : t("Мои рейсы", "Менің рейстерім", "My departures")}</h2>
        </div>
        <div className="desk-tools">
          <button onClick={() => open("analytics")}>
            <ChartColumn aria-hidden="true" />
            {t("Аналитика", "Талдау", "Analytics")}
          </button>
          {themeButton}
        </div>
        {metrics && (
          <div className="desk-metrics">
            {metrics.map(([label, count]) => (
              <span key={label}><b>{count}</b>{label}</span>
            ))}
          </div>
        )}
      </div>
      <div className="desk-tabs" role="group" aria-label={t("Разделы", "Бөлімдер", "Sections")}>
        {tabs.map(([Icon, label], i) => (
          <button key={i} aria-pressed={section === i} disabled={busy}
            onClick={() => { selectSection(i); M(""); if (admin) I(null); }}>
            <Icon aria-hidden="true" />{label}
          </button>
        ))}
      </div>
      {status}
      {msg && <p className="desk-feedback" role="status">{msg}</p>}
      {admin && section === 4 && <Support key={user.id} admin t={t} refresh={reloadLog} />}
      {admin && section === 3 && <Incidents {...{ t, busy, run, reloadLog }} />}
      {admin && section === 2 && (
        <section className="desk-card">
          <h3>{t("История действий", "Әрекеттер тарихы", "Activity history")}</h3>
          {auditStatus}
          {extra?.length === 0 && <p>{t("Записей пока нет", "Жазбалар жоқ", "No activity yet")}</p>}
          <ol className="audit-list">
            {extra?.map(r => (
              <li key={r.id}>
                <strong title={r.action}>{auditLabel(t, r.action)}</strong>
                <time dateTime={r.timestamp}>{local(utc(r.timestamp))}</time>
                <small>{t("Пользователь", "Пайдаланушы", "User")} #{r.actor_id} → {({
                  user: t("Пользователь", "Пайдаланушы", "User"),
                  ticket: t("Обращение", "Өтініш", "Request"),
                  booking: t("Билет", "Билет", "Pass"),
                  benefit: t("Льгота", "Жеңілдік", "Benefit"),
                  route_segment: t("Рейс", "Рейс", "Departure"),
                })[r.target_type] || r.target_type} #{r.target_id}</small>
              </li>
            ))}
          </ol>
        </section>
      )}
      {admin && section === 1 &&
        (benefitStatus || (
          <BenefitQueue
            t={t}
            rows={benefits}
            run={run}
            busy={busy}
            reload={() => {
              refreshBenefits();
              reloadLog();
            }}
          />
        ))}
      {admin && rows && section === 0 && (
        <Directory rows={rows} t={t} busy={busy} refresh={refresh}
          selected={item} select={next => { I(next); M(""); }} />
      )}
      {rows && !admin && (
        <label className="desk-selector">
          {t("Назначенные рейсы", "Тағайындалған рейстер", "Assigned departures")} · {rows.length}
        <select
          disabled={busy || !rows.length}
          aria-label="ID"
          value={id}
          onChange={(e) => {
            I(+e.target.value);
            M("");
          }}
        >
          {rows.map((r, i) => (
            <option key={i} value={i}>
              {r.id + " · " + r.route_name + " · " + local(departure(r))}
            </option>
          ))}
        </select>
        </label>
      )}
      {item && (!admin || section === 0) &&
        (admin ? (
          <div key={id} className="stack desk-card">
            <form
              onSubmit={submit("admin/accounts/" + item.user.id, "PATCH")}
              className="stack"
            >
              <h3>{item.user.name} · #{item.user.id}</h3>
              <label>{t("Роль", "Рөл", "Role")}
              <select
                name="role"
                aria-label="Role"
                defaultValue={item.user.role}
              >
                {["PASSENGER", "OPERATOR", "DRIVER", "ADMIN"].map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select></label>
              <label>
                <input
                  type="checkbox"
                  name="suspended"
                  defaultChecked={item.suspended}
                />
                {t("Заблокирован", "Бұғатталған", "Suspended")}
              </label>
              {btn}
            </form>
            {item.user.role === "DRIVER" && !item.suspended && (
              <section className="stack rounded-xl p-3 bg-[var(--pale)]">
                <strong>{t("Автоняня", "Бала тасымалы", "Child ride")}</strong>
                <small>
                  {t(
                    "Демо · выдавайте допуск только после ручной проверки водителя.",
                    "Демо · жүргізушіні тексергеннен кейін ғана рұқсат беріңіз.",
                    "Demo · approve only after manually checking the driver.",
                  )}
                </small>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await api(
                        "admin/accounts/" + item.user.id + "/nanny",
                        { approved: !item.nanny_approved },
                        "PUT",
                      );
                      refresh();
                      reloadLog();
                    })
                  }
                >
                  {item.nanny_approved
                    ? t(
                        "Отозвать допуск",
                        "Рұқсатты қайтарып алу",
                        "Revoke approval",
                      )
                    : t("Выдать допуск", "Рұқсат беру", "Approve driver")}
                </button>
              </section>
            )}
            {item.user.role === "OPERATOR" && (
              <form
                onSubmit={submit(
                  "admin/accounts/" + item.user.id + "/segments",
                  "PUT",
                )}
              >
                <label>
                  {t(
                    "ID рейсов через запятую",
                    "Рейс ID",
                    "Departure IDs, comma separated",
                  )}
                  <input
                    name="segment_ids"
                    defaultValue={item.assigned_ids.join(",")}
                  />
                </label>
                {btn}
              </form>
            )}
            <button className="secondary" onClick={() => open("passes")}>
              {t("Все билеты", "Билеттер", "All passes")}
            </button>
          </div>
        ) : (
          <div key={id} className="stack">
            <div className="departure-info">
              <small><Clock3 aria-hidden="true" /> {item.route_name} · {({
                ON_TIME: t("По расписанию", "Кесте бойынша", "On time"),
                DELAYED: t("Задержка", "Кідіріс", "Delayed"),
                CANCELLED: t("Отменён", "Тоқтатылды", "Cancelled"),
              })[item.status] || item.status}</small>
              <h3>{item.origin} → {item.destination}</h3>
              <div>
                <b>{local(departure(item)).slice(-5)}</b>
                <b>{item.price} ₸</b>
                <b>{t("Мест", "Орын", "Seats")} · {item.capacity}</b>
              </div>
            </div>
            <form className="desk-card" hidden={section !== 0} onSubmit={submit("segments/" + item.id + "/validate")}>
              <label>
                QR
                <input name="payload" required />
              </label>
              <button className="primary" disabled={busy}>
                {t("Проверить QR", "QR тексеру", "Validate QR")}
              </button>
            </form>
            <form className="desk-card" hidden={section !== 1} onSubmit={submit("segments/" + item.id, "PATCH")}>
              <label>
                {t("Стоимость", "Бағасы", "Fare")} · ₸
                <input
                  type="number"
                  name="fare"
                  step="0.01"
                  min={0}
                  defaultValue={item.price}
                  required
                />
              </label>
              <label>
                {t("Мест", "Орын", "Seats")}
                <input
                  type="number"
                  name="capacity"
                  min={1}
                  defaultValue={item.capacity}
                  required
                />
              </label>
              {btn}
            </form>
            <form className="desk-card" hidden={section !== 2} onSubmit={submit("segments/" + item.id + "/disruption")}>
              <label>
                {t("Задержка, мин", "Кідіріс", "Delay, min")}
                <input
                  name="delay_minutes"
                  type="number"
                  min="1"
                  max="180"
                  defaultValue="10"
                />
              </label>
              <label>
                {t("Причина", "Себеп", "Reason")}
                <input name="reason" required />
              </label>
              <label>
                <input name="cancelled" type="checkbox" />
                {t("Отмена рейса", "Бас тарту", "Cancel departure")}
              </label>
              {btn}
            </form>
          </div>
        ))}
    </div>
  );
}
