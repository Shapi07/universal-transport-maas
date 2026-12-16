import { label } from "./Fares";
import { useEffect, useState } from "react";
import { api } from "./planner.mjs";

export function useBenefit(user, modal) {
  const id = user?.role === "PASSENGER" ? user.id : null;
  const [data, set] = useState(null);
  const [revision, reload] = useState(0);
  useEffect(() => {
    if (!id) {
      set(null);
      return;
    }
    const c = new AbortController();
    async function read() {
      try {
        const row = await api("benefit", null, "GET", c.signal);
        if (!c.signal.aborted) set({ ...row, id });
      } catch {
        if (!c.signal.aborted) set({ id, status: "error" });
      }
    }
    read();
    const timer = setInterval(read, 30000);
    return () => {
      clearInterval(timer);
      c.abort();
    };
  }, [id, modal, revision]);
  return [id && data?.id === id ? data : null, () => reload((v) => v + 1)];
}

function Summary({ t, row }) {
  const states = {
    pending: t("На проверке", "Тексерілуде", "Pending review"),
    approved: t("Одобрено до", "Дейін мақұлданды", "Approved until"),
    rejected: t("Отклонено", "Қабылданбады", "Rejected"),
    expired: t("Срок истёк", "Мерзімі аяқталды", "Expired"),
    revoked: t("Отозвано", "Кері қайтарылды", "Revoked"),
    error: t(
      "Не удалось загрузить",
      "Жүктеу мүмкін болмады",
      "Could not load status",
    ),
  };
  return (
    <div role="status">
      <strong>{row.tier && label(t, row.tier)}</strong>
      <div>
        {states[row.status]}{" "}
        {row.expires_at &&
          new Date(row.expires_at).toLocaleDateString(
            t("ru-KZ", "kk-KZ", "en-GB"),
            { timeZone: "Asia/Aqtobe" },
          )}
      </div>
    </div>
  );
}

export function BenefitPanel({ t, benefit, refreshBenefit, run, busy }) {
  const [tier, choose] = useState("student");
  if (!benefit) return null;
  return (
    <section className="stack rounded-2xl bg-[var(--pale)] p-4">
      <h3 className="font-semibold">
        {t("Льготы на автобус", "Автобус жеңілдіктері", "Bus benefits")}
      </h3>
      <Summary t={t} row={benefit} />
      {["none", "rejected", "revoked", "expired"].includes(benefit.status) && (
        <>
          <small>
            {t(
              "Демо · администратор проверит заявку без загрузки документов.",
              "Демо · әкімші өтінімді құжатсыз тексереді.",
              "Demo · an administrator reviews your request without document uploads.",
            )}
          </small>
          <select
            className="min-h-11 rounded-xl bg-[var(--surface)] px-3"
            aria-label={t("Вид льготы", "Жеңілдік түрі", "Benefit type")}
            value={tier}
            onChange={(e) => choose(e.target.value)}
          >
            {["student", "social"].map((k) => (
              <option key={k} value={k}>
                {label(t, k)}
              </option>
            ))}
          </select>
          <button
            className="secondary"
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api("benefit", { tier });
                refreshBenefit();
              })
            }
          >
            {t("Подать заявку", "Өтінім беру", "Apply for benefit")}
          </button>
        </>
      )}
      <button className="min-h-11" onClick={refreshBenefit}>
        {t("Обновить статус", "Күйді жаңарту", "Refresh status")}
      </button>
    </section>
  );
}

export function BenefitQueue({ t, rows, reload, busy, run }) {
  const names = {
    approve: t("Одобрить на год", "Бір жылға мақұлдау", "Approve for a year"),
    reject: t("Отклонить", "Қабылдамау", "Reject"),
    revoke: t("Отозвать", "Кері қайтару", "Revoke"),
  };
  return (
    <section className="stack">
      <h3 className="font-semibold">
        {t("Заявки и льготы", "Өтінімдер мен жеңілдіктер", "Benefit requests")}{" "}
        · {rows.length}
      </h3>
      {rows.map((row) => (
        <article
          className="stack rounded-2xl bg-[var(--pale)] p-4 break-all"
          key={row.user_id}
        >
          <div>
            {row.name} · {row.email}
          </div>
          <Summary t={t} row={row} />
          {(row.status === "pending" ? ["approve", "reject"] : ["revoke"]).map(
            (action) => (
              <button
                key={action}
                className="secondary"
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    await api("admin/benefits/" + row.user_id, {
                      action,
                      revision: row.revision,
                    });
                    reload();
                  })
                }
              >
                {names[action]}
              </button>
            ),
          )}
        </article>
      ))}
    </section>
  );
}
