import { useEffect, useState } from "react";
import { Baby, Users, CarFront, Check, Luggage, MapPin, VolumeX } from "lucide-react";
import { api } from "./planner.mjs";

export function RidePreferences({ t, value = [], onChange, childOnly = false }) {
  const child = [
    ["seat", Baby, t("Детское кресло", "Балалар креслосы", "Child seat")],
    ["handoff", Users, t("Передать взрослому", "Ересекке тапсыру", "Hand over to an adult")],
  ];
  const choices = childOnly ? child : [
    ...(!onChange ? child : []),
    ["quiet", VolumeX, t("Без музыки", "Музыкасыз", "No music")],
    ["luggage", Luggage, t("С багажом", "Жүкпен", "With luggage")],
    ["meet", MapPin, t("У подъезда", "Кіреберісте", "Meet at entrance")],
  ];
  if (!onChange && !value.length) return null;
  return (
    <div className="ride-prefs" role="group" aria-label={t("Пожелания", "Қалаулар", "Ride preferences")}>
      {childOnly && <small>{t(
        "Это пожелания. Подтвердите детали с водителем в чате до поездки.",
        "Бұл тілектер. Сапар алдында жүргізушімен чатта нақтылаңыз.",
        "These are requests. Confirm details with the driver in chat before pickup.",
      )}</small>}
      {onChange && !childOnly && <strong>{t("Пожелания · бесплатно", "Қалаулар · тегін", "Preferences · free")}</strong>}
      {choices.map(([key, Icon, label]) => {
        const selected = value.includes(key);
        const content = <><Icon size={16} aria-hidden="true" />{label}</>;
        if (!onChange) return selected && <span key={key}>{content}</span>;
        return <button type="button" key={key} aria-pressed={selected}
          onClick={() => onChange(selected ? value.filter(v => v !== key) : [...value, key])}>
          {content}{selected && <Check size={15} aria-hidden="true" />}
        </button>;
      })}
    </div>
  );
}

export function RideProgress({ t, state }) {
  const steps = [
    ["waiting", t("Поиск", "Іздеу", "Search")],
    ["accepted", t("Подача", "Келу", "Pickup")],
    ["arrived", t("На месте", "Келді", "Arrived")],
    ["riding", t("В пути", "Жолда", "Riding")],
    ["completed", t("Финиш", "Мәре", "Finish")],
  ];
  const current = steps.findIndex(([id]) => id === state);
  if (current < 0) return null;
  return (
    <ol className="ride-progress" aria-label={t("Этапы поездки", "Сапар кезеңдері", "Ride progress")}>
      {steps.map(([id, label], index) =>
        <li key={id} data-reached={index <= current} aria-current={index === current ? "step" : undefined}>
          <span aria-hidden="true">{index < current || state === "completed"
            ? <Check size={14} /> : index === current ? <CarFront size={16} /> : index + 1}</span>
          {label}
        </li>)}
    </ol>
  );
}

export function DriverCheck({ nanny, t, checking }) {
  const [status, setStatus] = useState("loading");
  const [version, refresh] = useState(0);
  useEffect(() => {
    const request = new AbortController();
    checking(true);
    setStatus("loading");
    const timeout = setTimeout(() => {
      request.abort();
      setStatus("error");
      checking(false);
    }, 6000);
    api("taxi/availability?nanny=" + nanny, null, "GET", request.signal)
      .then(data => { if (!request.signal.aborted) setStatus(data.eligible ? "eligible" : "none"); })
      .catch(() => { if (!request.signal.aborted) setStatus("error"); })
      .finally(() => {
        clearTimeout(timeout);
        if (!request.signal.aborted) checking(false);
      });
    return () => {
      clearTimeout(timeout);
      request.abort();
      checking(true);
    };
  }, [nanny, version, checking]);
  const copy = {
    loading: t("Проверяем водителей…", "Жүргізушілерді тексерудеміз…", "Checking drivers…"),
    eligible: t("Заказ смогут принять. Время подачи пока примерное.",
      "Тапсырысты қабылдай алатын жүргізуші бар. Келу уақыты әзірге болжамды.",
      "An eligible driver can accept. Pickup time is an estimate."),
    none: t("Сейчас нет подходящих свободных водителей. При заказе демосредства спишутся сразу. Если водителя нет, отмените заказ в билетах для возврата.",
      "Қазір бос жүргізуші жоқ. Демо қаражат бірден алынады. Жүргізуші табылмаса, ақшаны қайтару үшін билеттерде тапсырысты тоқтатыңыз.",
      "No eligible drivers are free. Demo funds are charged immediately. If no one accepts, cancel in My passes for a refund."),
    error: t("Не удалось проверить водителей.", "Жүргізушілерді тексеру мүмкін болмады.", "Could not check drivers."),
  };
  return <div className="driver-check" data-status={status}>
    <span role="status">{copy[status]}</span>
    {["none","error"].includes(status) && <button className="link" onClick={() => refresh(v => v + 1)}>
      {t("Проверить снова", "Қайта тексеру", "Check again")}
    </button>}
  </div>;
}
