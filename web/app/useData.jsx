import { useEffect, useState } from "react";
import { api } from "./planner.mjs";

export default function useData(path, interval = 0) {
  const [rows, set] = useState(null),
    [err, E] = useState(""),
    [rev, reload] = useState(0);
  useEffect(() => {
    if (!path) return;
    const c = new AbortController();
    set(null);
    E("");
    let pending = false;
    async function load() {
      if (pending || c.signal.aborted) return;
      pending = true;
      try {
        const result = await api(path, null, "GET", c.signal);
        if (!c.signal.aborted) {
          E("");
          set(result);
        }
      } catch (e) {
        if (!c.signal.aborted) {
          set(null);
          E(e.message);
        }
      } finally {
        pending = false;
      }
    }
    load();
    const poll = () => {
      if (!document.hidden) load();
    };
    const timer = interval && setInterval(poll, interval);
    if (interval) document.addEventListener("visibilitychange", poll);
    return () => {
      c.abort();
      clearInterval(timer);
      document.removeEventListener("visibilitychange", poll);
    };
  }, [path, rev, interval]);
  return [
    rows,
    () => reload((v) => v + 1),
    err ? <p role="alert">{err}</p> : !rows ? <p>…</p> : null,
  ];
}
