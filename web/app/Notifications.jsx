import { useEffect, useRef, useState } from "react";
import { Bell, CheckCheck, CarFront, Clock3, Ticket } from "lucide-react";
import { api } from "./planner.mjs";

const labels = {
  chat: ["Новое сообщение в чате поездки", "Сапар чатында жаңа хабарлама", "New ride chat message"],
  offer: ["Новый заказ такси", "Жаңа такси тапсырысы", "New taxi request"],
  booked: ["Бронирование подтверждено", "Бронь расталды", "Booking confirmed"],
  accepted: [
    "Водитель принял заказ",
    "Жүргізуші тапсырысты қабылдады",
    "Driver accepted your ride",
  ],
  near: ["Водитель рядом", "Жүргізуші жақын", "Driver is nearby"],
  arrived: ["Водитель прибыл", "Жүргізуші келді", "Driver has arrived"],
  riding: ["Поездка началась", "Сапар басталды", "Ride started"],
  completed: ["Поездка завершена", "Сапар аяқталды", "Ride completed"],
  cancelled: ["Заказ отменён", "Тапсырыс тоқтатылды", "Ride cancelled"],
  refund: [
    "Поездка отменена. Возврат",
    "Сапар тоқтатылды. Қайтарым",
    "Trip cancelled. Refund",
  ],
  transfer: [
    "Пересадка через 5 минут",
    "5 минуттан кейін ауысу",
    "Transfer in 5 minutes",
  ],
  delay: ["Задержка рейса", "Рейс кешігеді", "Departure delayed"],
  disrupted: ["Рейс отменён", "Рейс тоқтатылды", "Departure cancelled"],
  recovered: ["Пересадка восстановлена", "Ауысу қалпына келтірілді", "Connection restored"],
  shift: ["Новое время подачи", "Жаңа келу уақыты", "New pickup time"],
  help: [
    "Проверьте пересадку в билете",
    "Билеттегі ауысуды тексеріңіз",
    "Check your connection",
  ],
};

function message(t, item) {
  const unit =
    item.kind === "refund"
      ? " ₸"
      : item.kind === "delay"
        ? t(" мин", " мин", " min")
        : ["shift", "recovered"].includes(item.kind)
          ? " · 0 ₸"
          : "";
  return (
    t(...(labels[item.kind] || ["Поездка", "Сапар", "Trip"])) + (item.detail ? " · " + item.detail + unit : "")
  );
}

export function useInbox(user, modal) {
  const id = ["PASSENGER", "DRIVER"].includes(user?.role) ? user.id : null;
  const [data, setData] = useState(null);
  const [toast, show] = useState(null);
  const [offset, setOffset] = useState(0);
  const [version, refresh] = useState(0);
  const previous = useRef(null);
  const opened = modal === "notifications";
  useEffect(() => {
    if (!opened) setOffset(0);
    if (!id) {
      previous.current = null;
      setData(null);
      show(null);
      return;
    }
    const controller = new AbortController();
    let timer,
      pending = false;
    async function poll() {
      if (pending || document.hidden || controller.signal.aborted) return;
      clearTimeout(timer);
      pending = true;
      try {
        const feed = await api(
          opened
            ? "notifications?limit=30&offset=" + offset
            : "notifications?limit=1",
          null,
          "GET",
          controller.signal,
        );
        if (controller.signal.aborted) return;
        const latest = feed.items[0];
        if (
          previous.current?.id === id &&
          latest &&
          !latest.read &&
          latest.id !== previous.current.latest &&
          !modal
        )
          show(latest);
        if (!offset) previous.current = { id, latest: latest?.id };
        setData({ ...feed, id, offset, opened });
      } catch {
        if (!controller.signal.aborted)
          setData((old) => ({
            ...(old?.id === id ? old : {}),
            id,
            offline: true,
          }));
      } finally {
        pending = false;
        if (!controller.signal.aborted) timer = setTimeout(poll, 4000);
      }
    }
    poll();
    document.addEventListener("visibilitychange", poll);
    window.addEventListener("online", poll);
    return () => {
      controller.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", poll);
      window.removeEventListener("online", poll);
    };
  }, [id, modal, offset, version]);
  useEffect(() => {
    if (modal) show(null);
    if (!toast) return;
    const timer = setTimeout(() => show(null), 6500);
    return () => clearTimeout(timer);
  }, [toast, modal]);
  const current = data?.id === id ? data : null;
  return {
    enabled: !!id,
    toast: current ? toast : null,
    data: current,
    offset,
    setOffset,
    async read(items) {
      const ids = items.filter((x) => !x.read).map((x) => x.id);
      if (ids.length) await api("notifications/read", { ids });
      refresh((v) => v + 1);
    },
  };
}

