import { TrainFront, ArrowRight, CheckCircle2 } from "lucide-react";

export const shortDay = (stamp) => stamp.slice(8, 10) + "." + stamp.slice(5, 7);

export default function RailBoard({
  t,
  rows,
  selected,
  select,
  coach,
  label,
  translate,
}) {
  return (
    <section className="rail-board">
      <header className="rail-head">
        <span>
          <TrainFront />{" "}
          {t("Вокзал Актобе", "Ақтөбе вокзалы", "Aktobe Station")}
        </span>
        <h2>{t("Отправления", "Жөнелту", "Departures")}</h2>
        <p>
          {t(
            "Время Актобе · деморасписание",
            "Ақтөбе уақыты · демо кесте",
            "Aktobe time · demo schedule",
          )}{" "}
          · UTC+5
        </p>
      </header>
      <div
        className="rail-days"
        aria-label={t("Даты отправления", "Жөнелту күндері", "Departure dates")}
      >
        {rows.map(
          (r, i) =>
            r.number === rows[selected].number && (
              <button
                key={r.day}
                aria-pressed={r.day === rows[selected].day}
                onClick={() => select(i)}
              >
                {shortDay(r.day)}
              </button>
            ),
        )}
      </div>
      <div className="rail-list">
        {rows
          .map((row, i) => ({ row, i }))
          .filter(({ row }) => row.day === rows[selected].day)
          .sort((a, b) =>
            a.row.classes[coach].departure.localeCompare(
              b.row.classes[coach].departure,
            ),
          )
          .map(({ row, i }) => {
            const fare = row.classes[coach];
            return (
              <button
                key={row.day + row.number}
                aria-pressed={i === selected}
                onClick={() => select(i)}
              >
                <span>
                  <strong>{translate(row.destination)}</strong>
                  <small>
                    № {row.number} · {label}
                  </small>
                </span>
                <span>
                  <b>{fare.departure.slice(-5)}</b>
                  <small>{shortDay(fare.departure)}</small>
                  {fare.departure !== row.departure && (
                    <small>{t("Задержка", "Кешігу", "Delayed")}</small>
                  )}
                </span>
                <ArrowRight size={16} />
                <span>
                  <b>{fare.arrival.slice(-5)}</b>
                  <small>{shortDay(fare.arrival)}</small>
                </span>
                <span>
                  <b>{fare.price} ₸</b>
                  <small>
                    {fare.left} {t("мест", "орын", "seats")}
                  </small>
                </span>
                {i === selected ? <CheckCircle2 size={18} /> : <i />}
              </button>
            );
          })}
      </div>
      <p className="note">
        {t(
          "Даты, цены и наличие мест смоделированы. Перед поездкой проверьте расписание у перевозчика.",
          "Күндер, баға мен орын саны шартты. Кестені тасымалдаушыдан тексеріңіз.",
          "Simulated dates, fares and seats. Check times with the carrier before travelling.",
        )}
      </p>
    </section>
  );
}
