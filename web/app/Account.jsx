import { useEffect, useRef, useState } from "react";
import { Bus, Bike, Car, TrainFront, UserRound } from "lucide-react";
import Script from "next/script";
import { api } from "./planner.mjs";

const icons = {
  person: UserRound,
  bus: Bus,
  train: TrainFront,
  taxi: Car,
  bike: Bike,
};
export function Avatar({ icon }) {
  const Icon = icons[icon] || UserRound;
  return <Icon aria-hidden />;
}

export function GoogleButton({ clientId, login, run }) {
  const ref = useRef(null);
  function init() {
    if (!ref.current) return;
    const google = window.google.accounts.id;
    google.initialize({
      client_id: clientId,
      callback: ({ credential }) =>
        run(async () => login(await api("auth/google", { credential }))),
    });
    google.renderButton(ref.current, {
      type: "standard",
      size: "large",
      shape: "pill",
    });
  }
  return (
    <div>
      <div ref={ref} />
      <Script src="https://accounts.google.com/gsi/client" onReady={init} />
    </div>
  );
}

function Code({ t }) {
  return (
    <label>
      {t("Код из письма", "Хаттағы код", "Email code")}
      <input name="code" required autoComplete="one-time-code" maxLength="64" />
    </label>
  );
}

export function Reset({ t, busy, run, open }) {
  const [email, setEmail] = useState("");
  const [done, setDone] = useState(false);
  if (done)
    return (
      <div className="stack">
        <p role="status">
          {t(
            "Пароль изменён. Войдите снова.",
            "Құпиясөз өзгерді. Қайта кіріңіз.",
            "Password changed. Sign in again.",
          )}
        </p>
        <button className="primary" onClick={() => open("auth")}>
          {t("Войти", "Кіру", "Sign in")}
        </button>
      </div>
    );
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        const data = Object.fromEntries(new FormData(e.currentTarget));
        run(async () => {
          await api(email ? "auth/reset" : "auth/reset/request", data);
          if (email) setDone(true);
          else setEmail(data.email);
        });
      }}
    >
      <label>
        Email
        <input
          name="email"
          type="email"
          required
          readOnly={!!email}
          autoComplete="email"
        />
      </label>
      {email && (
        <>
          <p role="status">
            {t(
              "Если аккаунт существует, код придёт на почту. Он действует 15 минут.",
              "Аккаунт болса, код поштаға келеді. 15 минут жарамды.",
              "If registered, check your inbox for a code valid for 15 minutes.",
            )}
          </p>
          <Code t={t} />
          <label>
            {t("Новый пароль", "Жаңа құпиясөз", "New password")} (12–128)
            <input
              name="password"
              type="password"
              autoComplete="new-password"
              required
              minLength="12"
              maxLength="128"
            />
          </label>
        </>
      )}
      <button className="primary" disabled={busy}>
        {email
          ? t("Сменить пароль", "Құпиясөзді өзгерту", "Change password")
          : t("Получить код", "Код алу", "Send code")}
      </button>
      <button type="button" onClick={() => open("auth")}>
        {t("Назад", "Артқа", "Back")}
      </button>
    </form>
  );
}

export function Profile({ t, user, update, run, busy, mail }) {
  const [info, setInfo] = useState(null);
  const [sent, setSent] = useState(false);
  const [notice, notify] = useState("");
  const [avatar, choose] = useState(user.avatar || "person");
  const demo = user.email.endsWith("@demo.lezdezhet.test");
  useEffect(() => {
    if (demo) return;
    run(async () => {
      const data = await api("auth/profile");
      setInfo(data);
      choose(data.avatar);
    });
  }, []);
  if (demo || !info) return <strong>{user.name}</strong>;
  const names = [
    t("Человек", "Адам", "Person"),
    t("Автобус", "Автобус", "Bus"),
    t("Поезд", "Пойыз", "Train"),
    t("Такси", "Такси", "Taxi"),
    t("Велосипед", "Велосипед", "Bike"),
  ];
  return (
    <>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          const name = e.currentTarget.elements.namedItem("name").value;
          run(async () => {
            const changed = await api("auth/profile", { name, avatar }, "PUT");
            update({ ...user, ...changed });
            notify(t("Профиль сохранён", "Профиль сақталды", "Profile saved"));
          });
        }}
      >
        <label>
          {t("Имя", "Аты", "Name")}
          <input
            required
            name="name"
            maxLength="100"
            defaultValue={user.name}
          />
        </label>
        <div
          className="avatar-row"
          role="group"
          aria-label={t("Аватар", "Аватар", "Avatar")}
        >
          {Object.keys(icons).map((key, i) => (
            <button
              key={key}
              type="button"
              aria-label={names[i]}
              aria-pressed={avatar === key}
              onClick={() => {
                choose(key);
                notify("");
              }}
            >
              <Avatar icon={key} />
            </button>
          ))}
        </div>
        <button className="primary" disabled={busy}>
          {t("Сохранить", "Сақтау", "Save")}
        </button>
      </form>
      <div role="status">{notice}</div>
      {info.verified ? (
        <small>
          ✓ {t("Почта подтверждена", "Пошта расталды", "Email verified")}
        </small>
      ) : (
        mail &&
        (sent ? (
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const code = new FormData(e.currentTarget).get("code");
              run(async () => {
                await api("auth/verify", { code });
                setInfo({ ...info, verified: true });
              });
            }}
          >
            <Code t={t} />
            <button disabled={busy}>
              {t("Подтвердить", "Растау", "Verify")}
            </button>
          </form>
        ) : (
          <button
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api("auth/verify/request", {});
                setSent(true);
              })
            }
          >
            {t("Подтвердить почту", "Поштаны растау", "Verify email")}
          </button>
        ))
      )}
      <details>
        <summary>
          {t("Активные сеансы", "Белсенді сеанстар", "Active sessions")} ·{" "}
          {info.sessions.length}
        </summary>
        {info.sessions.map((s, i) => (
          <p key={i}>
            {s.current
              ? t("Текущий", "Ағымдағы", "Current")
              : t("Другой", "Басқа", "Other")}{" "}
            · {t("до", "дейін", "until")}{" "}
            {new Date(s.expires * 1000).toLocaleString(
              document.documentElement.lang,
              { timeZone: "Asia/Aqtobe" },
            )}
          </p>
        ))}
        {info.sessions.length > 1 && (
          <button
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api("auth/sessions", null, "DELETE");
                setInfo(await api("auth/profile"));
                notify(
                  t(
                    "Остальные сеансы завершены",
                    "Басқа сеанстар аяқталды",
                    "Other sessions ended",
                  ),
                );
              })
            }
          >
            {t(
              "Завершить другие сеансы",
              "Басқа сеанстарды аяқтау",
              "Sign out other sessions",
            )}
          </button>
        )}
      </details>
    </>
  );
}
