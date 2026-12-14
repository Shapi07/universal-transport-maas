"use client";
import { useEffect, useState, useRef } from "react";
import {
  MapPin,
  Clock3,
  Route,
  Ticket,
  UserRound,
  Contrast,
  Moon,
  Sun,
  ChevronDown,
  ArrowRight,
  Settings2,
  X,
  LogOut,
} from "lucide-react";
import { useTrips } from "./TripUpdates";
import Driver from "./Driver";
import Planner from "./Planner.jsx";
import { api } from "./planner.mjs";
import { Board, Passes, Staff } from "./Panels";

export default function Home() {
  const [lang, L] = useState(0),
    [dark, setDark] = useState(false),
    [contrast, C] = useState(false),
    [user, U] = useState(),
    [modal, M] = useState(""),
    [error, E] = useState(""),
    [busy, B] = useState(false),
    [reg, R] = useState(false);
  const driver = user?.role === "DRIVER";
  const trips = useTrips(user, modal === "passes");
  const dialog = useRef(null);
  const t = (...s) => s[lang] || s[0];
  const resume = useRef("");
  function open(m, after = "") {
    if (m === "auth") resume.current = after;
    E("");
    R(false);
    M(m);
  }
  useEffect(() => {
    L(+localStorage.langIndex || 0);
    setDark(localStorage.theme === "dark");
    C(localStorage.contrast === "1");
    if (sessionStorage.session)
      api("auth/me")
        .then(U)
        .catch(() => {
          sessionStorage.removeItem("session");
          U(null);
        });
    else U(null);
  }, []);
  useEffect(() => {
    document.documentElement.lang = ["ru", "kk", "en"][lang];
  }, [lang]);
  useEffect(() => {
    const d = dialog.current;
    if (modal && !d.open) d.showModal();
    if (!modal) d.close();
    d.scrollTop = 0;
  }, [modal]);
  async function run(fn) {
    if (busy) return;
    B(true);
    E("");
    try {
      await fn();
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  const auth = (e) => {
    e.preventDefault();
    const { email, password, name } = Object.fromEntries(
      new FormData(e.currentTarget),
    );
    run(async () => {
      if (reg) await api("auth/register", { email, password, name });
      const { token } = await api("auth/login", { email, password });
      sessionStorage.session = token;
      const u = await api("auth/me");
      U(u);
      open(
        u.role === "DRIVER"
          ? ""
          : u.role === "PASSENGER"
            ? resume.current
            : "staff",
      );
    });
  };
  const titles = {
    board: t("Расписание", "Кесте", "Timetable"),
    passes: t("Мои билеты", "Билеттерім", "My passes"),
    auth: reg
      ? t("Регистрация", "Тіркелу", "Register")
      : t("Вход", "Кіру", "Sign in"),
    profile: t("Профиль", "Профиль", "Profile"),
    staff: driver
      ? t("Кабинет водителя", "Жүргізуші кабинеті", "Driver dashboard")
      : user?.role === "ADMIN"
        ? t("Администратор", "Әкімші", "Admin")
        : t("Оператор", "Оператор", "Operator"),
    route: t("Детали поездки", "Сапар мәліметтері", "Journey details"),
  };
  const props = { t, user, open, run, busy, modal };
  return (
    <div
      className={["shell", dark ? "dark" : "", contrast ? "contrast" : ""]
        .filter(Boolean)
        .join(" ")}
    >
      <header>
        <div className="bar">
          <a href="/" className="brand">
            <svg width="39" height="40" viewBox="0 0 40 40" aria-hidden>
              <rect width="40" height="40" rx="13" fill="var(--pink)" />
              <path
                d="M8 24L18 9H32L22 23H30L26 30H10L21 16H19L14 24Z"
                fill="var(--on-pink)"
              />
            </svg>
            <span>
              Lezde<b>ZheT</b>
            </span>
          </a>
          {!driver && (
            <nav>
              {[
                [Route, t("Маршруты", "Бағыттар", "Routes"), ""],
                [Clock3, titles.board, "board"],
                user && user.role !== "PASSENGER"
                  ? [Settings2, titles.staff, "staff"]
                  : [Ticket, titles.passes, "passes"],
              ].map(([Icon, label, id]) => (
                <button
                  key={id}
                  className={!id ? "active" : ""}
                  onClick={() =>
                    id === "passes" && !user ? open("auth", "passes") : open(id)
                  }
                >
                  <Icon />
                  {label}
                </button>
              ))}
            </nav>
          )}
          <div className="tools">
            <span className="city">
              <MapPin />
              {t("Актобе", "Ақтөбе", "Aktobe")}
            </span>
            <label className="lang">
              {["RU", "KZ", "EN"][lang]}
              <ChevronDown size={14} />
              <select
                aria-label="Язык / Тіл / Language"
                value={lang}
                onChange={(e) => {
                  L(+e.target.value);
                  localStorage.langIndex = e.target.value;
                }}
              >
                {["Русский", "Қазақша", "English"].map((x, i) => (
                  <option value={i} key={x}>
                    {x}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="theme-toggle"
              title={
                dark
                  ? t("Светлая тема", "Жарық режим", "Light theme")
                  : t("Тёмная тема", "Қараңғы режим", "Dark theme")
              }
              aria-label={t("Тёмная тема", "Қараңғы режим", "Dark theme")}
              aria-pressed={dark}
              onClick={() => {
                setDark(!dark);
                localStorage.theme = dark ? "light" : "dark";
              }}
            >
              {dark ? <Sun size={20} /> : <Moon size={20} />}
            </button>
            <button
              aria-label={t("Контраст", "Контраст", "Contrast")}
              aria-pressed={contrast}
              onClick={() => {
                C(!contrast);
                localStorage.contrast = contrast ? "0" : "1";
              }}
            >
              <Contrast />
            </button>
            <button
              aria-label={user?.name || t("Войти", "Кіру", "Sign in")}
              className="login"
              onClick={() => open(user ? "profile" : "auth")}
            >
              <UserRound />
              <span>{user?.name || t("Войти", "Кіру", "Sign in")}</span>
            </button>
          </div>
        </div>
      </header>
      <div role="status" aria-live="polite">
        {user?.role === "PASSENGER" && !modal && !!trips.unread?.length && (
          <button className="trip-alert" onClick={() => open("passes")}>
            <Ticket size={18} />
            {t(
              "Изменения в поездках",
              "Сапардағы өзгерістер",
              "Trip updates",
            )}{" "}
            · {trips.unread.length}
            <ArrowRight size={16} />
          </button>
        )}
      </div>
      <main className={driver ? "driver-main" : ""}>
        {driver ? (
          <Driver t={t} user={user} />
        ) : (
          <Planner {...props} dialog={modal === "route" ? dialog : null} />
        )}
      </main>
      <dialog
        ref={dialog}
        aria-labelledby="title"
        onCancel={() => open("")}
        onClick={(e) => {
          if (e.target === dialog.current) open("");
        }}
      >
        <div className="sheet">
          <div className="row justify-between">
            <h2 id="title">{titles[modal]}</h2>
            <button
              aria-label={t("Закрыть", "Жабу", "Close")}
              onClick={() => open("")}
            >
              <X />
            </button>
          </div>
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          {modal === "auth" && (
            <form onSubmit={auth} className="stack">
              {reg && (
                <label>
                  {t("Имя", "Аты", "Name")}
                  <input name="name" required maxLength="100" />
                </label>
              )}
              <label>
                Email
                <input
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                />
              </label>
              <label>
                {t("Пароль", "Құпиясөз", "Password")}
                <input
                  name="password"
                  type="password"
                  autoComplete={reg ? "new-password" : "current-password"}
                  required
                  minLength={reg ? 12 : 1}
                  maxLength="128"
                  placeholder={
                    reg
                      ? t(
                          "Минимум 12 символов",
                          "Кемінде 12 таңба",
                          "12 characters minimum",
                        )
                      : ""
                  }
                />
              </label>
              <button className="primary" disabled={busy}>
                {reg
                  ? t("Создать аккаунт", "Тіркелу", "Create account")
                  : t("Войти", "Кіру", "Sign in")}
                <ArrowRight />
              </button>
              <button
                type="button"
                className="link"
                onClick={() => {
                  R(!reg);
                  E("");
                }}
              >
                {reg
                  ? t("Уже есть аккаунт", "Аккаунтым бар", "Sign in instead")
                  : t("Зарегистрироваться", "Тіркелу", "Register")}
              </button>
            </form>
          )}
          {modal === "profile" && user && (
            <div className="stack">
              <strong>{user.name}</strong>
              <p>
                {user.email} · {user.role}
              </p>
              <button
                className="secondary"
                onClick={() =>
                  open(
                    driver
                      ? ""
                      : user.role === "PASSENGER"
                        ? "passes"
                        : "staff",
                  )
                }
              >
                <Settings2 />
                {user.role === "PASSENGER" ? titles.passes : titles.staff}
              </button>
              <button
                onClick={() =>
                  run(async () => {
                    try {
                      await api("auth/logout", {});
                    } finally {
                      sessionStorage.removeItem("session");
                      location.reload();
                    }
                  })
                }
              >
                <LogOut />
                {t("Выйти", "Шығу", "Sign out")}
              </button>
            </div>
          )}
          {modal === "board" && <Board {...props} />}
          {modal === "passes" && user && <Passes {...props} trips={trips} />}
          {modal === "staff" && user && <Staff {...props} />}
          <div id="details" />
        </div>
      </dialog>
    </div>
  );
}
