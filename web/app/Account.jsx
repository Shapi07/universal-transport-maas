import { useEffect, useRef, useState } from "react";
import { Eye, EyeOff, Bus, Bike, Car, TrainFront, UserRound } from "lucide-react";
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

export function Password({ t, fresh = false, reset = false }) {
  const [visible, show] = useState(false);
  const [value, change] = useState("");
  const [repeat, confirm] = useState("");
  const mismatch = t("Пароли не совпадают", "Құпиясөздер сәйкес емес", "Passwords do not match");
  return <>
    <div className="secret">
      <label>
        {reset ? t("Новый пароль", "Жаңа құпиясөз", "New password") : t("Пароль", "Құпиясөз", "Password")}
        <input name="password" type={visible ? "text" : "password"} required
          autoComplete={fresh ? "new-password" : "current-password"}
          minLength={fresh ? 12 : 1} maxLength={128} value={value}
          onChange={e => change(e.target.value)} />
      </label>
      <button type="button" aria-label={visible ? t("Скрыть пароль","Құпиясөзді жасыру","Hide password")
        : t("Показать пароль","Құпиясөзді көрсету","Show password")} onClick={() => show(!visible)}>
        {visible ? <EyeOff /> : <Eye />}
      </button>
    </div>
    {fresh && <>
      <small>{t("От 12 до 128 символов", "12–128 таңба", "12–128 characters")} · {Array.from(value).length}/128</small>
      <label>{t("Повторите пароль", "Құпиясөзді қайталаңыз", "Confirm password")}
        <input name="confirmation" type={visible ? "text" : "password"} required
          autoComplete="new-password" maxLength={128} value={repeat}
          ref={el => el?.setCustomValidity(repeat && value !== repeat ? mismatch : "")}
          onChange={e => confirm(e.target.value)} />
      </label>
      {repeat && repeat !== value && <small role="alert" className="error">{mismatch}</small>}
    </>}
  </>;
}

function RecoveryKey({ t, busy, run, exists }) {
  const [key, save] = useState("");
  const [issued, mark] = useState(exists);
  const title = t("Резервный ключ", "Резервтік кілт", "Recovery key");
  return <details className="recovery" onToggle={e => { if (!e.currentTarget.open) save(""); }}>
    <summary>{title}</summary>
    {key ? <div className="stack">
      <p role="status">{t("Сохраните ключ в менеджере паролей. После закрытия он исчезнет.",
        "Кілтті құпиясөз менеджеріне сақтаңыз. Жапқан соң ол көрінбейді.",
        "Save this key in a password manager. You cannot view it again after closing.")}</p>
      <input aria-label={title} readOnly value={key} onFocus={e => e.target.select()} />
      <button className="secondary" onClick={() => save("")}>{t("Готово","Дайын","Done")}</button>
    </div> : <form className="stack" onSubmit={e => {
      e.preventDefault();
      const form = e.currentTarget;
      const password = form.elements.password.value;
      run(async () => {
        const data = await api("auth/recovery-key", {password});
        form.reset();
        save(data.key);
        mark(true);
      });
    }}>
      <p>{t("Одноразовый ключ на год для сброса пароля без почты. Новый ключ отменяет предыдущий.",
        "Поштасыз құпиясөзді жаңартуға арналған бір реттік кілт бір жыл жарамды. Жаңа кілт ескісін жояды.",
        "One use within a year to reset without email. A new key replaces the previous one.")}</p>
      <Password t={t} />
      <button className="secondary" disabled={busy}>{issued ? t("Заменить ключ","Кілтті ауыстыру","Replace key")
        : t("Создать ключ","Кілт жасау","Create key")}</button>
    </form>}
  </details>;
}

export function Reset({ t, busy, run, open, mail }) {
  const [useKey, setKey] = useState(!mail);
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
          delete data.confirmation;
          await api(useKey ? "auth/recover" : email ? "auth/reset" : "auth/reset/request", data);
          if (email || useKey) setDone(true);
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
        </>
      )}
      {useKey && <>
        <p>{t("Введите ключ, созданный заранее в профиле. Для аккаунта Google вернитесь ко входу через Google.",
          "Профильде бұрын жасалған кілтті енгізіңіз. Google аккаунты үшін Google арқылы кіріңіз.",
          "Use the key saved from your profile. For a Google account, go back and sign in with Google.")}</p>
        <label>{t("Резервный ключ","Резервтік кілт","Recovery key")}
          <input name="code" type="password" autoComplete="off" required maxLength={64}/>
        </label>
      </>}
      {(useKey || email) && <Password t={t} fresh reset />}
      <button className="primary" disabled={busy}>
        {useKey || email
          ? t("Сменить пароль", "Құпиясөзді өзгерту", "Change password")
          : t("Получить код", "Код алу", "Send code")}
      </button>
      {mail && <button disabled={busy} type="button" className="link"
        onClick={() => {setEmail(""); setKey(!useKey);}}>
        {useKey ? t("Получить код по почте","Поштаға код алу","Email a code")
          : t("Использовать резервный ключ","Резервтік кілтті қолдану","Use recovery key")}
      </button>}
      {email && <button type="button" disabled={busy} onClick={() => setEmail("")}>
        {t("Изменить адрес или запросить код снова", "Мекенжайды өзгерту немесе кодты қайта сұрату", "Edit email or request another code")}
      </button>}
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
  if (demo || !info) return null;
  const names = [
    t("Человек", "Адам", "Person"),
    t("Автобус", "Автобус", "Bus"),
    t("Поезд", "Пойыз", "Train"),
    t("Такси", "Такси", "Taxi"),
    t("Велосипед", "Велосипед", "Bike"),
  ];
  return (
    <>
      {!info.google && user.role !== "ADMIN" &&
        <RecoveryKey t={t} busy={busy} run={run} exists={info.has_key} />}
      <form
        className="stack profile-edit"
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
