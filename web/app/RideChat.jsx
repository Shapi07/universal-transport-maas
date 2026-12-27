import { useEffect, useRef, useState } from "react";
import { MessageCircle, Send, ChevronDown } from "lucide-react";
import { api } from "./planner.mjs";

export default function RideChat({ id, driver = false, t }) {
  const url = "bookings/" + id + "/chat";
  const [open, expand] = useState(false),
    [rows, show] = useState([]),
    [closed, close] = useState(false);
  const [offline, disconnect] = useState(false),
    [sending, busy] = useState(false),
    [draft, write] = useState(""),
    [error, fail] = useState(0);
  const [revision, refresh] = useState(0);
  const list = useRef(null),
    last = useRef(null),
    pending = useRef(null),
    stick = useRef(true),
    editor = useRef(null);
  const unread = rows.filter((m) => !m.mine && !m.read);
  const incoming = unread.at(-1)?.id;
  const latest = rows.at(-1)?.id;
  const title = driver
    ? t("Чат с пассажиром", "Жолаушымен чат", "Passenger chat")
    : t("Чат с водителем", "Жүргізушімен чат", "Driver chat");
  const replies = driver
    ? [
        t("Я на месте", "Мен келдім", "I'm here"),
        t(
          "Буду через 5 минут",
          "5 минутта келемін",
          "I'll be there in 5 minutes",
        ),
        t("Где вас ждать?", "Сізді қайда күтейін?", "Where should I wait?"),
      ]
    : [
        t("Уже выхожу", "Шығып жатырмын", "On my way out"),
        t("Я у входа", "Кіреберістемін", "I'm at the entrance"),
        t("Подождите минуту", "Бір минут күтіңіз", "Please wait a minute"),
      ];
  function expired(e) {
    if (![403, 404].includes(e.status)) return false;
    close(true);
    show([]);
    write("");
    pending.current = null;
    return true;
  }
  useEffect(() => {
    if (closed) return;
    const c = new AbortController();
    let timer,
      running = false;
    async function load() {
      if (running || document.hidden || c.signal.aborted) return;
      clearTimeout(timer);
      running = true;
      try {
        const items = await api(url, null, "GET", c.signal);
        if (!c.signal.aborted) {
          show(items);
          disconnect(false);
        }
      } catch (e) {
        if (!c.signal.aborted && !expired(e)) disconnect(true);
      } finally {
        running = false;
        if (!c.signal.aborted) timer = setTimeout(load, open ? 1800 : 5000);
      }
    }
    load();
    document.addEventListener("visibilitychange", load);
    window.addEventListener("online", load);
    return () => {
      clearTimeout(timer);
      c.abort();
      document.removeEventListener("visibilitychange", load);
      window.removeEventListener("online", load);
    };
  }, [url, open, closed, revision]);
  useEffect(() => {
    if (open && list.current && stick.current)
      list.current.scrollTop = list.current.scrollHeight;
  }, [open, latest]);
  useEffect(() => {
    if (!open || closed || !incoming || !last.current) return;
    const c = new AbortController();
    let visible = false,
      working = false,
      timer;
    async function seen() {
      if (working || document.hidden || !visible || c.signal.aborted) return;
      working = true;
      try {
        await api(url + "/read", { through: incoming }, "POST", c.signal);
        if (!c.signal.aborted) refresh((v) => v + 1);
      } catch (e) {
        working = false;
        if (!c.signal.aborted && !expired(e)) timer = setTimeout(seen, 4000);
      }
    }
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible) seen();
    });
    observer.observe(last.current);
    document.addEventListener("visibilitychange", seen);
    return () => {
      observer.disconnect();
      c.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", seen);
    };
  }, [url, open, closed, incoming]);
  async function send(e) {
    e.preventDefault();
    const text = draft.trim();
    if (!text || sending || closed) return;
    busy(true);
    fail(0);
    try {
      if (pending.current?.text !== text)
        pending.current = { text, nonce: crypto.randomUUID() };
      await api(url, pending.current, "POST");
      pending.current = null;
      stick.current = true;
      write("");
      refresh((v) => v + 1);
    } catch (e) {
      if (!expired(e)) fail(e.status || 1);
    } finally {
      busy(false);
    }
  }
  if (closed)
    return (
      <small role="status">
        {t("Чат закрыт", "Чат жабылды", "Chat closed")}
      </small>
    );
  return (
    <section className="ride-chat">
      <button
        type="button"
        className="chat-toggle"
        aria-expanded={open}
        onClick={() => {
          stick.current = true;
          expand(!open);
        }}
      >
        <MessageCircle size={19} />
        {title}
        {unread.length > 0 && <b aria-live="polite">{unread.length}</b>}
        <ChevronDown className="ml-auto" size={18} />
      </button>
      {open && (
        <>
          <small>
            {driver
              ? t(
                  "Пишите только на стоянке.",
                  "Тек тоқтағанда жазыңыз.",
                  "Only type when parked.",
                ) + " "
              : ""}
            {t(
              "После поездки чат удалится. В общих демо-аккаунтах не пишите личные данные.",
              "Сапардан кейін чат жойылады. Демо чатқа жеке деректерді жазбаңыз.",
              "Chat is deleted after the ride. Keep private details out of shared demo accounts.",
            )}
          </small>
          <div
            className="chat-log"
            role="log"
            aria-label={title}
            ref={list}
            tabIndex={0}
            onScroll={(e) => {
              const el = e.currentTarget;
              stick.current =
                el.scrollHeight - el.clientHeight - el.scrollTop < 42;
            }}
          >
            {!rows.length && (
              <small>
                {t(
                  "Начните разговор",
                  "Әңгіме бастаңыз",
                  "Start a conversation",
                )}
              </small>
            )}
            {rows.map((m) => (
              <div key={m.id} className="chat-bubble" data-mine={m.mine}>
                <span dir="auto">{m.text}</span>
                <small ref={m.id === incoming ? last : null}>
                  {m.time.slice(-5)}{" "}
                  {m.mine &&
                    (m.read
                      ? t("✓✓ Прочитано", "✓✓ Оқылды", "✓✓ Read")
                      : t("✓ Отправлено", "✓ Жіберілді", "✓ Sent"))}
                </small>
              </div>
            ))}
          </div>
          {offline && (
            <small role="status">
              {t(
                "Нет связи. Подключаемся…",
                "Байланыс қалпына келуде…",
                "Reconnecting…",
              )}
            </small>
          )}
          <div className="chat-replies">
            {replies.map((text) => (
              <button
                key={text}
                type="button"
                disabled={sending}
                onClick={() => {
                  write(text);
                  fail(0);
                  editor.current.focus();
                }}
              >
                {text}
              </button>
            ))}
          </div>
          <form onSubmit={send}>
            <input
              ref={editor}
              maxLength={500}
              disabled={sending}
              value={draft}
              onChange={(e) => {
                write(e.target.value);
                fail(0);
              }}
              autoComplete="off"
              aria-label={t("Сообщение", "Хабарлама", "Message")}
              placeholder={t("Сообщение…", "Хабарлама…", "Message…")}
            />
            <button
              disabled={!draft.trim() || sending}
              aria-label={t("Отправить", "Жіберу", "Send")}
            >
              <Send size={18} />
            </button>
          </form>
          {error !== 0 && (
            <small role="alert">
              {error === 429
                ? t(
                    "Подождите несколько секунд",
                    "Бірнеше секунд күтіңіз",
                    "Wait a few seconds",
                  )
                : t(
                    "Не отправлено. Повторите попытку.",
                    "Жіберілмеді. Қайталаңыз.",
                    "Not sent. Retry.",
                  )}
            </small>
          )}
        </>
      )}
    </section>
  );
}
