import { useEffect, useRef, useState } from "react";
import { WalletCards, ChevronDown } from "lucide-react";
import { api } from "./planner.mjs";

export default function Wallet({ t, user, price, initiallyOpen = false }) {
  const [data, set] = useState(null),
    [error, fail] = useState(false),
    [busy, wait] = useState(false);
  const [expanded, expand] = useState(initiallyOpen);
  const pending = useRef(null);
  const passenger = user?.role === "PASSENGER";
  const locale = t("ru-KZ", "kk-KZ", "en-GB");
  const money = (cents) =>
    new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(
      cents / 100,
    ) + " ₸";
  const labels = {
    payment: t("Оплата", "Төлем", "Payment"),
    refund: t("Возврат", "Қайтарым", "Refund"),
    topup: t("Пополнение", "Толықтыру", "Top-up"),
  };
  useEffect(() => {
    if (!passenger) return;
    const c = new AbortController();
    set(null);
    fail(false);
    api("wallet", null, "GET", c.signal)
      .then((result) => {
        if (!c.signal.aborted) set(result);
      })
      .catch(() => {
        if (!c.signal.aborted) fail(true);
      });
    return () => c.abort();
  }, [passenger, user?.id]);
  if (!passenger) return null;
  async function request(amount, before) {
    if (busy) return;
    wait(true);
    fail(false);
    try {
      if (amount) {
        pending.current ??= { request_id: crypto.randomUUID(), amount };
        const result = await api("wallet/topup", pending.current);
        pending.current = null;
        set(result);
      } else {
        const page = await api(before ? "wallet?before=" + before : "wallet");
        set(before ? { ...page, items: [...data.items, ...page.items] } : page);
      }
    } catch {
      fail(true);
    } finally {
      wait(false);
    }
  }
  const low =
    data && price != null && Math.round(price * 100) > data.balance_cents;
  return (
    <section className={price == null ? "wallet wallet-card" : "wallet"}>
      <button
        className="wallet-head"
        aria-expanded={expanded}
        onClick={() => {
          expand(!expanded);
          if (!expanded && !busy && data) request();
        }}
      >
        <WalletCards aria-hidden="true" />
        <span>{t("Демокошелёк", "Демо әмиян", "Demo wallet")}</span>
        <strong aria-live="polite" data-balance={data?.balance_cents}>
          {data ? money(data.balance_cents) : "…"}
        </strong>
        {price == null && (
          <small>{expanded
            ? t("Свернуть", "Жинау", "Collapse")
            : t("Пополнить и посмотреть историю", "Толықтыру және тарихты көру", "Top up and view history")}</small>
        )}
        <ChevronDown aria-hidden="true" />
      </button>
      {low && (
        <p role="status">
          {t("Для оплаты не хватает", "Төлемге жетпейді", "Short by")}{" "}
          {money(Math.round(price * 100) - data.balance_cents)}
        </p>
      )}
      {error && (
        <button
          className="secondary"
          disabled={busy}
          onClick={() => request(pending.current?.amount)}
        >
          {t("Повторить запрос", "Қайталау", "Retry request")}
        </button>
      )}
      {expanded && data && (
        <div className="wallet-body stack">
          <small>
            {t(
              "Пополнить демобаланс. Реальные деньги не используются.",
              "Демо балансты толықтыру. Нақты ақша қолданылмайды.",
              "Add demo funds. No real money is involved.",
            )}
          </small>
          <div className="wallet-add">
            {[1000, 5000, 10000].map((amount) => (
              <button
                key={amount}
                disabled={busy || !!pending.current}
                onClick={() => request(amount)}
              >
                +{money(amount * 100)}
              </button>
            ))}
          </div>
          <h3>
            {t("История операций", "Операциялар тарихы", "Transaction history")}
          </h3>
          {!data.items.length && <small>{t("Операций пока нет", "Әзірге операция жоқ", "No transactions yet")}</small>}
          <ol>
            {data.items.map((row) => (
              <li key={row.id} data-operation={row.kind}>
                <span aria-hidden="true" className="operation-icon">
                  {row.kind === "payment" ? "↗" : row.kind === "refund" ? "↩" : "+"}
                </span>
                <div>
                  {labels[row.kind]}
                  <small>
                    {row.reference}{" "}
                    {new Date(row.timestamp).toLocaleString(locale, {
                      dateStyle: "short",
                      timeStyle: "short",
                      timeZone: "Asia/Aqtobe",
                    })}
                  </small>
                </div>
                <b>
                  {row.amount_cents > 0 ? "+" : ""}
                  {money(row.amount_cents)}
                </b>
              </li>
            ))}
          </ol>
          {data.next ? (
            <button
              className="secondary"
              disabled={busy}
              onClick={() => request(null, data.next)}
            >
              {t("Показать ещё", "Тағы көрсету", "Show more")}
            </button>
          ) : (
            <small>
              {t("Стартовый баланс", "Бастапқы баланс", "Starting balance")} ·{" "}
              {money(data.initial_cents)}
            </small>
          )}
        </div>
      )}
    </section>
  );
}
