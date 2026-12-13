import { useEffect, useState } from "react";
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
  const [n, N] = useState("8");
  const [data, refresh, status] = useData("city/arrivals?number=" + n);
  return (
    <div className="stack">
      <div className="chips">
        {["8", "15", "22", "24", "46"].map((x) => (
          <button key={x} aria-pressed={x === n} onClick={() => N(x)}>
            № {x}
          </button>
        ))}
      </div>
      {status}
      {data && (
        <>
          <p>
            {data.service.first} – {data.service.last} · {data.service.low}–
            {data.service.high} {t("мин", "мин", "min")} ·{" "}
            <a href={data.service.source}>24kz</a>
          </p>
          <p className="note">
            {t(
              "Расчётные прибытия по времени Актобе. Конечные могут отличаться.",
              "Ақтөбе уақытымен болжамды келу",
              "Estimated arrivals · Aktobe time",
            )}
          </p>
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
export function Passes({ t, run, busy, user }) {
  const [rows, refresh, status] = useData("bookings");
  return (
    <div className="stack">
      {status}
      {rows?.length === 0 && (
        <p>{t("Билетов пока нет", "Билет жоқ", "No passes yet")}</p>
      )}
      {rows?.map((b) => {
        const current =
          ["confirmed", "rescheduled"].includes(b.status.toLowerCase()) &&
          utc(b.legs.at(-1).arrival_time) > new Date();
        const valid =
          current &&
          !b.legs.some((l) => l.segment_status === "missed_connection");
        const paid = b.receipt;
        return (
          <article className="pass stack" key={b.id}>
            <div className="row justify-between">
              <strong>{b.booking_reference}</strong>
              <b>{b.total_price} ₸</b>
            </div>
            <p>
              {b.status.toLowerCase() === "cancelled"
                ? t("Отменён", "Бас тартылды", "Cancelled")
                : !current
                  ? t("Завершён", "Аяқталды", "Completed")
                  : valid
                    ? t("Активен", "Белсенді", "Active")
                    : t("Нужна пересадка", "Ауысу қажет", "Missed connection")}
            </p>
            {b.status.toLowerCase() === "rescheduled" && (
              <p role="status">
                {t("Перенос без доплаты", "Қосымша төлемсіз", "No extra fee")} ·
                0 ₸
              </p>
            )}
            {b.legs.map((l) => (
              <div key={l.segment_link_id}>
                <b>{l.route_segment.route_name}</b>
                <p>
                  {l.route_segment.origin} → {l.route_segment.destination}
                </p>
                {l.scheduled_pickup_time !== l.route_segment.departure_time && (
                  <del>{local(utc(l.route_segment.departure_time))} </del>
                )}
                {local(utc(l.scheduled_pickup_time))} –{" "}
                {local(utc(l.arrival_time)).slice(-5)}
              </div>
            ))}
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
            {current && utc(b.legs[0].scheduled_pickup_time) > new Date() && (
              <details>
                <summary>
                  {t("Отменить билет", "Билетті қайтару", "Cancel ticket")}
                </summary>
                <p>
                  {user.role === "ADMIN"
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
                {["PASSENGER", "OPERATOR", "ADMIN"].map((r) => (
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
