import { findStops, stopIndex } from "./stopSearch.mjs";
import { useNavigation } from "./useNavigation";
import Assistant, { NearbyBoard } from "./Assistant.jsx";
import { DriverCheck, RidePreferences } from "./TaxiDetails";
import { useSheetDrag } from "./useSheetDrag";
import { Recent, useRecent } from "./RecentRoutes.jsx";
import Wallet from "./Wallet";
import { CarPlanner, useCars } from "./CarPlanner";
import { FarePicker, FareSaving } from "./Fares";
import { footRoute, doorWalks, directions } from "./walk.mjs";
import RailBoard, { shortDay } from "./RailBoard";
import dynamic from "next/dynamic";
import { Fragment, useEffect, useState, useRef, useMemo } from "react";
import { createPortal } from "react-dom";
import {
  Map as MapIcon,
  Search,
  ArrowDownUp,
  ArrowRight,
  BusFront,
  CarFront,
  TrainFront,
  ChevronRight,
  ChevronDown,
  Clock3,
  SlidersHorizontal,
  Footprints,
  Ticket,
  MapPin,
  LocateFixed,
  Navigation,
  House,
  BriefcaseBusiness,
  Building2,
  Store,
} from "lucide-react";
import Vehicle from "./Vehicle";

function ModeSketch({ mode }) {
  return (
    <svg className="mode-sketch" viewBox="0 0 100 40" aria-hidden="true"
      stroke="currentColor" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round">
      <path d="M4 35h92" opacity=".24" />
      {mode === 0 ? <>
        <path fill="var(--surface)" d="M10 30V9Q10 5 15 5H80Q86 5 87 11L90 25V30Z" />
        <path fill="var(--pink)" stroke="none" d="M11 21H88V27H11Z" />
        <path fill="currentColor" d="M16 10h11v7H16z M32 10h11v7H32z M48 10h11v7H48z M77 10h9l2 8H77Z" />
        <path fill="var(--surface)" d="M64 10h8v20h-8z" />
      </> : mode === 1 ? <>
        <path fill="var(--pink)" d="M12 29V19L24 16L36 7H60L74 17Q90 18 90 25V30H12Z" />
        <path fill="currentColor" d="M31 17L39 10H47V17Z M52 10H59L68 17H52Z" />
        <path d="M44 4h10M15 22h5M81 22h6M50 20v9" />
      </> : <>
        <path fill="var(--surface)" d="M9 6H59Q69 6 77 13L91 25Q95 30 85 30H9Z" />
        <path fill="var(--pink)" stroke="none" d="M10 22H84L89 27H10Z" />
        <path fill="currentColor" d="M14 11h9v6h-9z M28 11h9v6h-9z M42 11h9v6h-9z M63 11H73L82 19H69Z" />
        <path d="M9 34h82" />
      </>}
      {mode !== 2 && [25,79].map(x => <circle key={x} cx={x} cy="30" r="5" fill="var(--surface)" strokeWidth="4" />)}
    </svg>
  );
}
import {
  api,
  nearestPlatforms,
  requestFor,
  journeyTiming,
  place,
  utc,
  departure,
  local,
  localDate,
} from "./planner.mjs";
const MapView = dynamic(() => import("./Map"), { ssr: false });
const icons = [BusFront, CarFront, TrainFront];
const stops = [{ name: "ЖК Сункар" }, { name: "Аэропорт" }];
function Point({ point, update, index, t, start, onLocation, favorites }) {
  const [query, Q] = useState(null),
    [addresses, A] = useState([]),
    [status, setStatus] = useState(""),
    [error, E] = useState("");
  const field = useRef();
  useEffect(() => {
    A([]);
    setStatus("");
    if (!query?.trim() || !/[a-zа-яәғқңөұүһі]/iu.test(query) || /^№? *\d+[aа]$/iu.test(query)) return;
    setStatus("loading");
    const c = new AbortController();
    const timer = setTimeout(
      () =>
        api("city/addresses", { q: query }, "POST", c.signal)
          .then(rows => {
            if (!c.signal.aborted) { A(rows); setStatus(""); }
          })
          .catch(() => { if (!c.signal.aborted) setStatus("failed"); }),
      240,
    );
    return () => {
      clearTimeout(timer);
      c.abort();
    };
  }, [query]);
  const label = start
    ? t("Откуда", "Қайдан", "From")
    : t("Куда", "Қайда", "To");
  const matches = useMemo(() => query === null ? [] : findStops(index, query), [index, query]);
  const stopRow = ({name, lines}) => (
    <button key={"stop:" + name} onClick={() => select({name})}>
      <BusFront />
      <span>{name}<small>{t("Остановка","Аялдама","Stop")} · № {lines.join(", ")}</small></span>
    </button>
  );
  useEffect(() => {
    if (query !== null) field.current?.closest(".point")?.querySelector(".dropdown")?.scrollTo(0,0);
  }, [query]);
  function select(item) {
    field.current.blur();
    update(item);
    Q(null);
    E("");
  }
  function gps() {
    const fail = () =>
      E(
        t(
          "Местоположение недоступно",
          "Орналасу белгісіз",
          "Location unavailable",
        ),
      );
    if (!navigator.geolocation) return fail();
    navigator.geolocation.getCurrentPosition(
      ({ coords: c }) => {
        select({
          name: t("Моё местоположение", "Менің орным", "My location"),
          pos: [c.longitude, c.latitude],
        });
        onLocation?.([c.longitude, c.latitude], c.accuracy);
      },
      fail,
      { timeout: 10000 },
    );
  }
  return (
    <div
      className="point"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) Q(null);
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          Q(null);
          field.current.blur();
        }
      }}
    >
      <label>
        <span>{label}</span>
        <input
          aria-label={label}
          ref={field}
          maxLength={120}
          autoComplete="off"
          enterKeyHint="search"
          onKeyDown={e => {
            if (e.key === "ArrowDown" && query !== null) {
              e.preventDefault();
              e.currentTarget.closest(".point").querySelector(".dropdown button")?.focus();
            }
          }}
          placeholder={t(
            "Адрес, организация, остановка",
            "Мекенжай, ұйым, аялдама",
            "Address, business or stop",
          )}
          value={query ?? point.name}
          onFocus={() => Q("")}
          onChange={(e) => Q(e.target.value)}
        />
      </label>
      {query !== null && (
        <div className="dropdown" onMouseDown={(e) => e.preventDefault()}>
          {start && (
            <button onClick={gps}>
              <LocateFixed />
              {t("Где я", "Менің орным", "Locate me")}
            </button>
          )}
          {error && <p role="alert">{error}</p>}
          {!query &&
            favorites.map(
              ({ key, title, Icon, value }) =>
                value && (
                  <button key={key} onClick={() => select({ ...value })}>
                    <Icon />
                    {title} · {value.name}
                  </button>
                ),
            )}{" "}
          {matches.slice(0, 3).map(stopRow)}
          {addresses.map((a) => (
            <button
              key={"place:" + a.label}
              onClick={() => select({ name: a.label, pos: a.pos })}
            >
              {a.kind === "shop" ? (
                <Store />
              ) : a.kind ? (
                <Building2 />
              ) : (
                <MapPin />
              )}
              <span>{a.label}<small>{a.kind
                ? t("Организация","Ұйым","Business")
                : t("Адрес","Мекенжай","Address")}</small></span>
            </button>
          ))}
          {matches.slice(3).map(stopRow)}
          <div role="status">
            {status === "loading" ? t("Ищем…","Іздеу…","Searching…")
              : status === "failed" ? t("Адреса временно недоступны","Мекенжайлар уақытша қолжетімсіз","Addresses temporarily unavailable")
              : query.trim() && !matches.length && !addresses.length
                ? t("Ничего не найдено. Попробуйте название улицы или № автобуса.","Ештеңе табылмады. Көше атауын немесе автобус нөмірін енгізіңіз.","No results. Try a street name or bus number.") : ""}
          </div>
        </div>
      )}
    </div>
  );
}
function WalkSteps({ walk, t }) {
  if (!walk?.path.length) return null;
  const headings = [
    t("Север", "Солтүстік", "North"),
    t("Северо-восток", "Солтүстік-шығыс", "Northeast"),
    t("Восток", "Шығыс", "East"),
    t("Юго-восток", "Оңтүстік-шығыс", "Southeast"),
    t("Юг", "Оңтүстік", "South"),
    t("Юго-запад", "Оңтүстік-батыс", "Southwest"),
    t("Запад", "Батыс", "West"),
    t("Северо-запад", "Солтүстік-батыс", "Northwest"),
  ];
  return (
    <details className="walk-steps">
      <summary>
        {t("Пеший путь по шагам", "Жаяу жүру қадамдары", "Walking directions")}
      </summary>
      <ol>
        {directions(walk.path).map(({ heading, meters }, i) => (
          <li key={i}>
            <span aria-hidden="true">{"↑↗→↘↓↙←↖"[heading]}</span>{" "}
            {headings[heading]} · {meters} {t("м", "м", "m")}
          </li>
        ))}
      </ol>
      <small>
        {t(
          "Путь примерный. Проверяйте переходы.",
          "Жол шамамен берілген. Өткелдерді тексеріңіз.",
          "Estimated path. Check crossings.",
        )}
      </small>
    </details>
  );
}
function WalkLeg({ walk, meters, title, t }) {
  return (
    <div className="foot-summary">
      <Footprints /> {title} · {meters} {t("м", "м", "m")} ·{" "}
      {Math.ceil(meters / 75)} {t("мин", "мин", "min")}
      {!walk && (
        <p>
          {t(
            "Оценка расстояния без построенного пути",
            "Жол табылмады, қашықтық шамамен",
            "Distance estimate only, no path found",
          )}
        </p>
      )}
      <WalkSteps walk={walk} t={t} />
    </div>
  );
}
export default function Planner({
  extras,
  mapButton,
  mapFirst,
  setMapFirst,
  modal,
  benefit,
  t,
  user,
  open,
  run,
  busy,
  dialog,
}) {
  const [directory, setDirectory] = useState([]);
  const indexedStops = useMemo(() => stopIndex(directory), [directory]);
  const [near, setNear] = useState(null);
  const [locating, setLocating] = useState(false);
  const [gpsError, setGpsError] = useState(false);
  const attempt = useRef(0);
  const [accuracy, setAccuracy] = useState(null);
  function showLocation(pos, precision) {
    setAccuracy(Number.isFinite(precision) ? Math.ceil(precision) : null);
    attempt.current++;
    setLocating(false);
    setGpsError(false);
    selectStop(null);
    setNear(pos);
  }
  function locateStops() {
    const request = ++attempt.current;
    setLocating(true);
    setGpsError(false);
    setNear(null);
    function fail() {
      if (request !== attempt.current) return;
      setGpsError(true);
      setLocating(false);
    }
    if (!navigator.geolocation) return fail();
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        if (request === attempt.current)
          showLocation([coords.longitude, coords.latitude], coords.accuracy);
      },
      fail,
      { timeout: 10000, enableHighAccuracy: true, maximumAge: 0 },
    );
  }
  const [mode, M] = useState(0),
    [geo, G] = useState(),
    [names, N] = useState([]),
    [segments, S] = useState([]),
    [pick, P] = useState(0);
  const [selected, selectStop] = useState(null);
  // Wait for account restoration. A later manual selection always wins.
  useEffect(() => {
    if (
      user === undefined ||
      (user && user.role !== "PASSENGER") ||
      attempt.current
    )
      return;
    const timer = setTimeout(() => {
      if (!attempt.current) locateStops();
    }, 0);
    return () => clearTimeout(timer);
  }, [user]);
  useEffect(() => {
    if (user && user.role !== "PASSENGER") showLocation(null);
  }, [user]);
  const [from, F] = useState(stops[0]),
    [to, T] = useState(stops[1]),
    [priority, Y] = useState("cheapest"),
    [limit, L] = useState(2);
  const needsWalk = mode === 0 && !!(from.pos || to.pos);
  const [network, setNetwork] = useState(null);
  const nearby = useMemo(
    () =>
      near && geo && directory.length
        ? nearestPlatforms(near, directory, geo.points)
        : [],
    [near, geo, directory],
  );
  const sharing = mode === 3;
  const fleet = useCars(sharing, user, near, network, modal);
  const destination = nearby.find((s) => s.key === selected) ?? nearby[0];
  const approach = useMemo(
    () =>
      network && destination ? footRoute(network, near, destination.pos) : null,
    [near, destination, network],
  );
  const [result, R] = useState(),
    [error, E] = useState(""),
    [loading, W] = useState(true),
    [slot, D] = useState(0),
    [revision, V] = useState(0);
  const [combined, K] = useState(false),
    [bag, B] = useState(false),
    [slow, A] = useState(false);
  const [margin, setMargin] = useState(30);
  const [access, setAccess] = useState(false);
  const [stationStart, setStationStart] = useState(stops[0].name);
  const [kind, setKind] = useState("");
  const [regional, setRegional] = useState(false);
  const [coach, setCoach] = useState("open");
  const [train, selectTrain] = useState(0);
  const rail = mode === 2 && !combined && !regional;
  const [fullscreen, setFullscreen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const handle = useRef(null);
  const [half, setHalf] = useState(false);
  function snap(level) {
    setHalf(level === 1);
    setExpanded(level > 0);
  }
  const level = !expanded ? 0 : half ? 1 : 2;
  const drag = useSheetDrag(dy => {
    const step = Math.abs(dy) > window.innerHeight * .32 ? 2 : 1;
    snap(Math.min(2, Math.max(0, level - Math.sign(dy) * step)));
  });
  const full = fullscreen && !rail;
  function resizeMap(next) {
    setExpanded(false);
    setFullscreen(next);
  }
  useEffect(() => {
    if (rail) setFullscreen(false);
    if (!full) return;
    handle.current?.focus({ preventScroll: true });
    function escape(event) {
      if (event.key !== "Escape" || event.defaultPrevented || document.querySelector("dialog[open]")) return;
      if (expanded) setExpanded(false);
      else {
        setFullscreen(false);
        document.querySelector(".journey-home .expand")?.focus();
      }
    }
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [full, expanded, rail]);
  const [selectedTier, setTier] = useState("standard");
  const showTier = mode === 0 || combined || (rail && access);
  const approved = benefit?.status === "approved" ? benefit.tier : null;
  const fareTier =
    showTier && selectedTier === approved ? selectedTier : "standard";
  useEffect(() => setTier(approved || "standard"), [user?.id, approved]);
  const coaches = {
    open: t("Плацкарт", "Плацкарт", "Open sleeper"),
    coupe: t("Купе", "Купе", "Compartment"),
  };
  const taxi = mode === 1 && !combined;
  const [checkingDrivers, setCheckingDrivers] = useState(true);
  const [preferences, setPreferences] = useState([]);
  const [nanny, setNanny] = useState(false);
  useEffect(() => {
    setNanny(false);
    setPreferences([]);
  }, [taxi]);
  const [dropoff, setDropoff] = useState("");
  useEffect(() => setDropoff(""), [to, user?.id]);
  const [entrance, setEntrance] = useState("");
  const owner = user?.id ?? "guest";
  const recent = useRecent(owner, names);
  function restoreRoute(r) {
    showLocation(null);
    F({ name: r.start });
    T({ name: r.end });
    Y(r.priority);
    L(r.limit);
    setMapFirst(false);
  }
  function viewRoute() {
    if (mode === 0) recent.add(from, to, priority, limit);
    open("route");
  }
  useEffect(() => {
    function refresh() {
      if (!dialog) V((v) => v + 1);
    }
    window.addEventListener("online", refresh);
    return () => window.removeEventListener("online", refresh);
  }, [dialog]);
  const syncPlaces =
    user?.role === "PASSENGER" &&
    !user.email.toLowerCase().endsWith("@demo.lezdezhet.test");
  const [writingPlace, setWritingPlace] = useState(false);
  const placeVersion = useRef(0);
  const [saved, setSaved] = useState({});
  const [saveError, setSaveError] = useState(false);
  const favorites = [
    ["home", t("Дом", "Үй", "Home"), House],
    ["work", t("Работа", "Жұмыс", "Work"), BriefcaseBusiness],
  ].map(([id, title, Icon]) => {
    const key = "lez." + id + "." + owner;
    return { id, key, title, Icon, value: saved[key] };
  });
  useEffect(() => {
    setSaveError(false);
    setWritingPlace(false);
    if (syncPlaces) {
      setSaved({});
      const controller = new AbortController();
      const load = async () => {
        const version = placeVersion.current;
        try {
          const places = await api("favorites", null, "GET", controller.signal);
          if (controller.signal.aborted || version !== placeVersion.current)
            return;
          setSaved(
            Object.fromEntries(
              favorites.map(({ key, id }) => [key, places[id]]),
            ),
          );
          setSaveError(false);
        } catch {
          if (!controller.signal.aborted && version === placeVersion.current)
            setSaveError(true);
        }
      };
      load();
      window.addEventListener("focus", load);
      return () => {
        controller.abort();
        placeVersion.current++;
        window.removeEventListener("focus", load);
      };
    }
    const entries = {};
    for (const { key } of favorites) {
      try {
        const value = JSON.parse(localStorage.getItem(key));
        if (
          typeof value?.name === "string" &&
          (!value.pos ||
            (Array.isArray(value.pos) &&
              value.pos.length === 2 &&
              value.pos.every(Number.isFinite)))
        )
          entries[key] = value;
      } catch {}
    }
    setSaved(entries);
  }, [owner, syncPlaces]);
  useEffect(() => setEntrance(""), [from, owner]);
  async function savePlace(key, value) {
    if (writingPlace) return;
    const version = ++placeVersion.current;
    setWritingPlace(true);
    try {
      if (syncPlaces) {
        const id = favorites.find((item) => item.key === key).id;
        await api("favorites/" + id, value, value ? "PUT" : "DELETE");
      } else if (value) localStorage.setItem(key, JSON.stringify(value));
      else localStorage.removeItem(key);
      if (version !== placeVersion.current) return;
      setSaved((old) => ({ ...old, [key]: value }));
      setSaveError(false);
    } catch {
      if (version === placeVersion.current) setSaveError(true);
    } finally {
      if (version === placeVersion.current) {
        placeVersion.current++;
        setWritingPlace(false);
      }
    }
  }
  function setPin(pos, start) {
    showLocation(null);
    const title = start
      ? t("Точка подачи", "Алып кету орны", "Pickup pin")
      : t("Точка назначения", "Баратын жер", "Destination pin");
    const name = title + " · " + pos[1].toFixed(5) + ", " + pos[0].toFixed(5);
    (start ? F : T)({ name, pos });
  }
  const [tariff, choose] = useState("economy");
  const fares = {
    economy: t("Эконом", "Үнем", "Economy"),
    comfort: t("Комфорт", "Жайлылық", "Comfort"),
  };
  const token = useRef(null);
  const translate = (s) => (place[s] ? t(...place[s]) : s);
  const types = [
    t("Автобус", "Автобус", "Bus"),
    t("Такси", "Такси", "Taxi"),
    t("Поезд", "Пойыз", "Train"),
    t("Каршеринг", "Каршеринг", "Car sharing"),
  ];
  const prefs = {
    fastest: t("Быстрее", "Жылдам", "Fastest"),
    cheapest: t("Дешевле", "Арзан", "Cheapest"),
    comfortable: t("Удобнее · +5 мин", "Ыңғайлы · +5 мин", "Easiest · +5 min"),
  };
  useEffect(() => {
    const controller = new AbortController();
    api("city/map", null, "GET", controller.signal)
      .then(G)
      .catch((e) => {
        if (!controller.signal.aborted) E(e.message);
      });
    api("city/routes", null, "GET", controller.signal)
      .then((r) => {
        setDirectory(r);
        N([...new Set(r.flatMap((x) => x.stops))].sort());
      })
      .catch((e) => {
        if (!controller.signal.aborted) E(e.message);
      });
    return () => controller.abort();
  }, [revision]);
  useEffect(() => {
    const ctrl = new AbortController();
    const get = (p, data) => api(p, data, undefined, ctrl.signal);
    W(true);
    E("");
    R(null);
    D(0);
    async function search() {
      if (sharing) return;
      if (rail) {
        const rows = await get("rail");
        const row = rows[train],
          fare = row.classes[coach];
        if (access) {
          const request = {
            day: row.day,
            number: row.number,
            coach,
            start: stationStart,
            boarding_minutes: margin,
            tariff,
            fare_tier: fareTier,
          };
          const links = await get("connections", request);
          const link = links.find((l) => l.kind === kind) || links[0];
          if (!link) return { rows, row, fare, links };
          return {
            rows,
            row,
            fare,
            links,
            link,
            request: { ...request, choice: link.choice },
            trip: {
              base_total: link.base_total,
              estimate_kzt: link.total,
              legs: link.legs.map((l) => ({
                number: l.mode,
                line: l.number,
                stops: [l.start, l.end],
                estimate_kzt: l.price,
              })),
            },
            options: [
              {
                legs: link.legs.map((l) => ({
                  times: [l.departure, l.arrival],
                })),
                arrival: link.legs.at(-1).arrival,
              },
            ],
          };
        }
        return {
          rows,
          row,
          fare,
          request: { day: row.day, number: row.number, coach },
          trip: {
            legs: [
              {
                number: "TRAIN",
                stops: ["Aktobe Station", row.destination],
                estimate_kzt: fare.price,
              },
            ],
            estimate_kzt: fare.price,
          },
          options: [
            {
              legs: [{ times: [fare.departure, fare.arrival] }],
              arrival: fare.arrival,
            },
          ],
        };
      }
      if (taxi) {
        const request = { start: from, end: to };
        const q = await get("taxi/quote", request);
        const price = q.fares[tariff];
        return {
          request: { ...request, tariff },
          quote: q,
          trip: {
            legs: [
              {
                number: "TAXI",
                stops: [from.name, to.name],
                points: q.points,
                path: q.path,
                estimate_kzt: price,
              },
            ],
            estimate_kzt: price,
            minutes: q.minutes,
          },
          options: [
            { legs: [{ times: [q.pickup, q.arrival] }], arrival: q.arrival },
          ],
        };
      }
      if (!mode) {
        if (from.name === to.name)
          throw Error(
            t(
              "Выберите разные точки",
              "Әртүрлі орын таңдаңыз",
              "Choose different points",
            ),
          );
        const body = {
          priority,
          fare_tier: fareTier,
          max_transfers: limit,
          ...(from.pos ? { origin: from.pos } : { start: from.name }),
          ...(to.pos ? { destination: to.pos } : { end: to.name }),
        };
        const response = await get("city/journey", body);
        const trip = doorWalks(
          response.journey,
          network,
          geo?.points,
          from.pos,
          to.pos,
        );
        if (!trip) return;
        const schedule = await get("city/timetable", {
          ...requestFor(trip, priority),
          fare_tier: fareTier,
        });
        return { trip, options: schedule.options, near: response.starts };
      }
      const available = (await get("segments")).filter(
        (s) =>
          departure(s) > new Date() &&
          s.status.toLowerCase() !== "cancelled" &&
          s.route_name.startsWith("Demo "),
      );
      const options = available.filter(
        (s) =>
          s.transport_type.toUpperCase() === (mode === 1 ? "TAXI" : "TRAIN"),
      );
      if (!ctrl.signal.aborted) S(options);
      const target = options.find((s) => s.id === pick) || options[0];
      if (!target) return;
      const origin = combined ? "Central Market" : target.origin,
        destination = combined ? "11th Microdistrict" : target.destination;
      const params = new URLSearchParams({
        fare_tier: fareTier,
        origin,
        destination,
        departure_date: localDate(departure(target)),
        heavy_luggage: bag,
        reduced_mobility: slow,
        max_transfers: combined ? 2 : 0,
      });
      const response = await get("routes?" + params);
      const journey = response.journeys.find((j) =>
        combined
          ? j.segment_ids.length === 3
          : j.segment_ids.includes(target.id),
      );
      if (!journey) return;
      const legs = journey.segments.map((s) => ({
        number: s.transport_type,
        stops: [s.origin, s.destination],
        estimate_kzt: s.price,
      }));
      return {
        journey,
        trip: {
          legs,
          base_total: journey.base_total,
          estimate_kzt: journey.total_price,
          minutes: journey.total_duration_minutes,
        },
        options: [
          {
            legs: journey.segments.map((s) => ({
              times: [local(utc(s.departure_time)), local(utc(s.arrival_time))],
            })),
            arrival: local(utc(journey.arrival_time)),
          },
        ],
      };
    }
    if (needsWalk && !network) return () => ctrl.abort();
    search()
      .then((v) => {
        if (!ctrl.signal.aborted) R(v && { ...v, mode, fareTier });
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) E(e.message);
      })
      .finally(() => {
        if (!ctrl.signal.aborted) W(false);
      });
    return () => ctrl.abort();
  }, [
    mode,
    needsWalk ? network : null,
    needsWalk ? geo : null,
    pick,
    from,
    to,
    priority,
    limit,
    revision,
    fareTier,
    combined,
    bag,
    slow,
    tariff,
    rail,
    train,
    coach,
    access,
    stationStart,
    margin,
    kind,
  ]);
  const trip =
      result?.mode === mode && result.fareTier === fareTier
        ? result.trip
        : null,
    option = trip && result.options[slot],
    minute = t("мин", "мин", "min");
  const gps = useNavigation({
    option: mode === 0 ? option : null, enabled: mode === 0, loading,
    trip, geo, to, from, owner, network, t,
    reroute: F, clearNearby: () => showLocation(null),
  });
  useEffect(() => {
    if ((!gps.active && !destination && !needsWalk && !(sharing && near)) || network?.length)
      return;
    const controller = new AbortController();
    fetch("/footpaths.json", { signal: controller.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setNetwork)
      .catch(() => {
        if (!controller.signal.aborted) setNetwork([]);
      });
    return () => controller.abort();
  }, [gps.active, !!destination, needsWalk, network?.length, sharing, !!near]);
  const format = (m) =>
    m >= 60
      ? Math.floor(m / 60) +
        t(" ч ", " сағ ", " h ") +
        (m % 60 ? (m % 60) + " " + minute : "")
      : m + " " + minute;
  const first = option?.legs[0].times[0],
    last = option?.arrival;
  const timing = first && journeyTiming(option, trip.approach_m);
  const duration = timing?.minutes ?? trip?.minutes;
  function book() {
    if (!user) {
      open("auth", "route");
      return;
    }
    run(async () => {
      const body =
        (taxi ? { ...result.request } : result.request) ??
        (mode
          ? {
              segment_ids: result.journey.segment_ids,
              heavy_luggage: bag,
              reduced_mobility: slow,
            }
          : { ...requestFor(trip, priority), departures: option.legs.map((l) => l.run) });
      if (taxi) {
        body.nanny = nanny;
        body.preferences = preferences;
        body.entrance = entrance.trim();
        body.dropoff_entrance = dropoff.trim();
      }
      if (!result.request) body.fare_tier = fareTier;
      const signature = JSON.stringify([user.id, body]);
      if (token.current?.signature !== signature)
        token.current = { signature, id: crypto.randomUUID() };
      await api(
        result.link
          ? "connections/bookings"
          : result.row
            ? "rail/bookings"
            : result.request
              ? "taxi/bookings"
              : mode
                ? "bookings"
                : "city/bookings",
        {
          ...body,
          checkout_id: token.current.id,
          expected_total: trip.estimate_kzt,
        },
      );
      token.current = null;
      if (taxi) {
        setPreferences([]);
        setNanny(false);
        setEntrance("");
        setDropoff("");
        V(v => v + 1);
      }
      if (result.row) V((v) => v + 1);
      open("passes");
    });
  }
  const iconFor = (l) =>
    mode ? ["BUS", "TAXI", "TRAIN"].indexOf(l.number.toUpperCase()) : 0;
  const labelFor = (l) =>
    l.line && l.number === "BUS"
      ? "№ " + l.line
      : mode
        ? types[iconFor(l)]
        : "№ " + l.number;
  const chooseMode = (i) => {
    setRegional(false);
    if (i !== 3) showLocation(null);
    M(i);
    P(0);
    K(false);
  };
  const walkMeters = (trip?.approach_m || 0) + (trip?.exit_m || 0)
    + (trip?.walks || []).reduce((total, walk) => total + (walk?.meters || 0), 0);
  const compact = extras && !full && (mode === 0 || taxi);
  const [sheet, setSheet] = useState(1);
  const canFold = Boolean(compact && !taxi && trip && option && !loading);
  const folded = canFold && sheet === 0;
  function moveSheet(next) {
    setSheet(Math.max(0, Math.min(2, next)));
    window.scrollTo({ top: 0, behavior: "instant" });
  }
  const sheetDrag = useSheetDrag(dy => moveSheet(sheet - Math.sign(dy)));
  useEffect(() => setSheet(1), [mode, full, from, to]);
  const segmentsView = trip?.legs.map((l, i) => {
    const Icon = icons[iconFor(l)];
    return (
      <span className="inline-flex items-center gap-2" key={i}>
        {i > 0 && <ChevronRight size={16} />}
        <span className={"tag c" + i + " transport" + iconFor(l)}>
          <Icon />
          {labelFor(l)}
        </span>
      </span>
    );
  });
  return (
    <>
      <div className={full ? "map-drawer" : "contents"}
           data-snap={full ? ["closed", "half", "full"][level] : undefined}>
        {full && (
          <button
            className="drawer-handle"
            ref={handle}
            aria-expanded={expanded}
            aria-controls="journey-search"
            {...drag}
            onClick={e => { if (!e.defaultPrevented) snap(expanded ? 0 : 2); }}
            onKeyDown={e => {
              if (e.key === "ArrowUp" || e.key === "ArrowDown") {
                e.preventDefault();
                snap(Math.max(0, Math.min(2, level + (e.key === "ArrowUp" ? 1 : -1))));
              }
            }}
          >
            <Search />
            {expanded
              ? t("Свернуть поиск", "Іздеуді жинау", "Collapse search")
              : t("Куда поедем?", "Қайда барамыз?", "Where to?")}
            <ChevronDown aria-hidden="true" />
          </button>
        )}
      <aside data-sheet={canFold ? sheet : undefined} data-folded={folded || undefined} id="journey-search" className={compact ? "planner compact" + (taxi ? " taxi-sheet" : "") : "planner"} hidden={full && !expanded}>
        {compact && <button className="rose-grip"
          {...(canFold ? sheetDrag : {})}
          onKeyDown={e => {
            if (canFold && ["ArrowUp", "ArrowDown"].includes(e.key)) {
              e.preventDefault();
              moveSheet(sheet + (e.key === "ArrowUp" ? 1 : -1));
            }
          }}
          aria-expanded={canFold ? !folded : undefined}
          aria-label={folded ? t("Развернуть поиск", "Іздеуді ашу", "Expand search")
            : canFold ? t("Свернуть поиск", "Іздеуді жинау", "Collapse search")
            : t("Прокрутить панель","Панельді айналдыру","Scroll panel")}
          onClick={e => {
            if (e.defaultPrevented) return;
            if (canFold) return moveSheet(folded ? 1 : 0);
            window.scrollTo({top: canFold || window.scrollY > 80 ? 0 : e.currentTarget.parentElement.offsetTop});
          }}>
          {folded && <span className="mini-route"><span>{from.name}</span><ArrowRight size={16}/><span>{to.name}</span></span>}
        </button>}
        <div className="journey-title">
          <div>
            <div className="journey-city">
              <MapPin aria-hidden="true" size={15} />
              {t("Актобе", "Ақтөбе", "Aktobe")}
            </div>
            <h1>
              {sharing
                ? types[3]
                : rail
                  ? t("Поезда", "Пойыздар", "Trains")
                  : taxi
                    ? t("Заказ такси", "Такси шақыру", "Book a taxi")
                    : t("Куда поедем?", "Қайда барамыз?", "Where to?")}
            </h1>
          </div>
          {canFold && !gps.active && (
            <button className="guide-start" type="button"
              aria-label={t("Начать GPS-навигацию", "GPS навигациясын бастау", "Start GPS navigation")}
              onClick={() => { gps.start(); moveSheet(0); }}>
              <Navigation size={17} aria-hidden="true" /> GPS
            </button>
          )}
          <button ref={mapButton} className="view-swap" onClick={() => rail ? setMapFirst(!mapFirst) : resizeMap(true)}>
            {mapFirst ? (
              <>
                <Search />
                {t("Поиск", "Іздеу", "Search")}
              </>
            ) : rail ? (
              <>
                <TrainFront />
                {t("Рейсы", "Рейстер", "Departures")}
              </>
            ) : (
              <>
                <MapIcon />
                {t("Карта", "Карта", "Map")}
              </>
            )}
          </button>
        </div>
        <div
          className="modes"
          role="group"
          aria-label={t("Транспорт", "Көлік", "Transport")}
        >
          {types.map((name, i) => {
            const Icon = icons[i];
            return (
            <button
              key={i}
              aria-pressed={mode === i}
              onClick={() => chooseMode(i)}
            >
              {extras && Icon ? <Icon /> : <Vehicle mode={i} />}
              {compact && i < 3 && <ModeSketch mode={i} />}
              {name}
            </button>
          );})}
        </div>
        {compact && <button className="rose-share" onClick={() => chooseMode(3)}><CarFront />{types[3]}</button>}
        {!full && extras}
        {sharing ? (
          <CarPlanner
            {...{
              t,
              near,
              user,
              open,
              run,
              busy,
              locating,
              gpsError,
              accuracy,
            }}
            state={fleet}
            locate={locateStops}
          />
        ) : (
          <>
            {!mode && (
              <div className="nearby">
                <button
                  className="find-stops"
                  disabled={locating}
                  onClick={locateStops}
                >
                  <LocateFixed size={19} />
                  {locating
                    ? t("Ищем…", "Іздеу…", "Locating…")
                    : t("Остановки рядом", "Жақын аялдамалар", "Stops near me")}
                </button>
                {gpsError && (
                  <p role="alert">
                    {t(
                      "Разрешите доступ к геолокации или выберите остановку вручную.",
                      "Орналасуға рұқсат беріңіз немесе аялдаманы таңдаңыз.",
                      "Allow location access or choose a stop manually.",
                    )}
                  </p>
                )}
                {near && geo && directory.length > 0 && (
                  <div className="near-results">
                    <div className="row justify-between">
                      <b role="status">
                        {nearby.length
                          ? t(
                              "Ближайшая остановка",
                              "Ең жақын аялдама",
                              "Nearest stop",
                            )
                          : t(
                              "В радиусе 2 км остановок не найдено",
                              "2 км ішінде аялдама жоқ",
                              "No stops within 2 km",
                            )}
                      </b>
                      <button onClick={() => showLocation(null)}>
                        {t("Скрыть", "Жасыру", "Hide")}
                      </button>
                    </div>
                    {accuracy !== null && (
                      <p className="gps-accuracy">
                        {t("Точность GPS", "GPS дәлдігі", "GPS accuracy")} ±
                        {accuracy} {t("м", "м", "m")}
                        {accuracy > 100 &&
                          t(
                            " · Уточните точку на карте",
                            " · Картада нақтылаңыз",
                            " · Refine on the map",
                          )}
                      </p>
                    )}
                    {nearby.length > 0 && (
                      <button
                        className="find-stops"
                        onClick={() => {
                          F({
                            name: t(
                              "Моё местоположение",
                              "Менің орным",
                              "My location",
                            ),
                            pos: near,
                          });
                          showLocation(null);
                        }}
                      >
                        {t(
                          "Маршрут от меня",
                          "Менен бағыт",
                          "Route from my location",
                        )}
                      </button>
                    )}
                    {destination && mode === 0 && (
                      <NearbyBoard key={destination.key} stop={destination} {...{geo,directory,approach,t}} />
                    )}
                    {nearby.map((s, i) => {
                      const card = (
                        <>
                          <div className="row justify-between">
                            <b>{s.name}</b>
                            <b>
                              ≈ {s.meters} {t("м", "м", "m")}
                            </b>
                          </div>
                          {s.buses.map((b) => (
                            <div className="near-line" key={b.number + b.next}>
                              <b>№ {b.number}</b>
                              <span>→ {b.next}</span>
                            </div>
                          ))}
                          {s === destination ? (
                            <div className="foot-summary" role="status">
                              {!network ? (
                                t(
                                  "Строим путь…",
                                  "Жол ізделуде…",
                                  "Finding path…",
                                )
                              ) : !approach ? (
                                t(
                                  "Пеший путь не найден",
                                  "Жаяу жол табылмады",
                                  "No walking path found",
                                )
                              ) : !approach.meters ? (
                                t(
                                  "Вы у остановки",
                                  "Аялдамаға жеттіңіз",
                                  "At the stop",
                                )
                              ) : (
                                <span>
                                  {t("Пешком", "Жаяу", "Walk")} ≈{" "}
                                  {approach.minutes} {t("мин", "мин", "min")} ·{" "}
                                  {approach.meters} {t("м", "м", "m")}
                                </span>
                              )}
                              <WalkSteps walk={approach} t={t} />
                            </div>
                          ) : (
                            <button
                              className="find-stops"
                              onClick={() => selectStop(s.key)}
                            >
                              {t("Пешком сюда", "Осы жерге жаяу", "Walk here")}
                            </button>
                          )}
                          <button
                            className="find-stops"
                            onClick={() => {
                              F({ name: s.name });
                              showLocation(null);
                            }}
                          >
                            {t("Отсюда", "Осы жерден", "Start here")}
                          </button>
                        </>
                      );
                      return i === 0 ? (
                        <div key={s.key}>{card}</div>
                      ) : (
                        <details key={s.key}>
                          <summary>
                            {s.name} · {s.meters} {t("м", "м", "m")}
                          </summary>
                          {card}
                        </details>
                      );
                    })}
                    <small>
                      {t(
                        "В списке — расстояние по прямой. Пеший путь примерный, проверяйте переходы. Стрелка показывает следующую остановку. Только маршруты из базы приложения.",
                        "Тізімде түзу қашықтық. Жаяу жол шамамен берілген. Көрсеткі келесі аялдаманы көрсетеді. Тек қолданбадағы бағыттар.",
                        "List shows straight-line distances. Walking paths are estimates. Arrows show the next stop. Only routes in the app are listed.",
                      )}
                    </small>
                  </div>
                )}
              </div>
            )}
            {(mode === 0 || taxi) && (
              <>
                <div className="points">
                  <Point
                    point={from}
                    update={(point) => {
                      showLocation(null);
                      F(point);
                    }}
                    index={indexedStops}
                    favorites={favorites}
                    t={t}
                    start
                    onLocation={mode === 0 ? showLocation : undefined}
                  />
                  <Point
                    point={to}
                    update={(point) => {
                      showLocation(null);
                      T(point);
                    }}
                    index={indexedStops}
                    favorites={favorites}
                    t={t}
                  />
                  <button
                    className="swap"
                    aria-label={t("Поменять местами", "Ауыстыру", "Swap")}
                    onClick={() => {
                      showLocation(null);
                      F(to);
                      T(from);
                    }}
                  >
                    <ArrowDownUp />
                  </button>
                </div>
                <div className="saved-places">
                  {favorites.map(({ key, title, Icon, value }) => (
                    <details
                      name="favorite"
                      key={key}
                      onKeyDown={(e) => {
                        if (e.key === "Escape") e.currentTarget.open = false;
                      }}
                      onClick={(e) => {
                        if (e.target.closest("button"))
                          e.currentTarget.open = false;
                      }}
                      onBlur={(e) => {
                        if (!e.currentTarget.contains(e.relatedTarget))
                          e.currentTarget.open = false;
                      }}
                    >
                      <summary>
                        <Icon />
                        {title}
                        <ChevronDown />
                      </summary>
                      <div className="saved-actions">
                        <strong>
                          {title} ·{" "}
                          {syncPlaces
                            ? t("В аккаунте", "Аккаунтта", "In your account")
                            : t(
                                "На этом устройстве",
                                "Осы құрылғыда",
                                "On this device",
                              )}
                        </strong>
                        {value && (
                          <>
                            <span>{value.name}</span>
                            <div>
                              <button
                                onClick={() => {
                                  showLocation(null);
                                  F({ ...value });
                                }}
                              >
                                {t("Отсюда", "Осы жерден", "From here")}
                              </button>
                              <button
                                onClick={() => {
                                  showLocation(null);
                                  T({ ...value });
                                }}
                              >
                                {t("Сюда", "Осы жерге", "To here")}
                              </button>
                              <button
                                disabled={writingPlace}
                                onClick={() => savePlace(key, null)}
                              >
                                {t("Удалить", "Жою", "Remove")}
                              </button>
                            </div>
                          </>
                        )}
                        {[from, to].map((point, i) => (
                          <button
                            disabled={writingPlace}
                            key={i}
                            onClick={() => savePlace(key, point)}
                          >
                            {value
                              ? t("Заменить", "Ауыстыру", "Replace")
                              : t("Сохранить", "Сақтау", "Save")}{" "}
                            ·{" "}
                            {i
                              ? t("Куда", "Қайда", "To")
                              : t("Откуда", "Қайдан", "From")}{" "}
                            · {point.name}
                          </button>
                        ))}
                      </div>
                    </details>
                  ))}
                </div>
                {saveError && (
                  <p role="alert">
                    {t(
                      "Не удалось синхронизировать избранное",
                      "Таңдаулы орындар синхрондалмады",
                      "Could not sync favorites",
                    )}
                  </p>
                )}
                {taxi && (
                  <label className="flex min-h-11 cursor-pointer items-center gap-3 rounded-xl bg-[var(--pale)] p-3">
                    <input
                      type="checkbox"
                      className="size-5 shrink-0"
                      checked={nanny}
                      onChange={(e) => {
                        setNanny(e.target.checked);
                        if (!e.target.checked)
                          setPreferences(prev => prev.filter(key => !["seat", "handoff"].includes(key)));
                      }}
                    />
                    <span>
                      <strong>
                        {t("Автоняня", "Бала тасымалы", "Child ride")}
                      </strong>
                      <small className="block">
                        {t(
                          "Демо · только водители с допуском администратора. Без доплаты.",
                          "Демо · тек әкімші мақұлдаған жүргізушілер. Қосымша ақысыз.",
                          "Demo · admin-approved drivers only. No extra charge.",
                        )}
                      </small>
                    </span>
                  </label>
                )}
                {taxi && nanny && (
                  <RidePreferences childOnly t={t} value={preferences} onChange={setPreferences} />
                )}
                {taxi && (
                  <div className="home-pickup">
                    <label>
                      {t("Подъезд", "Кіреберіс", "Entrance")}
                      <input
                        maxLength={20}
                        value={entrance}
                        placeholder={t(
                          "Необязательно",
                          "Міндетті емес",
                          "Optional",
                        )}
                        onChange={(e) => setEntrance(e.target.value)}
                      />
                    </label>
                    <label>
                      {t(
                        "Вход у финиша",
                        "Межедегі кіреберіс",
                        "Drop-off entrance",
                      )}
                      <input
                        maxLength={20}
                        placeholder={t(
                          "Необязательно",
                          "Міндетті емес",
                          "Optional",
                        )}
                        value={dropoff}
                        onChange={(e) => setDropoff(e.target.value)}
                      />
                    </label>
                  </div>
                )}
              </>
            )}
            {mode === 0 ? (
              <div className="row controls route-filters">
                <label className="pref">
                  <SlidersHorizontal />
                  <select
                    aria-label={t("Приоритет", "Басымдық", "Priority")}
                    value={priority}
                    onChange={(e) => Y(e.target.value)}
                  >
                    {Object.entries(prefs).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                  <ChevronDown />
                </label>
                <label className="pref">
                  <select
                    aria-label={t("Пересадки", "Ауысу", "Transfers")}
                    value={limit}
                    onChange={(e) => L(+e.target.value)}
                  >
                    {[
                      t("Без пересадок", "Тікелей", "Direct"),
                      t("До 1 пересадки", "1 ауысуға дейін", "Up to 1 change"),
                      t("До 2 пересадок", "2 ауысуға дейін", "Up to 2 changes"),
                    ].map((s, i) => (
                      <option key={i} value={i}>
                        {s}
                      </option>
                    ))}
                  </select>
                  <ChevronDown />
                </label>
              </div>
            ) : (
              <div className="stack demo">
                <p>
                  {t(
                    "Деморейсы · без реального заказа",
                    "Демо сапарлар",
                    "Demo departures only",
                  )}
                </p>
                {taxi && result?.quote && (
                  <>
                    <div className="taxi-estimate">
                      <span>
                        {t("Подача", "Келу", "Pickup")}
                        <time>{result.quote.pickup.slice(-5)}</time>
                      </span>
                      <span>
                        ≈ {result.quote.km} {t("км", "км", "km")}
                        <b>{result.quote.minutes} {minute}</b>
                      </span>
                      <span>
                        {t("Прибытие", "Жету", "Arrival")}
                        <time>{result.quote.arrival.slice(-5)}</time>
                      </span>
                    </div>
                    <RidePreferences t={t} value={preferences} onChange={setPreferences} />
                    <div className="departures taxi-fares" role="group"
                      aria-label={t("Тариф такси", "Такси тарифі", "Taxi fare")}>
                      {Object.entries(fares).map(([key, title]) => (
                        <button key={key} aria-pressed={tariff === key} onClick={() => choose(key)}>
                          <Vehicle mode={1} comfort={key === "comfort"} />
                          <span>
                            {title}
                            <small>{key === "economy"
                              ? t("Базовый тариф", "Негізгі тариф", "Base fare")
                              : "+" + (result.quote.fares[key] - result.quote.fares.economy) + " ₸ " +
                                t("к базе", "негізгіге", "vs base")}</small>
                          </span>
                          <b>{result.quote.fares[key]} ₸</b>
                        </button>
                      ))}
                    </div>
                  </>
                )}
                {mode === 2 && !combined && (
                  <div className="rail-tabs">
                    <button
                      aria-pressed={!regional}
                      onClick={() => setRegional(false)}
                    >
                      {t("Междугородние", "Қалааралық", "Intercity")}
                    </button>
                    <button
                      aria-pressed={regional}
                      onClick={() => setRegional(true)}
                    >
                      {t("Пригородные", "Қала маңы", "Suburban")}
                    </button>
                  </div>
                )}
                {rail && result?.row && (
                  <>
                    <div className="rail-filter">
                      <label>
                        {t("Дата", "Күні", "Date")}
                        <select
                          value={result.row.day}
                          onChange={(e) =>
                            selectTrain(
                              result.rows.findIndex(
                                (r) =>
                                  r.day === e.target.value &&
                                  r.number === result.row.number,
                              ),
                            )
                          }
                        >
                          {[...new Set(result.rows.map((r) => r.day))].map(
                            (day) => (
                              <option key={day} value={day}>
                                {shortDay(day)}
                              </option>
                            ),
                          )}
                        </select>
                      </label>
                      <label>
                        {t("Куда", "Қайда", "To")}
                        <select
                          aria-label={t("Рейс", "Рейс", "Departure")}
                          value={train}
                          onChange={(e) => selectTrain(Number(e.target.value))}
                        >
                          {result.rows.map(
                            (r, i) =>
                              r.day === result.row.day && (
                                <option key={r.number} value={i}>
                                  {translate(r.destination)} · № {r.number}
                                </option>
                              ),
                          )}
                        </select>
                      </label>
                    </div>
                    <div className="departures rail-classes">
                      {Object.entries(result.row.classes).map(([key, c]) => (
                        <button
                          key={key}
                          aria-pressed={coach === key}
                          onClick={() => setCoach(key)}
                        >
                          <span>
                            {coaches[key]}
                            <small>
                              {t("Свободно", "Бос орын", "Seats left")} ·{" "}
                              {c.left}
                            </small>
                          </span>
                          <b>{c.price} ₸</b>
                        </button>
                      ))}
                    </div>
                    <button
                      className="rail-access"
                      aria-pressed={access}
                      onClick={() => {
                        setKind("");
                        setAccess(!access);
                      }}
                    >
                      <Ticket size={19} />
                      {t(
                        "С дорогой до вокзала",
                        "Вокзалға дейінгі жолмен",
                        "Include station transfer",
                      )}
                    </button>
                    {access && (
                      <>
                        <label>
                          {t("Откуда", "Қайдан", "From")}
                          <select
                            value={stationStart}
                            onChange={(e) => {
                              setKind("");
                              setStationStart(e.target.value);
                            }}
                          >
                            {names
                              .filter((n) => n !== "Железнодорожный вокзал")
                              .map((n) => (
                                <option key={n}>{n}</option>
                              ))}
                          </select>
                        </label>
                        <label>
                          {t(
                            "Запас на посадку",
                            "Отыруға уақыт",
                            "Boarding buffer",
                          )}
                          <select
                            value={margin}
                            onChange={(e) => setMargin(Number(e.target.value))}
                          >
                            {[30, 45, 60].map((m) => (
                              <option key={m} value={m}>
                                {m} {minute}
                              </option>
                            ))}
                          </select>
                        </label>
                        <div className="rail-tabs">
                          {Object.entries(fares).map(([key, value]) => (
                            <button
                              key={key}
                              aria-pressed={tariff === key}
                              onClick={() => choose(key)}
                            >
                              {types[1]} · {value}
                            </button>
                          ))}
                        </div>
                        {result.links?.length === 0 && (
                          <p role="status">
                            {t(
                              "Нет подходящей пересадки. Выберите другой рейс или остановку.",
                              "Ауысу табылмады. Басқа рейсті немесе аялдаманы таңдаңыз.",
                              "No connection. Choose another departure or stop.",
                            )}
                          </p>
                        )}
                        <div className="departures connections">
                          {result.links?.map((l) => (
                            <button
                              key={l.kind}
                              data-kind={l.kind}
                              aria-pressed={result.link?.choice === l.choice}
                              onClick={() => setKind(l.kind)}
                            >
                              <span>
                                {l.legs
                                  .map((x) =>
                                    x.mode === "BUS"
                                      ? "№ " + x.number
                                      : x.mode === "TAXI"
                                        ? types[1]
                                        : types[2],
                                  )
                                  .join(" → ")}
                                <small>
                                  {l.legs[0].departure.slice(-5)} ·{" "}
                                  {t("на вокзале", "вокзалда", "at station")}{" "}
                                  {l.legs.at(-2).arrival.slice(-5)}
                                </small>
                                <small>
                                  {t(
                                    "До поезда",
                                    "Пойызға дейін",
                                    "Before train",
                                  )}{" "}
                                  · {format(l.station_minutes)}
                                  {l.kind === "mixed" &&
                                    " · " +
                                      t("Такси из", "Такси", "Taxi from") +
                                      " " +
                                      l.legs[0].end}
                                </small>
                              </span>
                              <b>{l.total} ₸</b>
                            </button>
                          ))}
                        </div>
                        <small>
                          {t(
                            "Цена за всю поездку · один QR-билет",
                            "Толық жол ақысы · бір QR-билет",
                            "Total fare · one QR pass",
                          )}
                        </small>
                      </>
                    )}
                    {first && (
                      <small>
                        {shortDay(first)} {first.slice(-5)} → {shortDay(last)}{" "}
                        {last.slice(-5)} · {format(duration)}
                      </small>
                    )}
                  </>
                )}
                {!combined && !taxi && !rail && (
                  <div className="departures">
                    {segments.map((s) => (
                      <button
                        key={s.id}
                        aria-pressed={s.id === (pick || segments[0]?.id)}
                        onClick={() => P(s.id)}
                      >
                        <span>
                          {translate(s.origin)} → {translate(s.destination)}
                          <small>
                            {local(departure(s)).slice(8, 10)}.
                            {local(departure(s)).slice(5, 7)} ·{" "}
                            {local(departure(s)).slice(-5)} –{" "}
                            {local(
                              new Date(
                                +utc(s.arrival_time) + s.delay_minutes * 60000,
                              ),
                            ).slice(-5)}{" "}
                            {s.delay_minutes > 0 &&
                              "(+" + s.delay_minutes + " " + minute + ")"}
                          </small>
                        </span>
                        <b>{s.price} ₸</b>
                      </button>
                    ))}
                  </div>
                )}
                {!(rail && access) && (
                  <label>
                    <input
                      type="checkbox"
                      checked={combined}
                      onChange={(e) => K(e.target.checked)}
                    />
                    {[types[0], types[2], types[1]].join(" + ")}
                  </label>
                )}
                {combined && (
                  <>
                    <label>
                      <input
                        type="checkbox"
                        checked={bag}
                        onChange={(e) => B(e.target.checked)}
                      />
                      {t("Тяжёлый багаж", "Ауыр жүк", "Heavy luggage")}
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={slow}
                        onChange={(e) => A(e.target.checked)}
                      />
                      {t(
                        "Больше времени на переход",
                        "Көбірек уақыт",
                        "More walking time",
                      )}
                    </label>
                  </>
                )}
              </div>
            )}
            {showTier && (
              <FarePicker
                approved={approved}
                t={t}
                tier={fareTier}
                onChange={setTier}
              />
            )}
            {compact && !taxi && trip && option && (
              <div className="rose-summary">
                <strong>{format(duration)}</strong>
                <span>{segmentsView}</span>
                {walkMeters > 0 &&
                  <span><Footprints size={17}/>{Math.ceil(walkMeters / 75)} {minute}</span>}
                <strong>{trip.estimate_kzt} ₸</strong>
              </div>
            )}
            <button
              className="primary"
              disabled={loading || result?.fare?.left === 0}
              onClick={() => {
                if (trip && option) viewRoute();
                else V((v) => v + 1);
              }}
            >
              {result?.fare?.left === 0
                ? t("Нет мест", "Орын жоқ", "Sold out")
                : loading
                  ? t("Ищем…", "Іздеу…", "Searching…")
                  : taxi && trip
                    ? t("Проверить заказ", "Тапсырысты тексеру", "Review ride")
                    : compact && trip && option ? t("Показать маршрут","Бағытты көрсету","Show route")
                    : t("Найти маршрут", "Бағытты табу", "Find route")}
              {taxi && trip && !loading && <strong>{trip.estimate_kzt} ₸</strong>}
              <ArrowRight />
            </button>
            {mode === 0 && (
              <Recent
                t={t}
                history={recent}
                restore={restoreRoute}
              />
            )}
            {mode === 0 && (
              <Assistant gps={gps} WalkSteps={WalkSteps} nearby={nearby} key={owner} {...{trip,option,from,to,t}} rows={recent.rows} restore={restoreRoute} />
            )}
            <div className="results" aria-live="polite">
              {trip && option ? (
                <>
                  <div className="row justify-between">
                    <h2>{t("Ваш маршрут", "Бағытыңыз", "Your route")}</h2>
                    <span className="muted">
                      {mode ? t("Демо", "Демо", "Demo") : prefs[priority]}
                    </span>
                  </div>
                  <button
                    disabled={result?.fare?.left === 0}
                    className="result"
                    onClick={viewRoute}
                  >
                    <div className="row justify-between">
                      <strong>{format(duration)}</strong>
                      <b>
                        {trip.base_total > trip.estimate_kzt && (
                          <del className="mr-2 font-normal">
                            {trip.base_total} ₸
                          </del>
                        )}
                        {trip.estimate_kzt} ₸
                      </b>
                    </div>
                    <FareSaving
                      t={t}
                      tier={fareTier}
                      saved={trip.base_total - trip.estimate_kzt}
                    />
                    <div className="badges">{segmentsView}</div>
                    <div className="row muted">
                      <Clock3 />
                      <span>{timing.departure} → {timing.arrival}</span>
                      <ChevronRight className="ml-auto" />
                    </div>
                  </button>
                  {!mode && (
                    <div className="departure-list" role="group"
                      aria-label={t("Отправления", "Жөнелту", "Departures")}>
                      <div className="row justify-between">
                        <strong>{t("Отправления", "Жөнелту", "Departures")}</strong>
                        <span className="muted">
                          {trip.legs.length === 1
                            ? t("Без пересадок", "Тікелей", "Direct")
                            : t("Пересадки", "Ауысу", "Transfers") + ": " + (trip.legs.length - 1)}
                        </span>
                      </div>
                      <div className="slots">
                        {result.options.map((o, i) => {
                          const ride = journeyTiming(o, trip.approach_m);
                          return (
                            <button key={i} aria-pressed={slot === i} onClick={() => D(i)}>
                              <span>{ride.departure}</span>
                              <strong>→ {ride.arrival}</strong>
                              <span>{format(ride.minutes)}</span>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}
                  <p className="note">
                    {result.row
                      ? "№ " +
                        result.row.number +
                        " · " +
                        coaches[coach] +
                        " · " +
                        shortDay(first) +
                        " → " +
                        shortDay(last)
                      : mode
                        ? t(
                            "Демо · схема пути",
                            "Демо · бағыт сызбасы",
                            "Demo · schematic path",
                          )
                        : t(
                            "Время и тариф расчётные",
                            "Уақыт пен тариф болжамды",
                            "Estimated time and fare",
                          )}
                  </p>
                </>
              ) : (
                !loading && (
                  <div className="error" role="alert">
                    {error ||
                      t(
                        "Подходящих рейсов нет. Измените точки или пересадки.",
                        "Рейс табылмады",
                        "No matching departures. Change your options.",
                      )}
                  </div>
                )
              )}
            </div>
          </>
        )}
      </aside>
      </div>
      {sharing ? (
        <MapView
          workspace={[full, resizeMap]}
          covered={!!modal}
          t={t}
          mode={mode}
          cars={fleet.list}
          onCar={fleet.select}
          nearby={
            fleet.selected && { ...fleet.selected, key: fleet.selected.id }
          }
          position={near}
          approach={fleet.walk}
        />
      ) : rail ? (
        result?.rows && (
          <RailBoard
            t={t}
            rows={result.rows}
            selected={train}
            select={selectTrain}
            coach={coach}
            label={coaches[coach]}
            translate={translate}
          />
        )
      ) : (
        <MapView
          workspace={[full, resizeMap]}
          covered={!!modal}
          {...{ geo, trip, mode, t, from, to }}
          directory={directory}
          onStop={(name, start) => {
            showLocation(null);
            if (start) F({ name });
            else T({ name });
          }}
          gps={gps.active ? gps : null}
          nearby={gps.active ? null : destination}
          approach={approach}
          position={gps.active ? null : near}
          onDropoff={taxi || mode === 0 ? (pos) => setPin(pos, false) : null}
          onPickup={taxi || mode === 0 ? (pos) => setPin(pos, true) : null}
        />
      )}

      {dialog &&
        trip &&
        option &&
        createPortal(
          <div className="stack">
            <div className="badges">
              {segmentsView}
              <strong className="ml-auto">{format(duration)}</strong>
            </div>
            <FareSaving
              t={t}
              tier={fareTier}
              saved={trip.base_total - trip.estimate_kzt}
            />
            {result.row && (
              <>
                <b>
                  № {result.row.number} · {coaches[coach]} · {trip.estimate_kzt}{" "}
                  ₸
                </b>
                <p>
                  {first} → {last}
                </p>
              </>
            )}
            {result.quote && (
              <>
                <div>
                  {from.name}
                  {entrance && " · " + entrance} → {to.name}
                  {dropoff && " · " + dropoff}
                </div>
                <b>
                  {nanny &&
                    t("Автоняня · ", "Бала тасымалы · ", "Child ride · ")}
                  {fares[tariff]} · ≈ {result.quote.km} {t("км", "км", "km")} ·{" "}
                  {trip.estimate_kzt} ₸
                </b>
                <RidePreferences t={t} value={preferences} />
                {user?.role === "PASSENGER" && <DriverCheck t={t} nanny={nanny} checking={setCheckingDrivers} />}
              </>
            )}
            {!mode && (
              <label>
                {t(
                  "Посадка · время Актобе",
                  "Отырғызу · Ақтөбе уақыты",
                  "Boarding · Aktobe time",
                )}
                <select value={slot} onChange={(e) => D(+e.target.value)}>
                  {result.options.map((o, i) => (
                    <option key={i} value={i}>
                      {o.legs[0].times[0]} → {o.arrival.slice(-5)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <ol className="journey-line" aria-label={t("Этапы поездки", "Сапар кезеңдері", "Journey steps")}>
            {trip.approach_m > 0 && (
              <li className="walk-step">
                <WalkLeg
                  walk={trip.entry}
                  meters={trip.approach_m}
                  title={
                    t("До остановки", "Аялдамаға дейін", "To the stop") +
                    " · " +
                    trip.legs[0].stops[0]
                  }
                  t={t}
                />
                <details>
                  <summary>
                    {t(
                      "Ближайшие остановки",
                      "Жақын аялдамалар",
                      "Nearby stops",
                    )}
                  </summary>
                  {result.near.map((s) => (
                    <p key={s.name}>
                      {s.name} · {s.meters} м
                    </p>
                  ))}
                </details>
              </li>
            )}
            {trip.legs.map((leg, i) => {
              const times = option.legs[i].times;
              const Icon = icons[iconFor(leg)];
              const walk = trip.walks?.[i - 1];
              const change = option.transfers?.[i - 1];
              const previous = option.legs[i - 1]?.times.at(-1);
              const gap = previous && journeyTiming({
                legs: [{ times: [previous] }], arrival: times[0],
              }).minutes;
              function stop(index) {
                const stamp = times.at(index);
                const nextDate = stamp.slice(0, 10) !== first.slice(0, 10);
                return (
                  <p className="line-stop" key={index}>
                    <time dateTime={stamp.replace(" ", "T") + "+05:00"}>
                      {nextDate && <small>{stamp.slice(8,10)}.{stamp.slice(5,7)} </small>}
                      {stamp.slice(-5)}
                    </time>
                    <span>{translate(leg.stops.at(index))}</span>
                  </p>
                );
              }
              return (
                <Fragment key={i}>
                  {i > 0 && (
                    <li className="change-step">
                      <strong>{t("Пересадка", "Ауысу", "Transfer")} · {translate(leg.stops[0])}</strong>
                      {gap > 0 && <p>{t("Между рейсами", "Рейстер аралығы", "Between rides")} · {format(gap)}</p>}
                      {change && <>
                        <p>{t("Минимум на переход", "Ауысуға қажет уақыт", "Minimum transfer time")} · {format(change.required_minutes)}</p>
                        <strong>{change.gap_minutes === change.required_minutes
                          ? t("Без дополнительного запаса", "Қосымша уақыт жоқ", "No spare time")
                          : t("Запас сверх минимума", "Қосымша уақыт", "Extra time") + " · " + format(change.gap_minutes - change.required_minutes)}</strong>
                        <p>{change.next_departure
                          ? t("Следующий автобус", "Келесі автобус", "Next bus") + " № " + leg.number + " · " +
                            (change.next_departure.slice(0, 10) === times[0].slice(0, 10) ? change.next_departure.slice(-5) : change.next_departure)
                          : t("Последний рейс на сегодня", "Бүгінгі соңғы рейс", "Last service today")}</p>
                      </>}
                      {walk?.meters > 0 && (
                        <WalkLeg walk={walk.path?.length ? walk : null} meters={walk.meters}
                          title={t("Пешком", "Жаяу", "Walk")} t={t} />
                      )}
                    </li>
                  )}
                  <li className="ride-step">
                    <div className="line-heading">
                      <Icon aria-hidden="true" size={19} />
                      <strong>{labelFor(leg)} {result.link && leg.number === "TAXI" && fares[tariff]}</strong>
                      <b>{leg.estimate_kzt} ₸</b>
                    </div>
                    {stop(0)}
                    {leg.stops.length > 2 && (
                      <details>
                        <summary>
                          {t("Промежуточные остановки", "Аралық аялдамалар", "Intermediate stops")} ({leg.stops.length - 2})
                        </summary>
                        {leg.stops.slice(1, -1).map((_, j) => stop(j + 1))}
                      </details>
                    )}
                    {stop(-1)}
                  </li>
                </Fragment>
              );
            })}
            {trip.exit_m > 0 && (
              <li className="walk-step">
              <WalkLeg
                walk={trip.exit}
                meters={trip.exit_m}
                title={
                  t(
                    "До места назначения",
                    "Межелі жерге дейін",
                    "To destination",
                  ) +
                  " · " +
                  to.name
                }
                t={t}
              />
              </li>
            )}
            </ol>
            <Wallet user={user} t={t} price={trip.estimate_kzt} />
            <p className="note">
              {t(
                "Демобилет. Оплата из демокошелька. Не действует для проезда. Расписание и точки посадки примерные.",
                "Демо билет. Демо әмияннан төленеді. Жол жүруге жарамсыз. Кесте болжамды.",
                "Paid with demo funds. Not valid for travel. Estimated times and stops.",
              )}
            </p>
            <button
              className="primary"
              disabled={busy || (!!user && user.role !== "PASSENGER") || (taxi && !!user && checkingDrivers)}
              onClick={book}
            >
              <Ticket />
              {user
                ? taxi
                  ? t("Заказать такси", "Такси шақыру", "Order taxi")
                  : t("Оформить демобилет", "Демо билет алу", "Book demo pass")
                : t("Войти для покупки", "Кіру", "Sign in to book")}{" "}
              · {trip.estimate_kzt} ₸
            </button>
          </div>,
          document.getElementById("details"),
        )}
    </>
  );
}
