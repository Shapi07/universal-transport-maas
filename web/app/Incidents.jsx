import { useState } from "react";
import { api } from "./planner.mjs";
import useData from "./useData";

const money = (cents) => (cents / 100).toLocaleString("ru-RU") + " ₸";

function Case({ row, t, busy, apply }) {
  const [confirm, ask] = useState(null);
  const active = ["confirmed", "rescheduled"].includes(row.status);
  const routes = row.legs.filter(
    (l) => ["TRAIN", "BUS"].includes(l.mode) && !l.cancelled,
  );
  const statuses = {
    confirmed: t("Подтверждено", "Расталды", "Confirmed"),
    rescheduled: t("Изменено", "Өзгертілді", "Rescheduled"),
    delayed: t("Задержка", "Кідіріс", "Delayed"),
    missed_connection: t("Нужна помощь", "Көмек қажет", "Needs help"),
    cancelled: t("Отменено", "Тоқтатылды", "Cancelled"),
  };
  const modes = {
    TRAIN: t("Поезд", "Пойыз", "Train"),
    BUS: t("Автобус", "Автобус", "Bus"),
    TAXI: t("Такси", "Такси", "Taxi"),
    CAR: t("Каршеринг", "Каршеринг", "Car sharing"),
  };
  const refund = t("Полный возврат", "Толық қайтару", "Full refund");
  const cancel = t("Отмена рейса", "Рейсті тоқтату", "Cancel departure");
  const delay = t("Задержка, мин", "Кідіріс, мин", "Delay, min");
  function preview(e) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const leg = routes.find((l) => l.id === Number(data.get("segment")));
    const reason = data.get("reason").trim();
    if (!reason || !leg) return;
    ask({
      leg,
      body: {
        reason,
        delay_minutes: Number(data.get("minutes")),
        cancelled: data.has("cancelled"),
      },
    });
  }
  return (
    <article className="desk-card incident-case">
      <div className="row justify-between">
        <strong>{row.reference}</strong>
        <small>{statuses[row.status] || row.status}</small>
      </div>
      <ol>
        {row.legs.map((l, i) => (
          <li key={i} data-state={l.status}>
            <b>
              {modes[l.mode] || l.mode} {l.name}
            </b>
            <small>
              {l.pickup} · {statuses[l.status] || l.status}
            </small>
          </li>
        ))}
      </ol>
      {row.refund_cents != null && (
        <b>
          {t("Возвращено", "Қайтарылды", "Refunded")} ·{" "}
          {money(row.refund_cents)}
        </b>
      )}
      {active && !confirm && (
        <>
          {!!routes.length && (
            <details>
              <summary>
                {t(
                  "Симулятор сбоя",
                  "Іркіліс симуляторы",
                  "Simulate disruption",
                )}
              </summary>
              <form onSubmit={preview}>
                <label>
                  {t("Рейс", "Рейс", "Departure")}
                  <select name="segment">
                    {routes.map((l) => (
                      <option key={l.id} value={l.id}>
                        #{l.id} · {l.name} · {l.pickup}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {delay}
                  <input
                    type="number"
                    name="minutes"
                    min="1"
                    max="180"
                    defaultValue="30"
                    required
                  />
                </label>
                <label>
                  <input name="cancelled" type="checkbox" />
                  {cancel}
                </label>
                <label>
                  {t("Причина", "Себеп", "Reason")}
                  <input
                    required
                    pattern=".*\S.*"
                    maxLength={240}
                    name="reason"
                  />
                </label>
                <button disabled={busy} className="secondary">
                  {t(
                    "Проверить изменения",
                    "Өзгерістерді тексеру",
                    "Review changes",
                  )}
                </button>
              </form>
            </details>
          )}
          {row.paid_cents != null && (
            <button
              disabled={busy}
              className="secondary refund-action"
              onClick={() => ask({ refund: true })}
            >
              {refund} · {money(row.paid_cents)}
            </button>
          )}
        </>
      )}
      {confirm && (
        <div className="stack incident-confirm">
          {confirm.refund ? (
            <p>
              {t(
                "Отменить всю поездку и вернуть на демобаланс",
                "Сапарды тоқтатып, демо балансқа қайтару",
                "Cancel the entire trip and return to demo wallet",
              )}{" "}
              · {money(row.paid_cents)}?
            </p>
          ) : (
            <>
              <b>
                #{confirm.leg.id} · {confirm.leg.name} ·{" "}
                {confirm.body.cancelled
                  ? cancel
                  : delay + " +" + confirm.body.delay_minutes}
              </b>
              <p>{confirm.body.reason}</p>
              <p>
                {t(
                  "Изменятся все активные брони рейса",
                  "Рейстің барлық белсенді броньдары өзгереді",
                  "This affects all active bookings on this departure",
                )}{" "}
                · {confirm.leg.active_count}
              </p>
            </>
          )}
          <button
            className="primary"
            disabled={busy}
            onClick={() => apply(row, confirm)}
          >
            {t("Подтвердить", "Растау", "Confirm")}
          </button>
          <button
            className="secondary"
            disabled={busy}
            onClick={() => ask(null)}
          >
            {t("Назад", "Артқа", "Back")}
          </button>
        </div>
      )}
    </article>
  );
}

export default function Incidents({ t, busy, run, reloadLog }) {
  const [q, search] = useState("");
  const [state, filter] = useState("all");
  const [pages, turn] = useState([]);
  const [message, notify] = useState("");

  const path =
    "admin/incidents?" +
    new URLSearchParams({
      q,
      state,
      ...(pages.length ? { before: pages.at(-1) } : {}),
    });
  const [data, refresh, status] = useData(path, 30000);
  const [logs, reload, logStatus] = useData("admin/disruptions", 30000);
  function update() {
    refresh();
    reload();
    reloadLog();
  }
  function apply(row, action) {
    run(async () => {
      notify("");
      if (action.refund) {
        const res = await api("bookings/" + row.id + "/cancel", {});
        notify(
          row.reference +
            " · " +
            t("Возвращено", "Қайтарылды", "Refunded") +
            " " +
            money(res.refund_cents),
        );
      } else {
        const res = await api(
          "segments/" + action.leg.id + "/disruption",
          action.body,
        );
        if (!res.success) throw new Error(res.message);
        notify(
          t("Затронуто броней", "Өзгерген броньдар", "Affected bookings") +
            " · " +
            res.impacted_bookings_count +
            " · " +
            t("Переносов такси", "Такси ауыстыру", "Taxis shifted") +
            " · " +
            res.rescheduled_taxis_count +
            " · " +
            t("Штраф", "Айыппұл", "Penalty") +
            " 0 ₸",
        );
      }
      update();
    });
  }
  return (
    <section className="incidents stack">
      <div className="row justify-between">
        <h3>{t("Центр поездок", "Сапарлар орталығы", "Trip center")}</h3>
        <button className="link" disabled={busy} onClick={update}>
          {t("Обновить", "Жаңарту", "Refresh")}
        </button>
      </div>
      <small>
        {t(
          "Обновление каждые 30 секунд",
          "Әр 30 секунд сайын жаңарады",
          "Refreshes every 30 seconds",
        )}
      </small>
      <form
        className="incident-search"
        onSubmit={(e) => {
          e.preventDefault();
          search(e.currentTarget.elements.query.value.trim());
          turn([]);
          notify("");
          update();
        }}
      >
        <input
          type="search"
          name="query"
          maxLength={40}
          aria-label={t("Номер брони", "Бронь нөмірі", "Booking reference")}
          placeholder="MAAS-… / ID"
        />
        <button className="primary" disabled={busy}>
          {t("Найти", "Іздеу", "Search")}
        </button>
      </form>
      <select
        aria-label={t("Статус поездки", "Сапар күйі", "Trip status")}
        value={state}
        disabled={busy}
        onChange={(e) => {
          filter(e.target.value);
          turn([]);
          notify("");
        }}
      >
        <option value="all">
          {t("Все поездки", "Барлық сапарлар", "All trips")}
        </option>
        <option value="active">{t("Активные", "Белсенді", "Active")}</option>
        <option value="affected">
          {t("После сбоя", "Іркілістен кейін", "Disrupted")}
        </option>
        <option value="missed">
          {t("Нужна помощь", "Көмек қажет", "Needs help")}
        </option>
        <option value="cancelled">
          {t("Отменённые", "Тоқтатылған", "Cancelled")}
        </option>
      </select>
      <small>{t("Время Актобе", "Ақтөбе уақыты", "Aktobe time")} · UTC+5</small>
      {message && (
        <p className="desk-feedback" role="status">
          {message}
        </p>
      )}
      {status}
      {data?.items.length === 0 && (
        <p>{t("Броней нет", "Бронь жоқ", "No bookings")}</p>
      )}
      {data?.items.map((row) => (
        <Case key={JSON.stringify(row)} {...{ row, t, busy, apply }} />
      ))}
      <div className="row justify-between">
        {!!pages.length && (
          <button
            className="secondary"
            onClick={() => turn(pages.slice(0, -1))}
          >
            {t("Назад", "Артқа", "Back")}
          </button>
        )}
        {data?.more && (
          <button
            className="secondary"
            onClick={() => turn([...pages, data.items.at(-1).id])}
          >
            {t("Далее", "Келесі", "Next")}
          </button>
        )}
      </div>
      <details className="desk-card">
        <summary>
          {t("Последние сбои", "Соңғы іркілістер", "Recent disruptions")}
        </summary>
        {logStatus}
        {!logs?.length && !logStatus && (
          <p>{t("Сбоев нет", "Іркіліс жоқ", "No disruptions")}</p>
        )}
        <ol className="audit-list">
          {logs?.map((l) => (
            <li key={l.id}>
              <b>
                #{l.segment_id} · {l.reason}
              </b>
              <small>
                {l.timestamp} · {l.impacted_bookings}{" "}
                {t("броней", "бронь", "bookings")}
              </small>
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}
