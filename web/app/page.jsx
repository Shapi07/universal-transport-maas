"use client";
import { useEffect, useState, useRef } from "react";
import {
  Download, Bell, WalletCards, UserRound,
  Map as MapIcon,
  MapPin,
  Clock3,
  Route,
  Ticket,
  Contrast,
  Moon,
  Sun,
  ChevronDown,
  ArrowRight,
  Settings2,
  X,
  LogOut,
} from "lucide-react";
import { useSheetDrag } from "./useSheetDrag";
import { Avatar, Profile, GoogleButton, Reset, Password } from "./Account";
import { useInbox, InboxBell, Inbox } from "./Notifications";
import { useTrips } from "./TripUpdates";
import dynamic from "next/dynamic";
import Wallet from "./Wallet";
import { useBenefit, BenefitPanel } from "./Benefits";
import Planner from "./Planner.jsx";
import { api, clearSession } from "./planner.mjs";
// Keep role-specific screens and ticket tools out of the initial map bundle.
const Analytics = dynamic(() => import("./Analytics"));
const Driver = dynamic(() => import("./Driver"));
const Board = dynamic(() => import("./Panels").then(m => m.Board));
const Passes = dynamic(() => import("./Panels").then(m => m.Passes));
const Staff = dynamic(() => import("./Panels").then(m => m.Staff));

