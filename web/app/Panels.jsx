import dynamic from "next/dynamic";
import { useEffect, useState, useMemo } from "react";
import { taxiState } from "./planner.mjs";
import { Timeline, TripStatus } from "./TripUpdates";
import { filterRoutes, tripProgress } from "./planner.mjs";
import { QRCodeSVG } from "qrcode.react";
import { api, local, utc, departure } from "./planner.mjs";
function useData(path) {
  const [rows, set] = useState(null),
    [err, E] = useState(""),
    [rev, reload] = useState(0);
  useEffect(() => {
    if (!path) return;
    const c = new AbortController();
    set(null);
    E("");
    api(path, null, "GET", c.signal)
      .then(set)
      .catch((e) => {
        if (!c.signal.aborted) E(e.message);
      });
    return () => c.abort();
  }, [path, rev]);
  return [
    rows,
    () => reload((v) => v + 1),
    err ? <p role="alert">{err}</p> : !rows ? <p>…</p> : null,
  ];
}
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
const RideMap = dynamic(() => import("./Map"), { ssr: false });
const taxiGeo = {};
function RideTracking({ b, t, offline }) {
  const tracking = b.taxi_tracking;
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 5000);
    return () => clearInterval(timer);
  }, []);
  const fix = tracking.position;
  const fresh = !!fix && !offline && now - Date.parse(fix.updated_at) < 45000;
  const leg = b.legs[0].route_segment;
  const trip = useMemo(
    () => ({
      dispatch: true,
      driverPos: fresh ? fix.pos : null,
      legs: [
        {
          number: "TAXI",
          points: [b.taxi_pickup.pos, tracking.end],
          path: tracking.path,
          stops: [leg.origin, leg.destination],
        },
      ],
    }),
    [b.id, fresh, fix?.pos[0], fix?.pos[1]],
  );
  return (
    <section className="ride-tracking">
      <strong>
        {t("Водитель", "Жүргізуші", "Driver")} · {tracking.driver}
      </strong>
      <small role="status">
        {fresh
          ? "GPS · ±" +
            Math.ceil(fix.accuracy) +
            " " +
            t("м", "м", "m") +
            " · " +
            local(new Date(fix.updated_at)).slice(-5)
          : t(
              "Нет свежей позиции водителя",
              "Жүргізушінің жаңа орны жоқ",
              "No recent driver position",
            )}
      </small>
      <RideMap t={t} trip={trip} mode={1} geo={taxiGeo} />
    </section>
  );
}
export function Passes({ t, run, busy, user, trips }) {
  const { rows, refresh, updated, offline } = trips;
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
      {rows?.length === 0 && (
        <p>{t("Билетов пока нет", "Билет жоқ", "No passes yet")}</p>
      )}
      {rows?.map((b) => {
        const progress = tripProgress(b, now);
        const current =
          ["confirmed", "rescheduled"].includes(b.status.toLowerCase()) &&
          b.legs.some((l) => +utc(l.arrival_time) > now);
        const valid =
          b.taxi_status !== "expired" &&
          current &&
          b.legs.some(
            (l) =>
              !["missed_connection", "cancelled"].includes(l.segment_status) &&
              +utc(l.arrival_time) > now,
          );
        const paid = b.receipt;
        return (
          <article className="pass stack" key={b.id}>
            <div className="row justify-between">
              <strong>{b.booking_reference}</strong>
              <b>{b.total_price} ₸</b>
            </div>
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
            {b.taxi_status ? (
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
            {b.dropoff_entrance && (
              <small>
                {t("Вход у финиша", "Межедегі кіреберіс", "Drop-off entrance")}{" "}
                · {b.dropoff_entrance}
              </small>
            )}
            {b.taxi_tracking && <RideTracking b={b} t={t} offline={offline} />}
            {paid?.refund_cents != null && (
              <p>
                {t("Возврат", "Қайтарым", "Refund")} · {paid.refund_cents / 100}{" "}
                ₸
              </p>
            )}
            {valid && paid && (
              <>
                <QRCodeSVG
                  value={b.qr_code_payload}
                  size={182}
                  marginSize={4}
                  title={"Demo QR " + b.booking_reference}
                />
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
            {(b.taxi_status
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
                  {user.role === "ADMIN" || b.taxi_status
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
export function Staff({ user, t, busy, run, open }) {
  const admin = user.role === "ADMIN";
  const [rows, refresh, status] = useData(
    admin ? "admin/accounts" : "operator/segments",
  );
  const [extra, reloadLog] = useData(admin ? "admin/audit" : null);
  const [id, I] = useState(0),
    [msg, M] = useState("");
  const item = rows?.[id];
  const submit =
    (path, method = "POST") =>
    (e) => {
      e.preventDefault();
      const data = Object.fromEntries(new FormData(e.currentTarget));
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
              : "✓",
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
    <div className="stack">
      {status}
      <p role="status">{msg}</p>
      {rows && (
        <select
          aria-label={admin ? "Email" : "ID"}
          value={id}
          onChange={(e) => {
            I(+e.target.value);
            M("");
          }}
        >
          {rows.map((r, i) => (
            <option key={i} value={i}>
              {admin
                ? r.user.email
                : r.id + " · " + r.route_name + " · " + local(departure(r))}
            </option>
          ))}
        </select>
      )}
      {item &&
        (admin ? (
          <div key={id} className="stack">
            <form
              onSubmit={submit("admin/accounts/" + item.user.id, "PATCH")}
              className="stack"
            >
              <select
                name="role"
                aria-label="Role"
                defaultValue={item.user.role}
              >
                {["PASSENGER", "OPERATOR", "DRIVER", "ADMIN"].map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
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
            <button onClick={() => open("passes")}>
              {t("Все билеты", "Билеттер", "All passes")}
            </button>
            <details>
              <summary>{t("Журнал", "Журнал", "Audit")}</summary>
              {extra?.map((r) => (
                <p key={r.id}>
                  {r.timestamp} · {r.actor_id} · {r.action} · {r.target_id}
                </p>
              ))}
            </details>
          </div>
        ) : (
          <div key={id} className="stack">
            <p>
              {item.origin} → {item.destination} · {item.status}
            </p>
            <form onSubmit={submit("segments/" + item.id + "/validate")}>
              <label>
                QR
                <input name="payload" required />
              </label>
              <button className="primary" disabled={busy}>
                {t("Проверить QR", "QR тексеру", "Validate QR")}
              </button>
            </form>
            <form onSubmit={submit("segments/" + item.id, "PATCH")}>
              <label>
                ₸
                <input
                  type="number"
                  name="fare"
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
            <form onSubmit={submit("segments/" + item.id + "/disruption")}>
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