export function InboxBell({ inbox, t, open, title }) {
  const count = inbox.data?.unread || 0;
  return (
    <>
      <button
        className="inbox-bell"
        aria-label={title + (count ? " · " + count : "")}
        onClick={() => open("notifications")}
      >
        <Bell aria-hidden />
        {count > 0 && <b>{count > 99 ? "99+" : count}</b>}
      </button>
      <div role="status" className="notice-live">
        {inbox.toast && (
          <button
            className="notice-toast"
            onClick={() => open("notifications")}
          >
            <Bell size={18} />
            {message(t, inbox.toast)}
          </button>
        )}
      </div>
    </>
  );
}

export function Inbox({ inbox, t, run, busy, open, user }) {
  const loading =
    !inbox.data?.offline &&
    (!inbox.data?.opened || inbox.data.offset !== inbox.offset);
  const rows = loading ? [] : inbox.data?.items || [];
  const unread = rows.filter((x) => !x.read);
  return (
    <section className="stack inbox">
      {inbox.data?.offline && (
        <p role="alert">
          {t(
            "Не удалось обновить историю",
            "Тарих жаңартылмады",
            "History refresh failed",
          )}
        </p>
      )}
      {loading ? (
        <p role="status">…</p>
      ) : (
        !rows.length &&
        !inbox.data.offline && (
          <p>
            {t(
              "Пока нет уведомлений",
              "Әзірге хабарлама жоқ",
              "No notifications yet",
            )}
          </p>
        )
      )}
      {unread.length > 0 && (
        <button
          className="secondary"
          disabled={busy}
          onClick={() => run(() => inbox.read(unread))}
        >
          <CheckCheck size={19} />
          {t(
            "Прочитать показанные",
            "Көрсетілгендерді оқу",
            "Mark visible as read",
          )}
        </button>
      )}
      {rows.map((item) => {
        const Icon = ["delay", "transfer", "shift", "recovered"].includes(item.kind)
          ? Clock3
          : ["booked", "refund"].includes(item.kind)
            ? Ticket
            : CarFront;
        return (
          <button
            key={item.id}
            data-kind={item.kind}
            disabled={busy}
            className={"notice-item" + (item.read ? "" : " unread")}
            onClick={() =>
              run(async () => {
                await inbox.read([item]);
                open(user.role === "DRIVER" ? "" : "passes");
              })
            }
          >
            <Icon aria-hidden />
            <span>
              {!item.read && (
                <span className="sr-only">{t("Новое", "Жаңа", "New")} </span>
              )}
              {message(t, item)}
              <small>
                #{item.booking} · {item.time} · UTC+5
              </small>
            </span>
          </button>
        );
      })}
      {inbox.offset > 0 && (
        <button onClick={() => inbox.setOffset(inbox.offset - 30)}>
          {t("Новее", "Жаңалау", "Newer")}
        </button>
      )}
      {!loading && inbox.data?.more && (
        <button onClick={() => inbox.setOffset(inbox.offset + 30)}>
          {t("Ранее", "Бұрынғы", "Older")}
        </button>
      )}
    </section>
  );
}
