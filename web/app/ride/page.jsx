"use client";
import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { taxiState } from "../planner.mjs";
const RideMap = dynamic(() => import("../Map.jsx"), { ssr: false });
const geo = {};

export default function SharedRide() {
  const [data, set] = useState(null);
  const [lang, choose] = useState(0);
  const t = (...words) => words[lang];
  useEffect(() => {
    const token = location.hash.slice(1);
    if (!/^[a-zA-Z0-9_-]{43}$/.test(token)) {
      set({ error: true });
      return;
    }
    let closed = false,
      timer,
      ctrl;
    async function load() {
      clearTimeout(timer);
      ctrl?.abort();
      const current = (ctrl = new AbortController());
      const timeout = setTimeout(() => current.abort(), 8000);
      try {
        const res = await fetch("/api/ride-status", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token }),
          credentials: "omit",
          cache: "no-store",
          signal: current.signal,
        });
        if (res.status === 404) {
          if (!closed && ctrl === current) set({ error: true });
          return;
        }
        if (!res.ok) throw Error();
        const ride = await res.json();
        if (closed || ctrl !== current) return;
        set(ride);
        if (ride.state === "completed") return;
      } catch {
        if (closed || ctrl !== current) return;
        set({ offline: true });
      } finally {
        clearTimeout(timeout);
      }
      timer = setTimeout(load, 7000);
    }
    function hide() {
      clearTimeout(timer);
      ctrl?.abort();
      ctrl = null;
      set(null);
    }
    function visibility() {
      if (document.hidden) hide();
      else load();
    }
    function reload() {
      location.reload();
    }
    window.addEventListener("hashchange", reload);
    document.addEventListener("visibilitychange", visibility);
    visibility();
    return () => {
      closed = true;
      clearTimeout(timer);
      ctrl?.abort();
      window.removeEventListener("hashchange", reload);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, []);
  return (
    <main className="ride-view" lang={["ru", "kk", "en"][lang]}>
      <div className="row justify-between">
        <strong>LezdeZheT · {t("Актобе", "Ақтөбе", "Aktobe")}</strong>
        <select
          aria-label="Language"
          value={lang}
          onChange={(e) => choose(Number(e.target.value))}
        >
          <option value="0">RU</option>
          <option value="1">KZ</option>
          <option value="2">EN</option>
        </select>
      </div>
      <h1 role="status">
        {!data
          ? "…"
          : data.error
            ? t("Ссылка недоступна", "Сілтеме қолжетімсіз", "Link unavailable")
            : data.offline
              ? t("Нет связи · повторяем", "Байланыс жоқ", "Offline · retrying")
              : taxiState(t, data.state)}
      </h1>
      {data?.state === "completed" ? (
        <p role="alert">
          {t(
            "Поездка закончилась. Доступ к GPS закрыт.",
            "Сапар аяқталды. GPS өшірілді.",
            "Ride ended. Location sharing stopped.",
          )}
        </p>
      ) : (
        data?.state && (
          <p>
            {t(
              "Оставьте страницу открытой для уведомления о завершении. Положение машины приблизительное.",
              "Сапар аяқталғанын білу үшін бетті ашық қалдырыңыз. Көлік орны шамамен көрсетіледі.",
              "Keep this page open for the end-of-ride alert. Car location is approximate.",
            )}
          </p>
        )
      )}
      {data?.position ? (
        <RideMap
          t={t}
          geo={geo}
          mode={1}
          trip={{
            driverPos: data.position,
            dispatch: true,
            legs: [],
            rideId: "shared",
          }}
        />
      ) : (
        data?.state === "riding" && (
          <p>{t("Нет свежего GPS", "GPS деректері жоқ", "No recent GPS")}</p>
        )
      )}
    </main>
  );
}
