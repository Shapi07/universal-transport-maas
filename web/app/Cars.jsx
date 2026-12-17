import { useEffect, useState } from "react";
import { CarFront, KeyRound } from "lucide-react";
import { api } from "./planner.mjs";

export function Fleet({ t, busy, run, refresh }) {
  const [open, setOpen] = useState(false);
  const [cars, set] = useState(null);
  const [revision, reload] = useState(0);
  useEffect(() => {
    if (!open) return;
    const c = new AbortController();
    set(null);
    api("cars", null, "GET", c.signal)
      .then((rows) => {
        if (!c.signal.aborted) set(rows);
      })
      .catch(() => {
        if (!c.signal.aborted) set([]);
      });
    return () => c.abort();
  }, [open, revision]);
  return (
    <details
      className="rounded-2xl bg-[var(--pale)] p-4"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="min-h-11 cursor-pointer font-semibold">
        <CarFront className="inline mr-2" />
        {t("Каршеринг", "Каршеринг", "Car sharing")}
      </summary>
      <div className="stack">
        <small>
          {t(
            "Демо · 1 час с момента бронирования. Возврат на ту же парковку. До открытия машины можно отменить с полным возвратом.",
            "Демо · брондаған сәттен бастап 1 сағат. Сол тұраққа қайтарыңыз. Көлікті ашқанға дейін толық қайтарым бар.",
            "Demo · 1 hour from booking. Return to the same station. Full refund before unlocking.",
          )}
        </small>
        {!cars
          ? "…"
          : cars.map((car) => (
              <div
                key={car.id}
                className="stack rounded-xl p-3 bg-[var(--surface)]"
              >
                <strong>
                  {car.model} · {car.id}
                </strong>
                <small>{car.station}</small>
                <button
                  className="secondary"
                  disabled={busy || !car.available}
                  onClick={() =>
                    run(async () => {
                      try {
                        await api("cars", {
                          checkout_id: crypto.randomUUID(),
                          car_id: car.id,
                          expected_total: car.price,
                        });
                        refresh();
                      } finally {
                        reload((v) => v + 1);
                      }
                    })
                  }
                >
                  {car.available
                    ? t("Арендовать", "Жалға алу", "Rent") +
                      " · " +
                      car.price +
                      " ₸"
                    : t("Занято", "Бос емес", "In use")}
                </button>
              </div>
            ))}
        <button className="min-h-11" onClick={() => reload((v) => v + 1)}>
          {t("Обновить список", "Тізімді жаңарту", "Refresh fleet")}
        </button>
      </div>
    </details>
  );
}

function Countdown({ expires, t }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.ceil((Date.parse(expires) - now) / 1000));
  return (
    <strong role="timer">
      {t("Осталось", "Қалды", "Time left")} · {Math.floor(seconds / 60)}:
      {String(seconds % 60).padStart(2, "0")}
    </strong>
  );
}

export function CarKey({ t, b, busy, run, refresh }) {
  const car = b.car,
    route = b.legs[0].route_segment;
  const states = {
    reserved: t("Забронировано", "Брондалған", "Reserved"),
    locked: t("Закрыто", "Жабық", "Locked"),
    unlocked: t("Открыто", "Ашық", "Unlocked"),
    completed: t("Аренда завершена", "Жалдау аяқталды", "Rental complete"),
    cancelled: t("Отменено", "Бас тартылды", "Cancelled"),
    expired: t("Срок истёк", "Мерзімі өтті", "Expired"),
  };
  const labels = {
    unlock: t("Открыть авто", "Көлікті ашу", "Unlock car"),
    lock: t("Закрыть авто", "Көлікті жабу", "Lock car"),
    finish: t("Завершить аренду", "Жалдауды аяқтау", "End rental"),
  };
  const actions = {
    reserved: ["unlock"],
    unlocked: ["lock"],
    locked: ["unlock", "finish"],
  };
  return (
    <section className="car-key stack rounded-2xl bg-[var(--pale)] p-4">
      <strong>
        <KeyRound className="inline mr-2" />
        {t("Цифровой ключ", "Цифрлық кілт", "Digital key")} ·{" "}
        {t("Демо", "Демо", "Demo")}
      </strong>
      <div>
        {route.route_name} · {route.origin}
      </div>
      <div role="status">{states[car.state]}</div>
      {actions[car.state] && <Countdown expires={car.expires_at} t={t} />}
      {actions[car.state] && (
        <small>
          {t("Действует до", "Жарамды уақыт", "Valid until")}{" "}
          {new Date(car.expires_at).toLocaleString(
            t("ru-KZ", "kk-KZ", "en-GB"),
            { timeZone: "Asia/Aqtobe", dateStyle: "short", timeStyle: "short" },
          )}
        </small>
      )}
      {actions[car.state]?.map((action) => (
        <button
          key={action}
          className="secondary"
          disabled={busy}
          onClick={() =>
            run(async () => {
              try {
                await api("cars/" + b.id + "/" + action, {
                  key: b.qr_code_payload,
                });
              } finally {
                refresh();
              }
            })
          }
        >
          {labels[action]}
        </button>
      ))}
    </section>
  );
}
