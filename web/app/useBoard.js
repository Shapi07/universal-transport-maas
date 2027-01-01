import { useEffect, useState } from "react";
import { api } from "./planner.mjs";
import { platformLines } from "./traffic.mjs";

export function useBoard(stop, geo, directory) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    setRows(null);
    if (!stop || !geo) return;
    const lines = platformLines(stop, directory, geo.points);
    const controller = new AbortController();
    let timer;
    async function load() {
      const times = new Map();
      await Promise.all(
        [...new Set(lines.map((l) => l.number))].map(async (number) => {
          try {
            const board = await api(
              "city/arrivals?number=" + encodeURIComponent(number),
              null,
              "GET",
              controller.signal,
            );
            times.set(number, board.stops);
          } catch {
            /* Keep the route and direction visible when offline. */
          }
        }),
      );
      if (controller.signal.aborted) return;
      setRows(
        lines.map((l) => ({
          ...l,
          times: times.get(l.number)?.[l.index]?.times,
          lastRuns: times.get(l.number)?.[l.index]?.last_runs,
        })),
      );
      timer = setTimeout(load, 60000);
    }
    load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [stop, directory, geo]);
  return rows;
}
