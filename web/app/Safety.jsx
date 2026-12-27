import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { api } from "./planner.mjs";

export function VehicleForm({ vehicle, active, t, refresh }) {
  const [state, set] = useState("");
  async function save(e) {
    e.preventDefault();
    set("busy");
    try {
      await api(
        "driver/vehicle",
        Object.fromEntries(new FormData(e.currentTarget)),
        "PUT",
      );
      set("saved");
      refresh();
    } catch {
      set("error");
    }
  }
  return (
    <details className="ride-safety">
      <summary>
        {t("Мой автомобиль", "Менің көлігім", "My vehicle")} ·{" "}
        {vehicle?.plate ?? t("Добавить", "Қосу", "Add")}
      </summary>
      <small>
        {active
          ? t(
              "Изменения доступны после поездки",
              "Сапардан кейін өзгертіңіз",
              "Edit after the ride",
            )
          : t(
              "Эти данные увидит пассажир. Для демо используйте вымышленные данные.",
              "Деректер жолаушыға көрінеді. Демо үшін ойдан шығарылған деректер енгізіңіз.",
              "Visible to the passenger. Use fictitious details for demos.",
            )}
      </small>
      <form key={JSON.stringify(vehicle)} onSubmit={save}>
        {Object.entries({
          model: t("Марка и модель", "Маркасы мен моделі", "Make and model"),
          color: t("Цвет", "Түсі", "Colour"),
          plate: t("Госномер", "Мемлекеттік нөмір", "Plate"),
        }).map(([name, label]) => (
          <label key={name}>
            {label}
            <input
              required
              name={name}
              disabled={!!active}
              maxLength={{ model: 50, color: 30, plate: 15 }[name]}
              minLength={name === "plate" ? 3 : 1}
              defaultValue={vehicle?.[name]}
              onChange={() => set("")}
            />
          </label>
        ))}
        {!active && (
          <button className="secondary" disabled={state === "busy"}>
            {t("Сохранить", "Сақтау", "Save")}
          </button>
        )}
      </form>
      <div role="status">
        {state === "saved"
          ? t("Сохранено", "Сақталды", "Saved")
          : state === "error"
            ? t(
                "Проверьте данные",
                "Деректерді тексеріңіз",
                "Check the details",
              )
            : ""}
      </div>
    </details>
  );
}

function read(key) {
  try {
    return JSON.parse(sessionStorage.getItem(key)) ?? [];
  } catch {
    return [];
  }
}

export function Safety({ b, user, t, offline }) {
  const [link, setLink] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [contacts, setContacts] = useState([]);
  const key = "lez.trusted." + user.id;
  const completed = b.taxi_status === "completed";
  const endpoint = "bookings/" + b.id + "/share";
  function save(next) {
    setContacts(next);
    try {
      sessionStorage.setItem(key, JSON.stringify(next));
    } catch {
      setNote(t("Не удалось сохранить", "Сақталмады", "Could not save"));
    }
  }
  function add(e) {
    e.preventDefault();
    const form = e.currentTarget;
    const number = form.elements.phone.value.replace(/[ ()-]/g, "");
    if (!/^\+?\d{7,15}$/.test(number))
      return setNote(
        t("Проверьте номер", "Нөмірді тексеріңіз", "Check the number"),
      );
    save([...new Set([...contacts, number])]);
    form.reset();
  }
  async function change(revoke) {
    setBusy(true);
    setNote("");
    try {
      const result = await api(endpoint, null, revoke ? "DELETE" : "POST");
      setLink(revoke ? "" : location.origin + "/ride#" + result.token);
      if (revoke)
        setNote(t("Доступ закрыт", "Қатынау тоқтатылды", "Access revoked"));
    } catch {
      setNote(
        t(
          "Ошибка. Обновите поездки и повторите.",
          "Сапарларды жаңартып, қайталаңыз.",
          "Refresh your rides and retry.",
        ),
      );
    } finally {
      setBusy(false);
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      setNote(t("Скопировано", "Көшірілді", "Copied"));
    } catch {
      setNote(
        t(
          "Скопируйте ссылку вручную",
          "Сілтемені көшіріңіз",
          "Copy the link manually",
        ),
      );
    }
  }
  const message = completed
    ? t("Моя поездка завершена.", "Сапарым аяқталды.", "My ride has ended.")
    : t("Моя поездка", "Менің сапарым", "My ride") + " " + link;
  return (
    <section className="ride-safety">
      {!completed && (
        <a className="ride-sos" href="tel:112">
          SOS · {t("Набрать 112", "112 теру", "Dial 112")}
        </a>
      )}
      <details
        onToggle={(e) => {
          if (e.currentTarget.open) setContacts(read(key));
        }}
      >
        <summary>
          <ShieldCheck size={18} />{" "}
          {completed
            ? t("Сообщить близким", "Жақындарға хабарлау", "Notify contacts")
            : t("Поделиться поездкой", "Сапарды бөлісу", "Share ride")}
        </summary>
        {!completed && (
          <>
            <small>
              {t(
                "На 2 часа. Любой со ссылкой увидит статус и примерное положение машины только в пути. Новая ссылка отключит старую.",
                "2 сағат. Сілтемесі бар адам күйді және жолда көліктің шамамен орнын көреді. Жаңа сілтеме ескісін өшіреді.",
                "For 2 hours. Anyone with the link can see ride status and approximate car location only during the ride. Creating a link replaces the old one.",
              )}
            </small>
            <button
              className="secondary"
              disabled={busy || offline}
              onClick={() => change(false)}
            >
              {link
                ? t("Заменить ссылку", "Ауыстыру", "Replace link")
                : t("Создать ссылку", "Сілтеме жасау", "Create link")}
            </button>
            {link && (
              <>
                <input
                  aria-label={t("Ссылка", "Сілтеме", "Link")}
                  readOnly
                  value={link}
                  onFocus={(e) => e.target.select()}
                />
                <button className="secondary" onClick={copy}>
                  {t("Копировать", "Көшіру", "Copy")}
                </button>
              </>
            )}
          </>
        )}
        <button
          className="secondary"
          disabled={busy || offline}
          onClick={() => change(true)}
        >
          {t("Закрыть доступ по ссылке", "Сілтемені өшіру", "Revoke link")}
        </button>
        <h4>
          {t("Доверенные контакты", "Сенімді контактілер", "Trusted contacts")}
        </h4>
        <small>
          {t(
            "Номера хранятся до выхода в этой вкладке. SMS отправляете вы.",
            "Нөмірлер осы бетте жүйеден шыққанша сақталады. SMS хабарын өзіңіз жібересіз.",
            "Saved in this tab until sign-out. You send the SMS.",
          )}
        </small>
        {contacts.map((number) => (
          <div className="row justify-between" key={number}>
            <a href={"tel:" + number}>{number}</a>
            {(link || completed) && (
              <a
                href={"sms:" + number + "?body=" + encodeURIComponent(message)}
              >
                SMS
              </a>
            )}
            <button
              aria-label={t("Удалить", "Жою", "Remove") + " " + number}
              onClick={() => save(contacts.filter((n) => n !== number))}
            >
              ×
            </button>
          </div>
        ))}
        {contacts.length < 3 && (
          <form onSubmit={add}>
            <label>
              {t("Телефон", "Телефон", "Phone")}
              <input
                name="phone"
                type="tel"
                required
                maxLength={24}
                placeholder="+7 …"
              />
            </label>
            <button className="secondary">
              {t("Добавить номер", "Нөмір қосу", "Add phone")}
            </button>
          </form>
        )}
        <div role="status">{note}</div>
      </details>
    </section>
  );
}
