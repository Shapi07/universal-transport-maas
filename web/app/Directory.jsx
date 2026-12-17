import { useState } from "react";
import { ChevronRight, RefreshCw } from "lucide-react";
import { directory } from "./directory.mjs";
import { local, utc } from "./planner.mjs";

const size = 8;
export default function Directory({ rows, t, select, selected, refresh, busy }) {
  const [filters, set] = useState({});
  const [page, turn] = useState(0);
  const roles = {
    PASSENGER: t("Пассажир", "Жолаушы", "Passenger"),
    DRIVER: t("Водитель", "Жүргізуші", "Driver"),
    OPERATOR: t("Оператор", "Оператор", "Operator"),
    ADMIN: t("Администратор", "Әкімші", "Admin"),
  };
  const providers = { email: "Email", google: "Google", demo: t("Демо", "Демо", "Demo") };
  const states = {
    active: t("Доступ открыт", "Қолжетімді", "Enabled"),
    blocked: t("Заблокирован", "Бұғатталған", "Suspended"),
  };
  const periods = [
    t("Всего", "Барлығы", "Total"), t("Сегодня", "Бүгін", "Today"),
    t("7 дней", "7 күн", "7 days"), t("30 дней", "30 күн", "30 days"),
  ];
  const { counts, matches } = directory(rows, filters);
  const pages = Math.ceil(matches.length / size);
  function update(next) {
    set(next);
    turn(0);
    select(null);
  }
  function filter(key, label, values) {
    return (
      <select aria-label={label} value={filters[key] || ""}
        onChange={e => update({...filters, [key]: e.target.value, days: e.target.value === "demo" ? undefined : filters.days})}>
        <option value="">{label}</option>
        {Object.entries(values).map(([id, text]) => <option key={id} value={id}>{text}</option>)}
      </select>
    );
  }
  if (selected) return (
    <div className="user-detail">
      <button disabled={busy} onClick={() => select(null)}>← {t("К списку", "Тізімге", "Back to list")}</button>
      <strong>{selected.user.email}</strong>
      <small>{providers[selected.provider]} · {states[selected.suspended ? "blocked" : "active"]}</small>
      <dl>
        <dt>{t("Регистрация", "Тіркелу", "Registered")}</dt>
        <dd>{local(utc(selected.registered_at))}</dd>
        <dt>{t("Последний вход", "Соңғы кіру", "Last login")}</dt>
        <dd>{selected.last_login ? local(utc(selected.last_login)) : t("Нет данных", "Дерек жоқ", "Unknown")}</dd>
        <dt>{t("Бронирования", "Броньдар", "Bookings")}</dt>
        <dd>{selected.booking_count}</dd>
      </dl>
      <small>{t("Время Актобе · включая отменённые бронирования", "Ақтөбе уақыты · жойылған броньдармен бірге", "Aktobe time · includes cancelled bookings")}</small>
    </div>
  );
  return (
    <section className="directory stack">
      <div className="row justify-between">
        <h3>{t("Регистрации", "Тіркелулер", "Registrations")}</h3>
        <button onClick={refresh} aria-label={t("Обновить", "Жаңарту", "Refresh")}><RefreshCw /></button>
      </div>
      <div className="registration-stats">
        {[0, 1, 7, 30].map((days, i) => (
          <button key={days} aria-pressed={filters.days === days}
            onClick={() => update({...filters, days: filters.days === days ? undefined : days, provider: filters.provider === "demo" ? "" : filters.provider})}>
            <b>{counts[i]}</b>{periods[i]}
          </button>
        ))}
      </div>
      <small>{t("Без демо-аккаунтов · дни по времени Актобе", "Демо аккаунттарсыз · Ақтөбе уақыты", "Excludes demo accounts · Aktobe calendar days")}</small>
      <input type="search" aria-label={t("Поиск пользователей", "Пайдаланушы іздеу", "Search users")}
        placeholder={t("Имя или почта", "Аты немесе пошта", "Name or email")} value={filters.search || ""}
        onChange={e => update({...filters, search: e.target.value})} />
      <div className="user-filters">
        {filter("role", t("Все роли", "Барлық рөлдер", "All roles"), roles)}
        {filter("status", t("Все статусы", "Барлық күйлер", "All statuses"), states)}
        {filter("provider", t("Все способы", "Барлық әдістер", "All methods"),
          providers)}
      </div>
      <div className="row justify-between">
        <strong role="status">{t("Найдено", "Табылды", "Results")} · {matches.length}</strong>
        <button onClick={() => update({})}>{t("Сбросить", "Тазарту", "Reset")}</button>
      </div>
      <ul>
        {matches.slice(page * size, (page + 1) * size).map(row => (
          <li key={row.user.id}>
            <button onClick={() => select(row.user.id)}>
              <span>
                <strong>{row.user.name}</strong>
                <small>{row.user.email}</small>
                <small>{roles[row.user.role]} · {providers[row.provider]} · {local(utc(row.registered_at)).slice(0,10)}</small>
                {row.suspended && <b>{states.blocked}</b>}
              </span>
              <ChevronRight aria-hidden="true" />
            </button>
          </li>
        ))}
      </ul>
      {pages > 1 && <div className="row justify-between">
        <button disabled={!page} onClick={() => turn(page - 1)}>{t("Назад", "Артқа", "Previous")}</button>
        {page + 1} / {pages}
        <button disabled={page + 1 >= pages} onClick={() => turn(page + 1)}>{t("Далее", "Келесі", "Next")}</button>
      </div>}
    </section>
  );
}
