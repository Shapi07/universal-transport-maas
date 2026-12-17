import { useEffect, useState } from "react";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { api } from "./planner.mjs";

const dayLabel = (date) => date.slice(8) + "." + date.slice(5, 7);

export default function Analytics({ t, user, open }) {
  const [days, choose] = useState(7);
  const [version, reload] = useState(0);
  const [data, set] = useState(null);
  const [error, fail] = useState(false);
  const [metric, show] = useState("trips");
  const locale = t("ru-KZ", "kk-KZ", "en-GB");
  const money = (n) =>
    new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(
      n / 100,
    ) + " ₸";
  const revenue = t("Выручка", "Түсім", "Revenue");
  const bookings = t("Бронирования", "Брондаулар", "Bookings");
  const modes = {
    BUS: t("Автобус", "Автобус", "Bus"),
    TRAIN: t("Поезд", "Пойыз", "Train"),
    TAXI: t("Такси", "Такси", "Taxi"),
    CAR: t("Каршеринг", "Каршеринг", "Car sharing"),
  };
  useEffect(() => {
    const c = new AbortController();
    set(null);
    fail(false);
    api("analytics?days=" + days, null, "GET", c.signal)
      .then((result) => {
        if (!c.signal.aborted) set(result);
      })
      .catch(() => {
        if (!c.signal.aborted) fail(true);
      });
    return () => c.abort();
  }, [days, version, user.id]);
  const daily = data?.daily ?? [];
  const max = Math.max(1, ...daily.map((d) => d[metric]));
  const value = (row) =>
    metric === "trips" ? row.trips : money(row.net_cents);
  return (
    <section className="analytics stack">
      <div className="report-toolbar">
        <button onClick={() => open("staff")}>
          <ArrowLeft />
          {t("Кабинет", "Кабинет", "Dashboard")}
        </button>
        <div
          className="report-switch"
          role="group"
          aria-label={t("Период в днях", "Күн саны", "Period in days")}
        >
          {[7, 30, 90].map((n) => (
            <button key={n} aria-pressed={n === days} onClick={() => choose(n)}>
              {n} {t("дн.", "күн", "d")}
            </button>
          ))}
        </div>
        <button
          aria-label={t("Обновить", "Жаңарту", "Refresh")}
          onClick={() => reload((v) => v + 1)}
        >
          <RefreshCw />
        </button>
      </div>
      <small>
        {user.role === "ADMIN"
          ? t("Все рейсы", "Барлық рейстер", "All services")
          : t(
              "Только назначенные рейсы",
              "Тек тағайындалған рейстер",
              "Assigned services only",
            )}{" "}
        ·{" "}
        {t(
          "по дате бронирования, Актобе",
          "брондау күні, Ақтөбе",
          "booking date, Aktobe",
        )}
      </small>
      {error ? (
        <p role="alert">
          {t(
            "Не удалось загрузить отчёт",
            "Есеп жүктелмеді",
            "Report unavailable",
          )}
        </p>
      ) : !data ? (
        <p role="status">…</p>
      ) : (
        <>
          <div className="report-stats">
            {[
              [revenue, money(data.net_cents)],
              [bookings, data.trips],
              [t("Отмены", "Бас тартулар", "Cancellations"), data.cancelled],
              [t("Участки поездок", "Сапар бөліктері", "Trip legs"), data.legs],
            ].map(([label, v]) => (
              <div key={label}>
                <small>{label}</small>
                <strong>{v}</strong>
              </div>
            ))}
          </div>
          <p className="report-totals">
            {t("Оплаты", "Төлемдер", "Payments")}{" "}
            <b>{money(data.paid_cents)}</b> ·{" "}
            {t("Возвраты", "Қайтарымдар", "Refunds")}{" "}
            <b>{money(data.refunded_cents)}</b>
          </p>
          {data.estimated > 0 && (
            <small>
              {t(
                "Для старых билетов доли выручки по участкам оценочные.",
                "Ескі билеттердің әр бөлік бойынша түсімі шамамен есептелген.",
                "Leg revenue is estimated for legacy tickets.",
              )}{" "}
              ({data.estimated})
            </small>
          )}
          {!data.trips ? (
            <p role="status">
              {t(
                "За этот период бронирований нет",
                "Осы кезеңде брондау жоқ",
                "No bookings for this period",
              )}
            </p>
          ) : (
            <>
              <div className="report-grid">
                <div className="report-panel">
                  <div className="report-switch">
                    {Object.entries({
                      trips: bookings,
                      net_cents: revenue,
                    }).map(([id, name]) => (
                      <button
                        key={id}
                        aria-pressed={metric === id}
                        onClick={() => show(id)}
                      >
                        {name}
                      </button>
                    ))}
                  </div>
                  <div
                    className="daily-chart"
                    role="img"
                    aria-label={metric === "trips" ? bookings : revenue}
                  >
                    {daily.map((d) => (
                      <span
                        key={d.date}
                        title={dayLabel(d.date) + " · " + value(d)}
                        style={{ height: (100 * d[metric]) / max + "%" }}
                      >
                        {days === 7 && metric === "trips" && (
                          <small>{d.trips}</small>
                        )}
                      </span>
                    ))}
                  </div>
                  <div className="row justify-between">
                    <small>{dayLabel(daily[0].date)}</small>
                    <small>{dayLabel(daily.at(-1).date)}</small>
                  </div>
                  <details>
                    <summary>
                      {t("Данные по дням", "Күндер бойынша", "Daily values")}
                    </summary>
                    <table>
                      <thead>
                        <tr>
                          <th>{t("Дата", "Күні", "Date")}</th>
                          <th>{bookings}</th>
                          <th>{revenue}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {daily
                          .slice()
                          .reverse()
                          .map((d) => (
                            <tr key={d.date}>
                              <td>{dayLabel(d.date)}</td>
                              <td>{d.trips}</td>
                              <td>{money(d.net_cents)}</td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </details>
                </div>
                <div className="report-panel">
                  <h3>
                    {t(
                      "Популярные маршруты",
                      "Танымал бағыттар",
                      "Popular routes",
                    )}
                  </h3>
                  <small>
                    {t(
                      "До 10 лидеров по числу участков без отмен",
                      "Бас тартуларсыз бөліктер саны бойынша үздік 10",
                      "Top 10 by non-cancelled legs",
                    )}
                  </small>
                  {!data.routes.length && (
                    <p>
                      {t(
                        "Все брони отменены",
                        "Барлық брондау жойылды",
                        "All bookings cancelled",
                      )}
                    </p>
                  )}
                  <ol>
                    {data.routes.map((r) => (
                      <li key={r.mode + r.name}>
                        <div className="row justify-between">
                          <b>{r.name}</b>
                          <strong>{r.legs}</strong>
                        </div>
                        <div className="route-bar">
                          <div
                            style={{
                              width: (100 * r.legs) / data.routes[0].legs + "%",
                            }}
                          />
                        </div>
                        <small>
                          {modes[r.mode] || r.mode} · {money(r.net_cents)}
                        </small>
                      </li>
                    ))}
                  </ol>
                </div>
              </div>
            </>
          )}
          <small>
            {t(
              "Демо · выручка равна оплатам за вычетом возвратов. Один билет с пересадками считается один раз.",
              "Демо · түсім төлемдерден қайтарымдарды шегереді. Ауысып міну билеті бір рет саналады.",
              "Demo · revenue is payments less refunds. A pass with transfers counts once.",
            )}
          </small>
        </>
      )}
    </section>
  );
}
