import { DriverScore } from "./Reviews";
import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import { local } from "./planner.mjs";

const RideMap = dynamic(() => import("./Map"), { ssr: false });
const geo = {};

export default function LiveRide({
  id,
  t,
  start,
  end,
  path,
  stops,
  position,
  offline,
  driver,
  vehicle,
  rating,
  state,
}) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 2000);
    return () => clearInterval(timer);
  }, []);
  const fix =
    !offline &&
    position &&
    Math.max(now, Date.now()) - Date.parse(position.updated_at) < 45000
      ? position
      : null;
  const eta = fix?.eta;
  const trip = useMemo(
    () => ({
      dispatch: true,
      rideId: id,
      driverPos: fix?.pos,
      target: eta?.target,
      approach: eta?.target === "pickup" ? eta.path : null,
      estimatedPickup: eta?.target === "pickup" && eta.source === "estimate",
      legs: [{ number: "TAXI", points: [start, end], path, stops }],
    }),
    [id, state, fix?.pos[0], fix?.pos[1], eta?.target, eta?.source, stops[0], stops[1]],
  );

  return (
    <section className="ride-tracking" tabIndex={-1}>
      {driver && (
        <div className="ride-driver">
          <span aria-hidden="true">{driver.trim().slice(0, 1).toUpperCase()}</span>
          <div>
            <small>{t("Водитель", "Жүргізуші", "Driver")}</small>
            <strong>{driver}</strong>
            <small>{vehicle ? [vehicle.model,vehicle.color,vehicle.plate].join(" · ") : t("Данные авто не указаны","Көлік деректері жоқ","Vehicle not provided")}</small>
            <DriverScore rating={rating} t={t} />
          </div>
        </div>
      )}
      {eta && (
        <div className="ride-eta" role="status">
          <span>
            {eta.target === "pickup"
              ? t("До подачи", "Келуге дейін", "Pickup in")
              : t("До прибытия", "Жетуге дейін", "Arrival in")}
          </span>
          <strong>
            {eta.minutes
              ? "≈ " + eta.minutes + t(" мин", " мин", " min")
              : t("Рядом", "Жақын", "Nearby")}
          </strong>
          <small>
            {eta.meters < 1000
              ? eta.meters + t(" м", " м", " m")
              : (eta.meters / 1000).toFixed(1) + t(" км", " км", " km")}{" "}
            ·{" "}
            {eta.source === "road"
              ? t(
                  "По дорогам, без пробок",
                  "Жол бойымен, кептеліссіз",
                  "Road estimate, no traffic",
                )
              : t("Приблизительно", "Шамамен", "Approximate")}
          </small>
        </div>
      )}
      <small className="ride-signal" data-live={!!fix}>
        {fix
          ? "GPS · ±" +
            Math.ceil(fix.accuracy) +
            " " +
            t("м", "м", "m") +
            " · " +
            local(new Date(fix.updated_at)).slice(-5) +
            (fix.accuracy > 150
              ? t(" · Низкая точность", " · Дәлдігі төмен", " · Low accuracy")
              : "")
          : t(
              "Нет свежей позиции водителя",
              "Жүргізушінің жаңа орны жоқ",
              "No recent driver position",
            )}
      </small>
      <RideMap t={t} trip={trip} mode={1} geo={geo} />
      <ol className="ride-stops">
        {stops.map((address, i) => (
          <li key={i}>
            <b>{i ? "B" : "A"}</b>
            <span>{address}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
