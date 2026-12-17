import { useEffect, useState } from "react";
import { History } from "lucide-react";
import { readRecent, remember } from "./recent.mjs";

export function useRecent(owner, names) {
  const key = "lez.recent." + owner;
  const [stored, set] = useState(null);
  useEffect(() => {
    try {
      set({ key, rows: readRecent(sessionStorage.getItem(key), names) });
    } catch {
      set({ key, rows: [] });
    }
  }, [key, names]);
  const rows = stored?.key === key ? stored.rows : [];
  function save(next) {
    set({ key, rows: next });
    try {
      if (next.length) sessionStorage.setItem(key, JSON.stringify(next));
      else sessionStorage.removeItem(key);
    } catch {}
  }
  function add(from, to, priority, limit) {
    if (names.includes(from.name) && names.includes(to.name))
      save(remember(rows, from, to, priority, limit));
  }
  return { rows, add, clear: () => save([]) };
}

export function Recent({ history, t, restore }) {
  if (!history.rows.length) return null;
  return (
    <details className="recent-routes">
      <summary>
        <History size={17} aria-hidden="true" />{" "}
        {t("Недавние маршруты", "Соңғы бағыттар", "Recent routes")} ·{" "}
        {history.rows.length}
      </summary>
      {history.rows.map((row, i) => (
        <button
          key={i}
          onClick={(e) => {
            e.currentTarget.closest("details").open = false;
            restore(row);
          }}
        >
          {row.start} → {row.end}
        </button>
      ))}
      <button onClick={history.clear}>
        {t("Очистить историю", "Тарихты тазалау", "Clear history")}
      </button>
    </details>
  );
}