export default function Home() {
  const [lang, L] = useState(0),
    [dark, setDark] = useState(false),
    [contrast, C] = useState(false),
    [user, U] = useState(),
    [modal, M] = useState(""),
    [error, E] = useState(""),
    [busy, B] = useState(false),
    [reg, R] = useState(false);
  const [mobile, setMobile] = useState(false);
  useEffect(() => {
    const media = matchMedia("(max-width: 860px)");
    const sync = () => setMobile(media.matches);
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);
  const rose = mobile && (!user || user.role === "PASSENGER");
  const [offline, setOffline] = useState(false);
  const [mapFirst, setMapFirst] = useState(false);
  const [options, setOptions] = useState({});
  const [prompt, setPrompt] = useState(null);
  const [installed, setInstalled] = useState(false);
  useEffect(() => {
    setInstalled(
      !!navigator.standalone ||
        matchMedia("(display-mode: standalone)").matches,
    );
    if ("serviceWorker" in navigator && process.env.NODE_ENV === "production")
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    function ready(e) {
      e.preventDefault();
      setPrompt(e);
    }
    function done() {
      setInstalled(true);
      setPrompt(null);
    }
    window.addEventListener("beforeinstallprompt", ready);
    window.addEventListener("appinstalled", done);
    return () => {
      window.removeEventListener("beforeinstallprompt", ready);
      window.removeEventListener("appinstalled", done);
    };
  }, []);
  const driver = user?.role === "DRIVER";
  const inbox = useInbox(user, modal);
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
    let timer;
    const c = new AbortController();
    function disconnect() {
      setOffline(true);
    }
    function connect() {
      clearTimeout(timer);
      setOffline(!navigator.onLine);
      const token = sessionStorage.session;
      api("auth/options", null, "GET", c.signal)
        .then(setOptions)
        .catch(() => {});
      if (!token) {
        U(null);
        return;
      }
      api("auth/me", null, "GET", c.signal)
        .then((u) => {
          if (!c.signal.aborted && token === sessionStorage.session) U(u);
        })
        .catch((e) => {
          if (c.signal.aborted || token !== sessionStorage.session) return;
          if (e.status === 401) {
            clearSession();
            U(null);
          } else {
            setOffline(true);
            timer = setTimeout(connect, 10000);
          }
        });
    }
    connect();
    window.addEventListener("offline", disconnect);
    window.addEventListener("online", connect);
    return () => {
      clearTimeout(timer);
      c.abort();
      window.removeEventListener("offline", disconnect);
      window.removeEventListener("online", connect);
    };
  }, []);
  useEffect(() => {
    if (!user?.session_expires_at) return;
    const token = sessionStorage.session;
    const deadline = user.session_expires_at * 1000;
    sessionStorage.setItem("lez.deadline", String(deadline));
    function expire() {
      if (token === sessionStorage.session && Date.now() >= deadline) {
        clearSession();
        location.reload();
      }
    }
    const timeout = setTimeout(expire, Math.max(0, deadline - Date.now()));
    document.addEventListener("visibilitychange", expire);
    window.addEventListener("pageshow", expire);
    return () => {
      clearTimeout(timeout);
      document.removeEventListener("visibilitychange", expire);
      window.removeEventListener("pageshow", expire);
    };
  }, [user?.session_expires_at, user?.id]);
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
      E(
        e.status === 402
          ? t(
              "Недостаточно демосредств. Пополните кошелёк в профиле или в билетах.",
              "Демо қаражат жеткіліксіз. Әмиянды профильде немесе билеттерде толықтырыңыз.",
              "Insufficient demo funds. Top up in your profile or passes.",
            )
          : e.status === 429
            ? t("Слишком много попыток. Повторите через минуту.",
                "Әрекет тым көп. Бір минуттан кейін қайталаңыз.",
                "Too many attempts. Try again in a minute.")
          : e.message === "Invalid or expired code."
            ? t("Неверный или просроченный ключ или код.", "Кілт немесе код қате не мерзімі өткен.", "Invalid or expired key or code.")
          : e.message === "Invalid password." || (modal === "auth" && e.status === 401)
            ? t("Проверьте email и пароль.", "Пошта мен құпиясөзді тексеріңіз.", "Check your email and password.")
          : e.message === "An account with this email already exists."
            ? t("Этот email уже зарегистрирован. Войдите в аккаунт.", "Бұл пошта тіркелген. Аккаунтқа кіріңіз.", "Email already registered. Sign in instead.")
          : e.message,
      );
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
      await login(await api("auth/login", { email, password }));
    });
  };
  async function login({ token }) {
    clearSession();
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
  }
  const titles = {
    wallet: t("Кошелёк", "Әмиян", "Wallet"),
    analytics: t("Аналитика", "Талдау", "Analytics"),
    notifications: t("Уведомления", "Хабарламалар", "Notifications"),
    reset: t(
      "Восстановление доступа",
      "Құпиясөзді қалпына келтіру",
      "Reset password",
    ),
    install: t("Установить LezdeZheT", "LezdeZheT орнату", "Install LezdeZheT"),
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
  const [benefit, refreshBenefit] = useBenefit(user, modal);
  const pullable = ["board", "install", "passes", "route"].includes(modal);
  const sheetDrag = useSheetDrag((dy) => {
    if (dy > 96) open("");
  }, true);
  const mapButton = useRef(null);
  const installButton = !installed && (
      <button
        className="install-app"
        aria-label={titles.install}
        onClick={() => open("install")}
      >
        <Download />
        <span>{t("Установить", "Орнату", "Install")}</span>
      </button>
    );
  const themeButton = (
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
  );
  const languageControl = (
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
  );
  const contrastButton = (<button
    aria-label={t("Контраст", "Контраст", "Contrast")}
    aria-pressed={contrast}
    onClick={() => {
      C(!contrast);
      localStorage.contrast = contrast ? "0" : "1";
    }}
  >
    <Contrast />
  </button>);
  const props = {
    extras: rose && <div className="rose-tools">
      <button onClick={() => open("board")}><Clock3 />{titles.board}</button>
      {installButton}
      {contrastButton}
    </div>,
    mapButton,
    mapFirst,
    setMapFirst,
    benefit,
    refreshBenefit,
    t,
    user,
    open,
    run,
    busy,
    modal,
  };
  return (
    <div
      className={["shell", rose ? "rose" : "", dark ? "dark" : "", contrast ? "contrast" : ""]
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
            <nav aria-label={t("Навигация", "Навигация", "Navigation")}>
              {(rose ? [
                [MapIcon, t("Карта","Карта","Map"), "map"],
                [Ticket, t("Билеты","Билеттер","Tickets"), "passes"],
                [WalletCards, titles.wallet, "wallet"],
                [UserRound, titles.profile, "profile"],
              ] : [
                [Route, t("Маршруты", "Бағыттар", "Routes"), ""],
                [MapIcon, t("На карте", "Картада", "Map view"), "map"],
                [Clock3, titles.board, "board"],
                user && user.role !== "PASSENGER"
                  ? [Settings2, titles.staff, "staff"]
                  : [Ticket, titles.passes, "passes"],
              ]).map(([Icon, label, id]) => (
                <button
                  key={id}
                  aria-label={id === "passes" ? titles.passes : undefined}
                  className={id === "map" ? (rose && !modal ? "map-tab active" : "map-tab") : modal === id ? "active" : ""}
                  aria-current={modal === id ? "page" : undefined}
                  onClick={() => {
                    if (id === "map") return mapButton.current?.click();
                    if (!id) {
                      setMapFirst(false);
                      window.scrollTo({ top: 0, behavior: "instant" });
                    }
                    if (["passes","profile","wallet"].includes(id) && !user) open("auth", id);
                    else open(id);
                  }}
                >
                  <Icon />
                  {label}
                </button>
              ))}
              {!rose && installButton}
            </nav>
          )}
          <div className="tools">
            {rose && !inbox.enabled && <button aria-label={titles.notifications} onClick={() => open("auth", "notifications")}><Bell /></button>}
            {inbox.enabled && (
              <InboxBell
                inbox={inbox}
                title={titles.notifications}
                t={t}
                open={open}
              />
            )}
            <span className="city">
              <MapPin />
              {t("Актобе", "Ақтөбе", "Aktobe")}
            </span>
            {languageControl}
            {themeButton}
            {!rose && contrastButton}
            <button
              aria-label={user?.name || t("Войти", "Кіру", "Sign in")}
              className="login"
              onClick={() => open(user ? "profile" : "auth")}
            >
              <Avatar icon={user?.avatar} />
              <span>{user?.name || t("Войти", "Кіру", "Sign in")}</span>
            </button>
          </div>
        </div>
      </header>
      <div role="status" aria-live="polite">
        {offline && (
          <p className="offline-banner">
            {t(
              "Нет связи. Данные могут устареть.",
              "Байланыс жоқ. Деректер ескіруі мүмкін.",
              "Offline. Data may be out of date.",
            )}
          </p>
        )}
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
      <main
        className={
          driver
            ? "driver-main"
            : mapFirst
              ? "journey-home map-first"
              : "journey-home"
        }
      >
        {driver ? (
          <Driver t={t} user={user} />
        ) : (
          <Planner {...props} dialog={modal === "route" ? dialog : null} />
        )}
      </main>
      <dialog
        data-panel={modal}
        ref={dialog}
        aria-labelledby="title"
        onCancel={() => open("")}
        onClick={(e) => {
          if (e.target === dialog.current) open("");
        }}
      >
        <div className="sheet">
          <div className="row justify-between" {...(pullable ? sheetDrag : {})}
               data-pullable={pullable || undefined}>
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
          {modal === "profile" && user && (
            <section className="profile-identity">
              <span><Avatar icon={user.avatar} /></span>
              <div>
                <small>{({
                  PASSENGER: t("Пассажир", "Жолаушы", "Passenger"),
                  DRIVER: t("Водитель", "Жүргізуші", "Driver"),
                  OPERATOR: t("Оператор", "Оператор", "Operator"),
                  ADMIN: t("Администратор", "Әкімші", "Admin"),
                })[user.role] || user.role}</small>
                <strong>{user.name}</strong>
                <small>{user.email}</small>
              </div>
            </section>
          )}
          {modal === "profile" && user && (
            <section className="profile-settings">
              <h3>{t("Настройки", "Баптаулар", "Settings")}</h3>
              <div>
                {t("Язык", "Тіл", "Language")}
                {languageControl}
              </div>
              <div>
                {t("Тёмная тема", "Қараңғы режим", "Dark theme")}
                {themeButton}
              </div>
              <div>
                {t("Контраст", "Контраст", "Contrast")}
                {contrastButton}
              </div>
            </section>
          )}
          {(modal === "profile" || modal === "passes" || modal === "wallet") && (
            <Wallet
              initiallyOpen={modal === "wallet"}
              key={
                modal +
                "-" +
                user?.id +
                "-" +
                (modal === "passes"
                  ? trips.rows?.map((b) => b.id + ":" + b.status).join()
                  : "")
              }
              t={t}
              user={user}
            />
          )}
          {modal === "install" && (
            <div className="stack install-guide">
              <div className="row">
                <img src="/app-180.png" width="60" height="60" alt="" />
                <strong>LezdeZheT · {t("Актобе", "Ақтөбе", "Aktobe")}</strong>
              </div>
              {prompt && (
                <button
                  className="primary"
                  onClick={async () => {
                    setPrompt(null);
                    try {
                      await prompt.prompt();
                      if ((await prompt.userChoice).outcome === "accepted")
                        open("");
                    } catch {
                      /* Browser menu remains available. */
                    }
                  }}
                >
                  {t("Установить", "Орнату", "Install")}
                </button>
              )}
              <p>
                <b>iPhone · iPad</b>
                <br />
                {t(
                  "В Safari нажмите «Поделиться» → «На экран Домой» → «Добавить».",
                  "Safari ішінде «Бөлісу» → «Басты экранға қосу» тармағын таңдаңыз.",
                  "In Safari, tap Share → Add to Home Screen → Add.",
                )}
              </p>
              <p>
                <b>Android</b>
                <br />
                {t(
                  "В меню Chrome выберите «Добавить на главный экран» или «Установить приложение».",
                  "Chrome мәзірінен «Басты экранға қосу» не «Орнату» тармағын таңдаңыз.",
                  "Open the Chrome menu and choose Add to Home screen or Install app.",
                )}
              </p>
              <p>
                <b>Windows · macOS</b>
                <br />
                {t(
                  "В Chrome или Edge нажмите значок установки в адресной строке. В Safari выберите «Файл» → «Добавить в Dock».",
                  "Chrome немесе Edge мекенжай жолағындағы орнату белгісін басыңыз. Safari ішінде «Файл» → «Dock-қа қосу».",
                  "Use the install icon in Chrome or Edge. In Safari choose File → Add to Dock.",
                )}
              </p>
              <small>
                {t(
                  "Для поиска и покупки нужен интернет.",
                  "Іздеу және сатып алу үшін интернет қажет.",
                  "Search and booking require internet access.",
                )}
              </small>
            </div>
          )}
          {modal === "auth" && (
            <form onSubmit={auth} className="stack">
              {reg && (
                <label>
                  {t("Имя", "Аты", "Name")}
                  <input name="name" autoComplete="name" required pattern=".*\S.*" maxLength="100" />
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
              <Password key={String(reg)} t={t} fresh={reg} />
              {reg && <small>{t("После регистрации сохраните резервный ключ в профиле для восстановления пароля.",
                "Тіркелген соң құпиясөзді қалпына келтіру үшін профильдегі резервтік кілтті сақтаңыз.",
                "After signing up, save a recovery key from your profile to reset your password.")}</small>}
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
          {modal === "auth" && !reg && (
            <div className="stack">
              <button className="link" onClick={() => open("reset")}>
                  {t(
                    "Забыли пароль?",
                    "Құпиясөзді ұмыттыңыз ба?",
                    "Forgot password?",
                  )}
                </button>
              {options.google && (
                <GoogleButton
                  clientId={options.google}
                  login={login}
                  run={run}
                />
              )}
            </div>
          )}
          {modal === "reset" && <Reset {...props} mail={options.mail} />}
          {modal === "profile" && user && (
            <div className="stack">
              <BenefitPanel {...props} />
              <Profile {...props} update={U} mail={options.mail} />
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
                      clearSession();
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
          {modal === "notifications" && inbox.enabled && (
            <Inbox {...props} inbox={inbox} />
          )}
          {modal === "board" && <Board {...props} />}
          {modal === "passes" && user && <Passes {...props} trips={trips} />}
          {modal === "analytics" &&
            ["ADMIN", "OPERATOR"].includes(user?.role) && (
              <Analytics {...props} />
            )}
          {modal === "staff" && user && <Staff {...props} themeButton={themeButton} />}
          <div id="details" />
        </div>
      </dialog>
    </div>
  );
}
