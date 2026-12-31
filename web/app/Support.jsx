import { useEffect, useState } from "react";
import { ArrowLeft, ChevronRight, RefreshCw } from "lucide-react";
import { api, local } from "./planner.mjs";

const active = row => ["open", "review"].includes(row.status);
const money = cents => (cents / 100).toLocaleString("ru-RU") + " ₸";
const date = value => local(new Date(value));

export default function Support({ t, admin = false, visible = true, trips = [], refresh }) {
  const [rows, setRows] = useState([]);
  const [id, select] = useState(null);
  const [filter, filterBy] = useState(admin ? "active" : "all");
  const [query, search] = useState("");
  const [category, choose] = useState("support");
  const [confirm, ask] = useState(false);
  const [busy, lock] = useState(false);
  const [error, fail] = useState(false);
  const [revision, reload] = useState(0);
  const ticket = rows.find(r => r.id === id);
  const labels = {
    support: t("Вопрос", "Сұрақ", "Question"),
    complaint: t("Жалоба", "Шағым", "Complaint"),
    refund: t("Возврат", "Қайтарым", "Refund"),
    driver: t("Жалоба на водителя", "Жүргізушіге шағым", "Driver complaint"),
    vehicle: t("Машина не совпадает", "Көлік сәйкес емес", "Vehicle mismatch"),
    open: t("Ожидает ответа", "Жауап күтілуде", "Awaiting support"),
    review: t("В работе", "Қаралуда", "In progress"),
    rejected: t("Отклонено", "Қабылданбады", "Declined"),
    resolved: t("Решено", "Шешілді", "Resolved"),
    refunded: t("Возвращено", "Қайтарылды", "Refunded"),
  };
  const [loaded, ready] = useState(false);
  useEffect(() => {
    if (!visible || busy) return;
    const controller = new AbortController();
    let timer;
    async function load() {
      try {
        const list = await api("support", null, "GET", controller.signal);
        if (!controller.signal.aborted) {
          setRows(list);
          ready(true);
          fail(prev => prev === "load" ? false : prev);
        }
      } catch {
        if (!controller.signal.aborted) fail("load");
      }
      if (!controller.signal.aborted) timer = setTimeout(load, 15000);
    }
    load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [visible, busy, revision]);

  function go(next) {
    select(next);
    ask(false);
    fail(false);
  }
  async function send(event, refund = false) {
    event.preventDefault();
    if (busy || confirm !== refund) return;
    const form = refund ? event.currentTarget.form : event.currentTarget;
    const action = refund ? "refund" : event.nativeEvent.submitter?.value || "reply";
    const data = Object.fromEntries(new FormData(form));
    const text = data.text.trim();
    if (!text && action !== "refund") return fail("empty");
    lock(true);
    try {
      const result = ticket
        ? await api("support/" + id, { action, text })
        : await api("support", { category, booking_id: Number(data.booking) || null, text });
      setRows(prev => [result, ...prev.filter(r => r.id !== result.id)]);
      form.reset();
      go(result.id);
      refresh?.();
    } catch (e) {
      fail(e.status === 409 ? "conflict" : "save");
    } finally { lock(false); }
  }
  const matches = rows.filter(r =>
    (filter === "all" || (filter === "active" ? active(r) : filter === "closed" ? !active(r) : r.category === filter)) &&
    [r.id, r.reference, labels[r.category], ...r.messages.map(m => m.text)]
      .some(value => String(value ?? "").toLowerCase().includes(query.trim().toLowerCase())));
  const title = t("Новое обращение", "Жаңа өтініш", "New request");
  const editing = id === "new";
  const back = t("Все обращения", "Барлық өтініштер", "All requests");
  return <section className="support-center stack">
    <div className="row justify-between">
      {id ? <button className="secondary" disabled={busy} onClick={() => go(null)}><ArrowLeft size={17}/>{back}</button>
        : <strong>{t("Открытые", "Ашық", "Active")} · {rows.filter(active).length}</strong>}
      <button aria-label={t("Обновить обращения", "Өтініштерді жаңарту", "Refresh requests")}
        className="secondary" disabled={busy} onClick={() => reload(x => x + 1)}><RefreshCw size={17}/></button>
    </div>
    {error && <small role="alert">{error === "conflict"
      ? t("Проверьте статус билета и обращения. Возврат мог быть уже запрошен или выполнен.",
          "Билет пен өтініш күйін тексеріңіз. Қайтарым сұралған немесе орындалған болуы мүмкін.",
          "Check the ticket and request status. A refund may already be pending or complete.")
      : error === "empty" ? t("Введите сообщение", "Хабарлама жазыңыз", "Enter a message")
      : t("Не удалось обновить данные. Повторите попытку.", "Қайталап көріңіз.", "Update failed. Please retry.")}</small>}
    {!id && <>
      {!admin && <button className="primary" onClick={() => { choose("support"); go("new"); }}>{title}</button>}
      <input type="search" value={query} onChange={e => search(e.target.value)}
        aria-label={back} placeholder={t("Номер, билет или текст", "Нөмір, билет немесе мәтін", "Number, pass or text")} />
      <select aria-label={t("Фильтр", "Сүзгі", "Filter")} value={filter} onChange={e => filterBy(e.target.value)}>
        <option value="all">{back}</option>
        <option value="active">{t("Открытые", "Ашық", "Active")}</option>
        <option value="closed">{t("Закрытые", "Жабық", "Closed")}</option>
        {["refund","complaint","support","driver","vehicle"].map(k => <option key={k} value={k}>{labels[k]}</option>)}
      </select>
      {!matches.length && <small>{loaded ? t("Обращений нет", "Өтініш жоқ", "No requests") : "…"}</small>}
      {matches.map(r => <button className="secondary case-row" key={r.id} onClick={() => go(r.id)}>
        <span><strong>#{r.id} · {labels[r.category]}</strong>
          <small>{labels[r.status]} · {date(r.updated)}</small>
          {r.reference && <small>{r.reference}</small>}</span><ChevronRight size={18}/>
      </button>)}
    </>}
    {ticket && <>
      <strong>#{id} · {labels[ticket.category]} · {labels[ticket.status]}</strong>
      <small>{ticket.reference} {ticket.refund_cents != null && money(ticket.refund_cents)}</small>
      <div className="case-thread" role="log">
        {ticket.messages.map((m, i) => <div key={i} data-own={m.admin === admin}>
          <small>{m.admin ? t("Поддержка", "Қолдау", "Support") : t("Пассажир", "Жолаушы", "Passenger")} · {date(m.sent)}</small>
          <p>{m.text}</p>
        </div>)}
      </div>
    </>}
    {(editing || (ticket && active(ticket))) && <form key={id} className="stack" onSubmit={send}>
      {editing && <>
        <label>{t("Тема", "Тақырып", "Topic")}
          <select name="category" value={category} onChange={e => choose(e.target.value)}>
            {["support", "complaint", "refund"].map(k => <option key={k} value={k}>{labels[k]}</option>)}
          </select>
        </label>
        <label>{t("Билет", "Билет", "Pass")}
          <select key={category} name="booking" required={category === "refund"}>
            <option value="">{category === "refund" ? t("Выберите билет", "Билет таңдаңыз", "Choose a pass")
              : t("Без билета", "Билетсіз", "No pass")}</option>
            {trips.filter(b => category !== "refund" || (["confirmed","rescheduled"].includes(b.status)
              && b.receipt?.paid_cents > 0 && !["riding","completed"].includes(b.taxi_status)
              && (!b.car || b.car.state === "reserved"))).map(b =>
              <option key={b.id} value={b.id}>{b.booking_reference} · {b.total_price} ₸</option>)}
          </select>
        </label>
        {category === "refund" && <small>{t("После одобрения билет отменится. Возврат только для активных оплаченных билетов.",
          "Мақұлданса, билет жойылады. Тек төленген белсенді билеттер үшін.",
          "Approval cancels the pass. Only active paid passes qualify.")}</small>}
      </>}
      <label>{t("Сообщение", "Хабарлама", "Message")}
        <textarea rows={3} name="text" maxLength={1200} required={!confirm} disabled={busy}
          placeholder={t("Не указывайте PIN, пароли и данные детей", "PIN, құпиясөз және бала деректерін жазбаңыз", "Omit PINs, passwords and child details")} />
      </label>
      {!confirm && <button className="primary" disabled={busy} value="reply">{t("Отправить", "Жіберу", "Send")}</button>}
      {admin && ticket && (ticket.category === "refund" ? <>
        {confirm && <small>{t("Билет будет отменён. Сумма демовозврата", "Билет жойылады. Демо қайтарым", "Pass will be cancelled. Demo refund")} · {money(ticket.paid_cents)}</small>}
        {!confirm ? <button key="preview" type="button" disabled={busy} className="secondary" onClick={() => ask(true)}>{t("Оформить возврат", "Қайтарымды рәсімдеу", "Issue refund")} · {money(ticket.paid_cents)}</button>
          : <button key="approve" type="button" className="primary" disabled={busy} onClick={e => send(e, true)}>{t("Подтвердить возврат", "Қайтарымды растау", "Confirm refund")}</button>}
        {confirm && <button type="button" className="secondary" onClick={() => ask(false)}>{t("Назад", "Артқа", "Back")}</button>}
      </> : <button className="secondary" disabled={busy} value="resolve">{t("Ответить и закрыть", "Жауап беру және жабу", "Reply and close")}</button>)}
      {admin && !confirm && <button className="secondary" disabled={busy} value="reject">{t("Отклонить с пояснением", "Себебін көрсетіп бас тарту", "Decline with reason")}</button>}
    </form>}
  </section>;
}
