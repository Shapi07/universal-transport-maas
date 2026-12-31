import { useEffect, useState } from "react";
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

function PassengerPin({ b, t }) {
  const [code, show] = useState("");
  const [busy, wait] = useState(false);
  const [failed, fail] = useState(false);
  const pickup = b.taxi_status === "arrived";
  useEffect(() => {
    if (!code) return;
    const hide = () => show("");
    const timer = setTimeout(hide, 30000);
    document.addEventListener("visibilitychange", hide);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", hide);
    };
  }, [code]);
  async function reveal() {
    if (code) return show("");
    wait(true);
    fail(false);
    try {
      const data = await api("bookings/" + b.id + "/pin", {});
      if (data.stage !== b.taxi_status) return fail(true);
      if (!document.hidden) show(data.pin);
    } catch { fail(true); }
    finally { wait(false); }
  }
  return <div className="nanny-code">
    <strong>{pickup ? t("Код посадки", "Отырғызу коды", "Pickup code")
      : t("Код передачи ребёнка", "Баланы тапсыру коды", "Handoff code")}</strong>
    <small>{pickup
      ? t("Сверьте водителя и номер машины. Скажите код только при посадке.",
          "Жүргізуші мен көлік нөмірін тексеріңіз. Кодты тек отырғанда айтыңыз.",
          "Check the driver and plate. Give the code only at pickup.")
      : t("Передайте код встречающему взрослому. Водителю его сообщают только после встречи с ребёнком.",
          "Кодты қарсы алатын ересекке жіберіңіз. Ол кодты баланы алған соң ғана жүргізушіге айтады.",
          "Give the code to the receiving adult. They should tell the driver only after meeting the child.")}</small>
    <button className="secondary" disabled={busy} onClick={reveal}>
      {code ? t("Скрыть код", "Кодты жасыру", "Hide code") : t("Показать код", "Кодты көрсету", "Show code")}
    </button>
    {code && <output>{code}</output>}
    {failed && <small role="alert">{t("Обновите билет", "Билетті жаңартыңыз", "Refresh the pass")}</small>}
  </div>;
}

function Report({ id, t, offline, canBoard }) {
  const [boarded, confirm] = useState(false);
  const [status, set] = useState("");
  async function send(reason) {
    set("busy");
    try {
      await api("bookings/" + id + "/report", { reason });
      if (reason === "boarded") confirm(true);
      set(reason === "boarded" ? "" : "sent");
    } catch { set("failed"); }
  }
  return <>
    {canBoard && (boarded
      ? <small role="status">{t("Посадка подтверждена", "Отыру расталды", "Boarding confirmed")}</small>
      : <button className="secondary" disabled={offline || status === "busy"} onClick={() => send("boarded")}>
        {t("Водитель и машина совпадают · я в салоне", "Жүргізуші мен көлік сәйкес · көлікке отырдым", "Driver and car match · I’m on board")}
      </button>)}
    <details>
    <summary>{t("Сообщить о проблеме", "Мәселе туралы хабарлау", "Report a problem")}</summary>
    <small>{t("Выберите причину, чтобы отправить обращение администратору. Для экстренной помощи звоните 112.",
      "Әкімшіге хабарлау үшін себебін таңдаңыз. Шұғыл көмек үшін 112 нөміріне қоңырау шалыңыз.",
      "Select a reason to notify the administrator. For emergencies call 112.")}</small>
    {[
      ["vehicle", t("Машина не совпадает", "Көлік сәйкес емес", "Vehicle mismatch")],
      ["driver", t("Жалоба на водителя", "Жүргізушіге шағым", "Driver complaint")],
      ["support", t("Нужна поддержка", "Көмек қажет", "Request support")],
    ].map(([key, label]) => <button key={key} className="secondary"
      disabled={offline || status === "busy"} onClick={() => send(key)}>{label}</button>)}
    </details>
    <small role="status">{status === "sent" ? t("Записано в журнал администратора", "Әкімші журналына жазылды", "Recorded in the admin log")
      : status === "failed" ? t("Ошибка отправки", "Жіберу қатесі", "Sending failed") : ""}</small>
  </>;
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
      {b.nanny && !offline && ["arrived", "riding"].includes(b.taxi_status) &&
        <PassengerPin key={b.id + b.taxi_status} b={b} t={t} />}
      {!completed && (
        <a className="ride-sos" href="tel:112">
          SOS · {t("Набрать 112", "112 теру", "Dial 112")}
        </a>
      )}
      {b.taxi_status !== "waiting" && <Report key={b.id} id={b.id} t={t} offline={offline}
        canBoard={!b.nanny && b.taxi_tracking?.vehicle && ["arrived", "riding"].includes(b.taxi_status)} />}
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
